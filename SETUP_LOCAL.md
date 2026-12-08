# Local VS Code Setup & Troubleshooting Guide — NetraGraph

This guide covers running **NetraGraph – AI-Powered Criminal Network Analysis System** locally in VS Code on **Windows**, **macOS**, or **Linux** (Python 3.10 – 3.12). The system runs **100% offline** after package installation and requires **no API keys**.

---

## 1. Prerequisites

- Python **3.10**, **3.11**, or **3.12** (`python --version` or `python3 --version`)
- VS Code with the **Python** extension (`ms-python.python`)

Open the project folder in VS Code (`File -> Open Folder...`), then open the integrated terminal (`Ctrl+`` ` / `Cmd+`` `).

---

## 2. Create a Virtual Environment & Install Dependencies

### Windows (PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```
*(If PowerShell blocks script activation, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or use Command Prompt: `.venv\Scripts\activate.bat`.)*

### macOS / Linux (bash/zsh)
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Optional: Enable spaCy English NER Model
NetraGraph works out of the box using its offline regex + Indian gazetteer + fuzzy-matching extractor (it shows a single-line fallback notice on the Entity Extraction page if spaCy is absent). If you also want spaCy NER:
```bash
pip install spacy>=3.7.0
python -m spacy download en_core_web_sm
```

---

## 3. Generate Data, Run Tests & Launch

```bash
# 1. Generate synthetic dataset & SQLite database (data/netragraph.db)
python data/generate_data.py

# 2. Run stdlib sanity checks (schemas, SQLite counts, planted ring signals)
python tests/test_stdlib_sanity.py

# 3. Run full detection & benchmark suite (Recall / Precision / F1 / Paths)
pytest -s tests/test_detection.py

# 4. Launch Streamlit Command Centre
streamlit run app.py
```

The app will open automatically in your browser at **http://localhost:8501**.

---

## 4. Troubleshooting Common Issues

1. **`ModuleNotFoundError: No module named 'streamlit'` (or `pandas`, `networkx`, `pyvis`, etc.)**
   - Ensure your virtual environment is activated (`(.venv)` prefix in terminal) and in VS Code select the `.venv` interpreter via `Ctrl+Shift+P` -> **Python: Select Interpreter**.
2. **Port `8501` already in use**
   - Run on an alternate port: `streamlit run app.py --server.port 8502`.
3. **Blank white or spinning box in `03_Network_Explorer` (PyVis graph)**
   - NetraGraph already embeds PyVis assets with `cdn_resources="in_line"` for offline use. Wait 1–2 seconds for `vis-network` Barnes-Hut physics stabilization, or lower **Min Person Risk Score** / switch **Graph Focus Mode** if your filters excluded all nodes.
4. **One-line warning banner on `02_Entity_Extraction` about `spacy` or `en_core_web_sm`**
   - Expected behaviour when spaCy is omitted; the regex + gazetteer + fuzzy resolver handles all Indian entities offline without error. To remove the warning, install `spacy` and `en_core_web_sm` as shown above.
5. **`reportlab` PDF export errors or missing fonts**
   - Dynamic text is XML-escaped and currency uses `Rs.` instead of unsupported Unicode glyph fonts so standard PDF fonts work out of the box on Windows, macOS, and Linux.
6. **Resetting corrupted or modified SQLite state**
   - Open **01_Data_Ingestion** -> click **Reset & Reload Clean Sample Data**, or run `python data/generate_data.py` in the terminal.
