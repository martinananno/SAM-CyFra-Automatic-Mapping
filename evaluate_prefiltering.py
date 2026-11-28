import argparse
import csv
import importlib.util
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

DEFAULT_NAMES = ["ID.AM-1", "PR.AC-1", "DE.CM-1", "RS.RP-1", "RC.RP-1"]


def read_csv(path):
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            content = path.read_text(encoding=encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError(f"Impossibile decodificare: {path}")
    sample = content[:8192]
    try:
        delimiter = csv.Sniffer().sniff(sample, delimiters=";,\t").delimiter
    except csv.Error:
        delimiter = ";" if sample.count(";") >= sample.count(",") else ","
    from io import StringIO
    reader = csv.DictReader(StringIO(content), delimiter=delimiter)
    if not reader.fieldnames:
        raise ValueError(f"Mancano le intestazioni: {path}")
    reader.fieldnames = [h.strip() for h in reader.fieldnames]
    return list(reader)


def normalize_code(value):
    """Normalizza solo spazi, maiuscole e trattini; non confonde codici distinti."""
    return re.sub(r"\s+", " ", str(value or "").strip()).upper().replace("–", "-").replace("‑", "-")


def framework(code):
    c = normalize_code(code)
    if c.startswith("ABSC "):
        return "AgID ABSC"
    if c.startswith("ART.") or c.startswith("GDPR"):
        return "GDPR"
    if re.fullmatch(r"[A-Z]{2}-\d+(?:\(\d+\))?", c):
        return "NIST SP 800-53"
    return "CIS / Altro"


def write_csv(path, rows, fields):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, delimiter=";", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description="Misura recall@60 e, facoltativamente, @200 su piu sottocategorie")
    parser.add_argument("--catalogo", required=True, type=Path, help="CSV con Control_Name/Control_Description")
    parser.add_argument("--mapping", required=True, type=Path, help="CSV con Subcategory_Name/Description/Controlli_Associati")
    parser.add_argument("--service", type=Path, default=Path("parsingbpmn/mapping_service.py"))
    parser.add_argument("--output", type=Path, default=Path("results/prefiltering_bm25"))
    parser.add_argument("--with-200", action="store_true", help="Valuta anche recall@200 (piu lento)")
    parser.add_argument("--all", action="store_true", help="Valuta tutte le sottocategorie mappate (potenzialmente lento)")
    parser.add_argument("--names", nargs="+", help="Codici specifici (es. ID.AM-1 PR.AC-1)")
    args = parser.parse_args()

    if not args.service.is_file():
        parser.error(f"File del filtro non trovato: {args.service}")
    catalog_rows = read_csv(args.catalogo)
    mapping_rows = read_csv(args.mapping)
    if not catalog_rows or not mapping_rows:
        parser.error("Uno dei CSV e' vuoto")
    if not {"Control_Name", "Control_Description"}.issubset(catalog_rows[0]):
        parser.error("Il catalogo deve avere Control_Name e Control_Description")
    required = {"Subcategory_Name", "Subcategory_Description", "Controlli_Associati"}
    if not required.issubset(mapping_rows[0]):
        parser.error("Il mapping deve avere Subcategory_Name, Subcategory_Description, Controlli_Associati")

    controls = []
    for row in catalog_rows:
        code = (row.get("Control_Name") or "").strip()
        desc = (row.get("Control_Description") or "").strip()
        if code and desc:
            controls.append({"Control_Code": code, "Control_Description": desc})
    catalog_set = {normalize_code(x["Control_Code"]) for x in controls}
    eligible = [r for r in mapping_rows if (r.get("Controlli_Associati") or "").strip()]
    if args.all:
        chosen = eligible
    else:
        names = args.names or DEFAULT_NAMES
        chosen = [r for name in names for r in eligible if r["Subcategory_Name"].strip().upper() == name.upper()]
        not_found = sorted(set(x.upper() for x in names) - {r["Subcategory_Name"].upper() for r in chosen})
        if not_found:
            print("Attenzione, non mappate o assenti:", ", ".join(not_found), flush=True)
    if not chosen:
        parser.error("Nessuna sottocategoria di riferimento selezionata")

    spec = importlib.util.spec_from_file_location("mapping_service_evaluation", args.service.resolve())
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    prefilter_controls = module.prefilter_controls
    args.output.mkdir(parents=True, exist_ok=True)

    detail = []
    summary = []
    ks = (60, 200) if args.with_200 else (60,)
    print(f"Catalogo: {len(controls)} controlli, {len(chosen)} sottocategorie, soglie {ks}.", flush=True)
    for index, sub in enumerate(chosen, start=1):
        subname = sub["Subcategory_Name"].strip()
        refs = list(dict.fromkeys(normalize_code(c) for c in sub["Controlli_Associati"].split(",") if c.strip()))
        ref_in_catalog = [c for c in refs if c in catalog_set]
        excluded = sorted(set(refs) - catalog_set)
        print(f"[{index}/{len(chosen)}] {subname}: {len(refs)} riferimenti, {len(excluded)} non nel catalogo", flush=True)
        for k in ks:
            start = time.perf_counter()
            results = prefilter_controls(sub["Subcategory_Description"], controls, max_candidates=k)
            elapsed = time.perf_counter() - start
            ranking = {normalize_code(row["Control_Code"]): rank for rank, row in enumerate(results, 1)}
            retrieved = [code for code in refs if code in ranking]
            # Due denominatori: tutti i riferimenti e solo quelli effettivamente disponibili nel catalogo.
            recall_original = len(retrieved) / len(refs) if refs else 0
            recall_available = len(retrieved) / len(ref_in_catalog) if ref_in_catalog else None
            summary.append({
                "Subcategory": subname, "K": k, "Reference_total": len(refs),
                "Reference_in_catalog": len(ref_in_catalog), "Recovered": len(retrieved),
                "Recall_original_pct": f"{recall_original * 100:.2f}",
                "Recall_available_pct": f"{recall_available * 100:.2f}" if recall_available is not None else "",
                "Candidates_returned": len(results), "Seconds": f"{elapsed:.2f}",
            })
            for code in refs:
                detail.append({
                    "Subcategory": subname, "K": k, "Framework": framework(code),
                    "Control_Code": code, "In_catalog": "yes" if code in catalog_set else "no",
                    "Recovered": "yes" if code in ranking else "no",
                    "Rank": ranking.get(code, ""),
                })
            print(f"   @{k}: {len(retrieved)}/{len(refs)} ({recall_original*100:.2f}%), {elapsed:.1f}s", flush=True)

    by_fw = defaultdict(lambda: [0, 0, 0])
    for row in detail:
        item = by_fw[(row["K"], row["Framework"])]
        item[0] += 1
        item[1] += row["In_catalog"] == "yes"
        item[2] += row["Recovered"] == "yes"
    per_fw = []
    for (k, fw), (total, available, hit) in sorted(by_fw.items()):
        per_fw.append({"K": k, "Framework": fw, "Reference_total": total,
                       "Reference_in_catalog": available, "Recovered": hit,
                       "Recall_original_pct": f"{100*hit/total:.2f}" if total else "",
                       "Recall_available_pct": f"{100*hit/available:.2f}" if available else ""})
    write_csv(args.output / "subcategory_summary.csv", summary,
              ["Subcategory", "K", "Reference_total", "Reference_in_catalog", "Recovered", "Recall_original_pct", "Recall_available_pct", "Candidates_returned", "Seconds"])
    write_csv(args.output / "control_details.csv", detail,
              ["Subcategory", "K", "Framework", "Control_Code", "In_catalog", "Recovered", "Rank"])
    write_csv(args.output / "framework_summary.csv", per_fw,
              ["K", "Framework", "Reference_total", "Reference_in_catalog", "Recovered", "Recall_original_pct", "Recall_available_pct"])
    print("\nCSV generati in:", args.output.resolve(), flush=True)
    print("Nota: il mapping originale non e' una ground truth completa; recall misura soltanto il recupero dei collegamenti registrati.")


if __name__ == "__main__":
    main()
