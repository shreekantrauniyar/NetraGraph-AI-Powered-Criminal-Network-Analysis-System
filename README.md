# NetraGraph – AI-Powered Criminal Network Analysis System

**Smart India Hackathon 2026 | Problem Statement 26189 | Ministry of Home Affairs (MHA)**

🚀 **Live Demo:** [netragraph.streamlit.app](https://netragraph.streamlit.app/) — free tier, so if it has gone to sleep, tap wake-up and give it about a minute.

> **Notice:** This demonstration uses **100% SYNTHETIC DATA** (250 synthetic individuals, 8,000 CDRs, 3,000 bank/UPI transactions, 60 FIR reports, 150 social-media logs, and 65 prior case histories). It runs **100% locally and offline** with **no API keys** and **no internet access** required.

---

## 1. Problem Statement
Law enforcement and intelligence agencies face fragmented evidence silos across Call Detail Records (CDRs), banking/UPI ledgers, unstructured FIR/police diaries (often bilingual/Hinglish), social-media chatter, and prior criminal records. Manually stitching these entities into an actionable syndicate picture takes weeks and misses covert patterns like burner-phone handoffs, smurfing/structuring, and multi-hop hawala cycles.

## 2. Solution Overview
**NetraGraph** is a dark-themed tactical intelligence command centre built on Python, SQLite, NetworkX, PyVis, Plotly, scikit-learn, and offline NLP. It ingests heterogeneous law-enforcement data, resolves aliases and cross-channel identifiers into a unified Knowledge Graph, detects hidden criminal rings and behavioural anomalies, and generates explainable investigation leads and court-ready PDF/HTML dossiers.

---

## 3. Core Requirements Mapping (1-to-1)

| Core SIH Requirement | NetraGraph Implementation | Key Files |
|---|---|---|
| **1. Entity Extraction** | Offline NLP (spaCy `en_core_web_sm` + regex + Indian gazetteer fallback) extracting `PERSON`, `ORG`, `LOCATION`, `PHONE`, `VEHICLE`, `BANK_ACCOUNT`, `UPI_ID`, `DATE`, and rule-based crime `EVENT`s, plus fuzzy alias resolution (`Mohd Irfan` ↔ `Mohammed Irfan Khan`). | `modules/extraction.py`, `pages/02_Entity_Extraction.py` |
| **2. Relationship Mapping** | Unified NetworkX `MultiDiGraph` fusing 8 node types and 7 weighted edge types (`CALLED`, `TRANSFERRED_TO`, `MENTIONED_IN`, `OWNS`, `SEEN_AT`, `ASSOCIATED_WITH`, `CO_ACCUSED`), plus shortest-path, k-hop expansion, and common-contacts discovery. | `modules/graph_builder.py`, `pages/03_Network_Explorer.py` |
| **3. Key Actor & Pattern Detection** | Centrality fusion (`Degree`, `Betweenness`, `Closeness`, `PageRank`, `Eigenvector`), Louvain clustering, Adamic-Adar/Jaccard link prediction, Isolation Forest ML, and 6 specialized detectors (burner IMEIs, late-night bursts, sub-Rs. 50k structuring, circular money cycles, rapid pass-through accounts, repeat offenders) with Explainable 0–100 Risk Scoring. | `modules/analytics.py`, `pages/05_Pattern_Anomaly_Detection.py` |
| **4. Visual Insights** | Multi-page dark command centre: Executive KPI Dashboard, interactive PyVis graph (PNG/HTML export), 360° Suspect Profile, offline Geo-Intelligence maps, Natural-Language Query bar, and downloadable ReportLab PDF / Jinja2 HTML dossiers. | `app.py`, `pages/04_Suspect_Profile.py`, `pages/06_Geo_Intelligence.py`, `pages/07_Investigator_Report.py`, `pages/08_NL_Query.py` |

---

## 4. Architecture

```text
CSV / TXT / PDF / Sample Generator (data/generate_data.py)
        │
        ▼
SQLite Persistence (data/netragraph.db via modules/db.py)
        │
        ▼
Offline NLP & Fuzzy Alias Resolution (modules/extraction.py)
        │
        ▼
Unified Knowledge Graph + Person Projection (modules/graph_builder.py)
        │
        ▼
Centrality + Louvain + 7 Anomaly Detectors + Isolation Forest (modules/analytics.py)
        │
        ▼
Streamlit Command Centre (app.py + 9 pages/ + PDF/HTML Reports + NL Query)
```

---

## 5. Quick Start, Sharing & Deployment

### Option A — 1-Click Local Run (Easiest for Friends)
```bash
git clone https://github.com/shreekantrauniyar/NetraGraph-AI-Powered-Criminal-Network-Analysis-System.git
cd NetraGraph-AI-Powered-Criminal-Network-Analysis-System

# macOS / Linux:
./run.sh

# Windows (double-click run.bat or run in PowerShell/CMD):
run.bat
```
Both scripts automatically create `.venv`, install `requirements.txt`, generate the synthetic SQLite DB (`data/netragraph.db`), and launch **http://localhost:8501**. See [SETUP_LOCAL.md](SETUP_LOCAL.md) for VS Code instructions and troubleshooting.

### Option B — Free Hosted Link via Streamlit Community Cloud (Share a URL)
1. Push this repository to GitHub (`.gitignore` already excludes `.venv/` and runtime `.db` files).
2. Go to [share.streamlit.io](https://share.streamlit.io) -> **New app**.
3. Select your repository, branch (`main`), and main file path **`app.py`**, then click **Deploy** (zero secrets/API keys required).

### Option C — Docker (Render / Railway / Cloud Run / Local Container)
```bash
docker build -t netragraph .
docker run -p 8501:8501 netragraph
```

### Option D — Manual Setup & Test Suite
```bash
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python data/generate_data.py
pytest -s tests/ -q              # Runs stdlib sanity, ring detection, and all 10 page smoke tests
streamlit run app.py
```

*(Note: `spacy` / `en_core_web_sm` is optional — when missing, `modules/extraction.py` displays a one-line notice on `02_Entity_Extraction` and runs cleanly via its built-in offline regex + Indian gazetteer + fuzzy-matching fallback. PyVis renders offline with embedded `vis-network` assets and zero external CDN calls.)*

---

## 6. Screenshots (Suggested Captures for SIH Presentation)
1. **Command Dashboard (`app.py`)** — Top KPIs, Top-10 Priority Suspects, Live Alert Feed, Risk Histogram & CDR Activity Heatmap.
2. **Network Explorer (`pages/03_Network_Explorer.py`)** — PyVis dark interactive graph colored by Louvain Community with Shortest Path highlighted.
3. **Entity Extraction (`pages/02_Entity_Extraction.py`)** — Colour-coded Hinglish/English FIR highlights with `Mohd Irfan -> P002` resolution.
4. **Pattern & Anomaly Detection (`pages/05_Pattern_Anomaly_Detection.py`)** — Circular money-laundering cycles & shared burner IMEI evidence tables.
5. **360° Suspect Profile (`pages/04_Suspect_Profile.py`)** — Explainable risk pillar breakdown and temporal call/transaction timeline.

---

## 7. 5-Minute Live Demo Script (SIH Jury Walkthrough)
Also available directly inside the **"Demo Mode — 5-Minute Judge Walkthrough Click Path"** box at the top of `app.py`.

- **0:00 – 0:45 | Problem & Dashboard (`app.py`):** Click **"Load Demo Case"** in one click to highlight the 15-member drug + hawala syndicate in the Top-10 Priority Suspects table and Live Alert Feed.
- **0:45 – 1:45 | Unstructured Text to Graph (`pages/02_Entity_Extraction.py`):** Select a Hinglish FIR mentioning `"Mohd Irfan"`, vehicle plate `KA-01-MN-4482`, phone `+91...`, and Rs. 48,500 transfer. Show automatic entity resolution (`Mohd Irfan` -> `P002`) and click **"Add to Graph"**.
- **1:45 – 2:45 | Hidden Connection Discovery (`pages/03_Network_Explorer.py`):** Switch color scheme to **Community (Louvain)**, run **"Shortest Path"** between Kingpin `Vikramjit Singh Gill` and Hyderabad financier `Farhan Siddiqui`, and export an HTML/PNG snapshot.
- **2:45 – 3:45 | Anomaly & ML Detectors (`pages/05_Pattern_Anomaly_Detection.py`):** Step through **Burner Phones (shared IMEIs)**, **Structuring (< Rs. 50k)**, **Circular Money Flows**, and **Isolation Forest**.
- **3:45 – 4:30 | 360° Profile & NL Query (`pages/04_Suspect_Profile.py`, `pages/08_NL_Query.py`):** Open `Vikramjit Singh Gill` to show the Explainable Risk Breakdown chart and AI Investigation Lead; then run `"path between Vikramjit Singh Gill and Farhan Siddiqui"` in the Natural-Language Query bar.
- **4:30 – 5:00 | Dossier Export & Ethics (`pages/07_Investigator_Report.py`, `pages/09_About_Architecture.py`):** Download the instant PDF Case Dossier and conclude on the live benchmark metrics, audit log, and human-in-the-loop governance.

---

## 8. Future Scope
- **CCTNS & ICJS Live Connectors:** Real-time ingestion from CCTNS, Vahan, and FIU-IND STR feeds.
- **Multilingual Indic NER:** Fine-tuned transformer models for Hindi, Kannada, Tamil, Marathi, and Telugu police records.
- **Crypto / Blockchain Forensics:** Wallet-clustering and exchange off-ramp graph linking.
- **Enterprise Graph Store:** Native Neo4j / JanusGraph backend for state- and national-level scale.
