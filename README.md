# SAM-CyFra – Mapping automatico tra framework con LLM

> Extension of [SAM-CyFra](https://github.com/VSecLab/SAM-CyFra) with automatic cross-framework mapping: BM25 pre-filtering + local LLM (Qwen 2.5 14B via Ollama) with human review. Developed for a master's thesis in Digital Humanities. Documentation below is in Italian.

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
4. **Valutazione del prefiltraggio** (recall@60) con `evaluate_prefiltering.py`.

## Struttura

| Percorso | Contenuto |
|---|---|
| `eGov_RA/` | configurazione Django |
| `parsingbpmn/` | app principale: modelli, viste, servizi di mapping |
| `parsingbpmn/bpmn_python_master/` | libreria di terze parti *bpmn_python* (GPL-3.0) |
| `templates/` | pagine HTML |
| `egov_db.sql` | dump del database di partenza |
| `data/` | catalogo dei controlli e mapping esistente |
| `results/prefiltering_bm25/` | risultati della valutazione del prefiltraggio |

## Installazione

Requisiti: Python 3.8+, MySQL o MariaDB, [Ollama](https://ollama.com).
Hardware: Qwen 2.5 14B è stato eseguito solo su CPU (AMD Ryzen 7 5825U, 31,4 GB di RAM, senza GPU). Con questa configurazione il modello impiega da circa due a otto minuti per sottocategoria; BM25 richiede meno di un decimo di secondo.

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

## Utilizzo

1. Avvia Ollama e il server Django (vedi sopra) e apri `http://127.0.0.1:8000`, quindi la schermata di mapping automatico.
2. **Passo 1 – Sottocategoria e catalogo.** Facoltativamente scegli una contestualizzazione dal menù *Contextualization (optional)*: il menù delle sottocategorie mostrerà solo quelle incluse, con la loro priorità. Senza contestualizzazione compaiono tutte le 117 sottocategorie. Poi carica il catalogo dei controlli in CSV (UTF-8, con intestazione, almeno due colonne, separatore punto e virgola, virgola o tabulazione, massimo 5 MB).
3. **Passo 2 – Colonne.** Indica quale colonna contiene l'identificativo del controllo e quale la descrizione (l'anteprima mostra le prime cinque righe).
4. **Passo 3 – Candidati e proposta.** L'app mostra i candidati selezionati da BM25 (massimo 60) e il pulsante *Generate Proposed Mapping (Qwen Local)*. L'elaborazione è locale e può richiedere diversi minuti.
5. **Passo 4 – Revisione.** Per ogni proposta vedi codice, descrizione del controllo e motivazione del modello, e scegli tra *Pending review*, *Approved* e *Rejected*. Le proposte sono suggerimenti, non associazioni approvate.
6. **Salvataggio ed esportazione.** *Save Review Decisions* archivia l'esecuzione in `mapping_history/` senza modificare il database. *Download Approved CSV* esporta le sole proposte approvate. La pagina *Mapping History* elenca le esecuzioni salvate e permette di aprirle, scaricarle in CSV o eliminarle; *Resume Current Mapping* riprende un'esecuzione non salvata.

L'esportazione non modifica il database di SAM-CyFra: le associazioni approvate vanno importate a parte nella tabella `parsingbpmn_subcategory_is_implemented_through_control`.

## Riprodurre la valutazione del prefiltraggio

```bash
python evaluate_prefiltering.py --catalogo data/existing_controls.csv --mapping data/existing_mapping.csv
```

## Risultati principali

Valutazione del prefiltraggio BM25 su 5 sottocategorie già mappate (ID.AM-1, PR.AC-1, DE.CM-1, RS.RP-1, RC.RP-1): 
tra i primi 60 candidati compaiono 37 degli 87 controlli del mapping esistente (recall@60 = 42,53%). Il valore varia per sottocategoria, da 30,30% (PR.AC-1) a 75,00% (RC.RP-1). Dettagli in `results/prefiltering_bm25/` e nel paragrafo 4.7.2 della tesi.

## Licenza e attribuzione

Il codice originale di SAM-CyFra appartiene ai suoi autori (VSecLab). Questo repository contiene le modifiche sviluppate per una tesi di laurea magistrale ed è pubblicato a scopo di ricerca, su indicazione del relatore. La libreria *bpmn_python* è distribuita con licenza GPL-3.0. 

## Nota

Applicazione pensata per l'uso in locale e a scopo di ricerca, non per la produzione.
