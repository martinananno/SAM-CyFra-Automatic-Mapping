# SAM-CyFra – Mapping automatico tra framework con LLM

Estensione di SAM-CyFra sviluppata per la tesi di laurea magistrale di Martina Nanno
(Corso di laurea magistrale interateneo in Saperi umanistici e tecnologie digitali, Università di Napoli
L'Orientale e Università di Napoli Parthenope).
Relatore: Prof. Daniele Granata – Correlatore: Prof. Emanuel Di Nardo.

Il progetto parte dal repository originale [VSecLab/SAM-CyFra](https://github.com/VSecLab/SAM-CyFra),
descritto in Elia, Granata e Rak (ARES 2025).

## Cosa aggiunge questa versione

1. **Correzioni al codice esistente** emerse dai test end-to-end (priorità testuali, livelli di
   maturità mancanti, annotazioni BPMN senza posizione, form ripopolati per errore).
2. **Mapping automatico** tra una sottocategoria e un catalogo di controlli caricato come CSV:
   - prefiltraggio **BM25** bilingue (`parsingbpmn/mapping_service.py`);
   - proposta dei mapping con **Qwen 2.5 14B** in locale tramite Ollama, con output JSON validato
     (`parsingbpmn/llm_mapping_service.py`);
   - revisione umana, esportazione CSV e storico delle esecuzioni.
3. **Filtro per contestualizzazione** delle sottocategorie.
4. **Valutazione del prefiltraggio** (recall@60 / @200) con `evaluate_prefiltering.py`.

## Struttura

| Percorso | Contenuto |
|---|---|
| `eGov_RA/` | configurazione Django |
| `parsingbpmn/` | app principale: modelli, viste, servizi di mapping |
| `parsingbpmn/bpmn_python_master/` | libreria di terze parti *bpmn_python* (GPL-3.0) |
| `templates/` | pagine HTML |
| `egov_db.sql` | dump del database di partenza |
| `data/` | catalogo dei controlli e mapping esistente |
| `results/prefiltering_bm25` | risultati della valutazione del prefiltraggio |

## Installazione

Requisiti: Python 3.8+, MySQL o MariaDB, [Ollama](https://ollama.com).

**Windows (PowerShell)**
```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
mysql -u root -p -e "CREATE DATABASE samcyfra CHARACTER SET utf8mb4"
cmd /c "mysql -u root -p samcyfra < egov_db.sql"
$env:DB_PASSWORD="la-tua-password"
python manage.py migrate
python manage.py runserver
```

**Linux / macOS**
```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
mysql -u root -p -e "CREATE DATABASE samcyfra CHARACTER SET utf8mb4"
mysql -u root -p samcyfra < egov_db.sql
export DB_PASSWORD="la-tua-password"
python manage.py migrate
python manage.py runserver
```

Modello locale: `ollama pull qwen2.5:14b` e poi `ollama serve`.

## Riprodurre la valutazione del prefiltraggio

```bash
python evaluate_prefiltering.py --catalogo data/existing_controls.csv --mapping data/existing_mapping.csv
```

## Nota

Applicazione pensata per l'uso in locale e a scopo di ricerca, non per la produzione.
