"""About, Architecture, Benchmark Metrics, Ethics & Future Scope Page."""

from __future__ import annotations

import streamlit as st

from modules.analytics import evaluate_ring_detection
from modules.db import get_ground_truth_ring, load_table
from modules.ui_components import get_pipeline, render_page_header

st.set_page_config(page_title="About & Architecture | NetraGraph", page_icon="🏛️", layout="wide")
render_page_header("System Architecture, Detection Benchmarks, Governance & Future Scope")

pipeline = get_pipeline()
suspect_df = pipeline["analytics"]["suspect_table"]
gt_ring = get_ground_truth_ring()
metrics = evaluate_ring_detection(suspect_df, gt_ring, risk_threshold=30.0)

st.subheader("1. Automated Planted-Ring Detection Benchmark (250 Persons, 15-Member Ring)")
b1, b2, b3, b4 = st.columns(4)
b1.metric("Ring Recall", f"{metrics['recall']}%", f"{metrics['true_positives']} / {metrics['total_ring']} Ring Members")
b2.metric("Precision", f"{metrics['precision']}%", f"False Positives: {metrics['false_positives']}")
b3.metric("F1-Score", f"{metrics['f1']}%", "Threshold >= 30 or IsoForest")
b4.metric("Top-15 Ranking Recall", f"{metrics['top_15_recall']}%", "Planted Ring in Top 15")

st.divider()

st.subheader("2. System Architecture & Data-to-Intelligence Pipeline")
st.markdown(
    """
    ```
    +-------------------------------------------------------------------------+
    |  MULTI-SOURCE INGESTION (CSV / TXT / PDF / SQLite: data/netragraph.db)  |
    |  [CDR Logs]  [UPI/Bank Txns]  [FIRs/Hinglish]  [Social]  [Prior Cases]  |
    +------------------------------------+------------------------------------+
                                         |
                                         v
    +-------------------------------------------------------------------------+
    |  OFFLINE NLP & ENTITY RESOLUTION (modules/extraction.py)                |
    |  spaCy + Regex + Indian Gazetteers + RapidFuzz Alias Merging            |
    |  (e.g., "Mohd Irfan" <-> "Mohammed Irfan Khan" <-> Phone <-> Account)   |
    +------------------------------------+------------------------------------+
                                         |
                                         v
    +-------------------------------------------------------------------------+
    |  UNIFIED KNOWLEDGE GRAPH (modules/graph_builder.py)                     |
    |  NetworkX MultiDiGraph (8 Node Types, 7 Edge Types) + Person Projection |
    +------------------------------------+------------------------------------+
                                         |
                                         v
    +-------------------------------------------------------------------------+
    |  AI ANALYTICS & ANOMALY ENGINE (modules/analytics.py)                   |
    |  Centrality | Louvain | Adamic-Adar | 7 Detectors | Isolation Forest    |
    |  Explainable 0-100 Risk Breakdown + Plain-English Investigation Leads   |
    +------------------------------------+------------------------------------+
                                         |
                                         v
    +-------------------------------------------------------------------------+
    |  COMMAND CENTRE UI & REPORTS (Streamlit + PyVis + Plotly + ReportLab)   |
    +-------------------------------------------------------------------------+
    ```
    """
)

c1, c2 = st.columns(2)
with c1:
    st.subheader("3. Responsible AI, Governance & Ethics")
    st.markdown(
        """
        - **Human-in-the-Loop Mandate:** Every score, role label, and predicted link is strictly a decision-support lead requiring human investigator corroboration and judicial authorization.
        - **Full Explainability (XAI):** Composite risk scores (0–100) decompose transparently into 6 auditable pillars (Network, Telecom, Financial, FIR/History, Isolation Forest, Social) plus plain-English lead narratives.
        - **Role-Based Access Control (RBAC):** Designed for tiered agency clearance (Field IO, Supervisory SP, Nodal Cyber/EOW Analyst).
        - **Immutable Audit Logging:** Every dataset load, entity ingestion, query, and report export is timestamped in SQLite `audit_log`.
        - **Privacy & Synthetic Compliance:** All 250 individuals, phone numbers, IMEIs, accounts, and FIRs in this demo are 100% synthetic.
        """
    )

with c2:
    st.subheader("4. Future Scope (Production MHA Deployment)")
    st.markdown(
        """
        - **CCTNS & ICJS Integration:** Direct real-time ingestion adapters for Crime and Criminal Tracking Network & Systems (CCTNS), Vahan, and FIU-IND STR feeds.
        - **Multilingual Indic NLP:** Transformer NER fine-tuned on Hindi, Kannada, Tamil, Marathi, Telugu, and Hinglish police diaries.
        - **Crypto & Blockchain Tracing:** On-chain wallet clustering & VASP off-ramp correlation for darknet narcotics payments.
        - **Enterprise Graph Persistence:** Drop-in migration from NetworkX/SQLite to Neo4j / JanusGraph for multi-crore entity scale.
        """
    )

st.subheader("5. Live Audit Log (SQLite `audit_log`)")
try:
    audit_df = load_table("audit_log").sort_values("id", ascending=False).head(25)
    st.dataframe(audit_df, use_container_width=True, hide_index=True)
except Exception as exc:
    st.warning(f"Audit log unavailable: {exc}")
