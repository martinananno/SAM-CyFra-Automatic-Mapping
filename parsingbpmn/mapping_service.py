import math
import re
from collections import Counter

MAX_CANDIDATES = 60
BM25_K1 = 1.2
BM25_B = 0.75
MIN_TOKEN_LENGTH = 3
MAX_REFERENCES = 3
MAX_REFERENCE_CHARS = 500
MAX_ENRICHED_CHARS = 2200

STOPWORDS = set('a ad ai al alla allo alle agli anche and are as at che con da dal dalla dei del della delle di e ed for from gli i il in is la le lo nei nel nella nelle non of on or per si sono su the to tra un una uno viene with'.split())
GROUPS = {
    'inventario': 'censimento censiti censito censire censita censite censimento catalogazione inventario inventari inventariazione inventory inventories inventoried asset-inventory'.split(),
    'risorse': 'risorsa risorse asset assets beni bene'.split(),
    'dispositivi': 'apparato apparati dispositivo dispositivi device devices hardware equipment componente componenti components component'.split(),
    'sistemi': 'sistema sistemi system systems'.split(),
    'software': 'software applicazione applicazioni application applications programmi programma'.split(),
    'fisici': 'fisico fisici fisica fisiche physical'.split(),
    'aggiornare': 'aggiornare aggiornato aggiornati aggiornamento aggiornata update updated updates updating'.split(),
    'rete': 'rete network networking'.split(),
    'rischio': 'rischio rischi risk risks'.split(),
    'sicurezza': 'sicurezza security'.split(),
    'accesso': 'accesso accessi access'.split(),
    'incidenti': 'incidente incidenti incident incidents'.split(),
    'monitoraggio': 'monitoraggio monitorare monitoring monitor'.split(),
    'dati': 'dato dati data'.split(),
    'protezione': 'protezione protection'.split(),
    'ripristino': 'ripristino recovery recover restore restoration'.split(),
    'politica': 'politica politiche policy policies'.split(),
    'controllo': 'controllo controlli control controls'.split(),
    'autenticazione': 'autenticazione authentication'.split(),
}
CANON = {term: root for root, words in GROUPS.items() for term in words}
REFERENCES = re.compile(r'\bABSC\s+\d+(?:\.\d+){1,2}\b', flags=re.I)


def _tokens(value):
    words = re.findall(r'[^\W_]+', str(value or '').lower(), flags=re.UNICODE)
    return [CANON.get(w, w) for w in words if len(w) >= MIN_TOKEN_LENGTH and w not in STOPWORDS]


def _enrich(controls):
    """Resolve at most one level of explicit catalog references, without labels."""
    by_code = {c['Control_Code'].upper(): c['Control_Description'] for c in controls}
    result = []
    for c in controls:
        desc = c['Control_Description']
        refs = []
        for ref in REFERENCES.findall(desc):
            normalized = re.sub(r'\s+', ' ', ref).upper()
            if normalized != c['Control_Code'].upper() and normalized in by_code and normalized not in refs:
                refs.append(normalized)
        expansions = [by_code[r][:MAX_REFERENCE_CHARS] for r in refs[:MAX_REFERENCES]]
        result.append((desc + '\n' + '\n'.join(expansions))[:MAX_ENRICHED_CHARS])
    return tuple(result)


def _bm25_rank(query, docs):
    n = len(docs)
    counts = [Counter(_tokens(x)) for x in docs]
    df = Counter()
    for c in counts:
        df.update(c.keys())
    lengths = [sum(c.values()) for c in counts]
    avg_len = max(sum(lengths) / n, 1)
    query_terms = set(_tokens(query))
    scores = []
    for i, c in enumerate(counts):
        score = 0.0
        for word in query_terms:
            freq = c.get(word, 0)
            if freq:
                idf = math.log(1 + (n - df[word] + 0.5) / (df[word] + 0.5))
                norm = 1 - BM25_B + BM25_B * lengths[i] / avg_len
                score += idf * (freq * (BM25_K1 + 1)) / (freq + BM25_K1 * norm)
        scores.append(score)
    return sorted(range(n), key=lambda i: (-scores[i], i)), scores


def prefilter_controls(subcategory_description, controls, max_candidates=MAX_CANDIDATES):
    """BM25 bilingue con espansione dei riferimenti; nessuna API o embedding."""
    description = str(subcategory_description or '').strip()
    if not description or int(max_candidates) < 1:
        return []
    clean = []
    seen = set()
    for row in controls:
        code = str(row.get('Control_Code') or '').strip()
        desc = str(row.get('Control_Description') or '').strip()
        if code and desc and code.upper() not in seen:
            clean.append({'Control_Code': code, 'Control_Description': desc})
            seen.add(code.upper())
    if not clean:
        return []
    docs = _enrich(clean)
    order, scores = _bm25_rank(description, docs)
    # Do not invent relevance for zero-match controls.
    selected = [i for i in order if scores[i] > 0][:min(int(max_candidates), len(clean))]
    return [{**clean[i], 'score': round(scores[i], 6)} for i in selected]
