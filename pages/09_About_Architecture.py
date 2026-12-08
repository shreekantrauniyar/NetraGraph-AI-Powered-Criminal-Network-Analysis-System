"""System Architecture, Evaluation Benchmarks, Governance & Audit Log Page."""

from __future__ import annotations

import streamlit as st

from modules.analytics import evaluate_ring_detection
from modules.db import get_ground_truth_ring, load_table
from modules.ui_components import get_pipeline, render_page_header

st.set_page_config(page_title="Architecture & Governance | NetraGraph", page_icon="◆", layout="wide")
render_page_header(
    "System Architecture & Governance",
    "End-to-end fusion pipeline, detection benchmark evaluation, human-in-the-loop controls, and immutable audit log",
)

pipeline = get_pipeline()
suspect_df = pipeline["analytics"]["suspect_table"]
gt_ring = get_ground_truth_ring()
metrics = evaluate_ring_detection(suspect_df, gt_ring, risk_threshold=30.0)

st.subheader("Detection Benchmark Performance")
st.caption("Evaluated against the 15-member planted multi-channel syndicate inside the 250-subject baseline corpus")
b1, b2, b3, b4 = st.columns(4)
b1.metric("Ring Recall", f"{metrics['recall']}%", f"{metrics['true_positives']} / {metrics['total_ring']} Ring Members", delta_color="off")
b2.metric("Precision", f"{metrics['precision']}%", f"False Positives: {metrics['false_positives']}", delta_color="off")
b3.metric("F1-Score", f"{metrics['f1']}%", "Threshold >= 30 or ML Outlier", delta_color="off")
b4.metric("Top-15 Ranking Recall", f"{metrics['top_15_recall']}%", "Ring Concentration in Top 15", delta_color="off")

st.divider()

st.subheader("Data-to-Intelligence Fusion Architecture")
st.markdown(
    """
    <style>
      .ng-arch-grid {
        display: grid;
        grid-template-columns: repeat(5, minmax(0, 1fr));
        gap: 12px;
        margin: 10px 0 18px 0;
      }
      @media (max-width: 1120px) {
        .ng-arch-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      }
    </style>
    <div class="ng-arch-grid">
      <div style="background:#111827;border:1px solid #1E293B;border-radius:8px;padding:16px;">
        <div class="ng-mono" style="font-size:11px;color:#38BDF8;font-weight:600;margin-bottom:6px;">01 · INGESTION</div>
        <div style="font-size:14px;font-weight:600;color:#F8FAFC;margin-bottom:6px;">Multi-Source Evidence Store</div>
        <div style="font-size:12px;color:#94A3B8;line-height:1.5;">
          Normalizes CDR logs, UPI/bank ledgers, FIR narratives, social telemetry, and criminal history into SQLite (<span class="ng-mono">netragraph.db</span>).
        </div>
      </div>
      <div style="background:#111827;border:1px solid #1E293B;border-radius:8px;padding:16px;">
        <div class="ng-mono" style="font-size:11px;color:#38BDF8;font-weight:600;margin-bottom:6px;">02 · RESOLUTION</div>
        <div style="font-size:14px;font-weight:600;color:#F8FAFC;margin-bottom:6px;">Offline NLP & Alias Merging</div>
        <div style="font-size:12px;color:#94A3B8;line-height:1.5;">
          Combines regex extractors, gazetteers, optional spaCy NER, and RapidFuzz matching to merge aliases, phones, vehicles, and UPI IDs.
        </div>
      </div>
      <div style="background:#111827;border:1px solid #1E293B;border-radius:8px;padding:16px;">
        <div class="ng-mono" style="font-size:11px;color:#38BDF8;font-weight:600;margin-bottom:6px;">03 · FUSION GRAPH</div>
        <div style="font-size:14px;font-weight:600;color:#F8FAFC;margin-bottom:6px;">Knowledge Graph Engine</div>
        <div style="font-size:12px;color:#94A3B8;line-height:1.5;">
          Builds an 8-type NetworkX <span class="ng-mono">MultiDiGraph</span> and weighted person-projection graph with temporal window filtering.
        </div>
      </div>
      <div style="background:#111827;border:1px solid #1E293B;border-radius:8px;padding:16px;">
        <div class="ng-mono" style="font-size:11px;color:#38BDF8;font-weight:600;margin-bottom:6px;">04 · SCORING & ML</div>
        <div style="font-size:14px;font-weight:600;color:#F8FAFC;margin-bottom:6px;">Detectors & Risk Engine</div>
        <div style="font-size:12px;color:#94A3B8;line-height:1.5;">
          Runs Louvain clustering, Adamic-Adar link prediction, 6 rule-based crime detectors, and a 12-feature Isolation Forest model.
        </div>
      </div>
      <div style="background:#111827;border:1px solid #1E293B;border-radius:8px;padding:16px;">
        <div class="ng-mono" style="font-size:11px;color:#38BDF8;font-weight:600;margin-bottom:6px;">05 · WORKBENCH</div>
        <div style="font-size:14px;font-weight:600;color:#F8FAFC;margin-bottom:6px;">Command & Dossier Output</div>
        <div style="font-size:12px;color:#94A3B8;line-height:1.5;">
          Delivers interactive PyVis link graphs, corridor heatmaps, deterministic NL search, and printable PDF/HTML case briefs.
        </div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

c1, c2 = st.columns(2)
with c1:
    st.subheader("Governance & Explainability")
    st.markdown(
        """
        - **Human-in-the-Loop Mandate:** Every risk score, role assessment, and predicted link operates strictly as an investigative lead requiring analyst verification and legal authorization.
        - **Transparent Risk Decomposition:** Composite scores (0–100) decompose across six auditable signals: Network Centrality, Telecom Reuse, Financial Velocity, FIR/History, Isolation Forest, and Social Telemetry.
        - **Immutable Audit Trail:** Every corpus reload, evidence ingestion, natural-language query, and dossier export is logged in SQLite `audit_log`.
        - **Data Privacy:** All subjects, phone identifiers, accounts, and incident reports in the baseline corpus are strictly synthetic.
        """
    )

with c2:
    st.subheader("Deployment & Integration Roadmap")
    st.markdown(
        """
        - **Records System Connectors:** Adapter interfaces for CCTNS, Vahan registry queries, and FIU-IND Suspicious Transaction Report (STR) feeds.
        - **Multilingual Indic NER:** Domain-adapted transformer models for Hindi, Kannada, Tamil, Marathi, Telugu, and Hinglish case diaries.
        - **On-Chain Financial Correlation:** Wallet clustering and VASP off-ramp correlation alongside UPI/NEFT transaction graphs.
        - **Distributed Graph Persistence:** Drop-in repository driver migration from NetworkX/SQLite to Neo4j or JanusGraph for multi-million node scale.
        """
    )

st.divider()
st.subheader("System Audit Log")
try:
    audit_df = load_table("audit_log").sort_values("id", ascending=False).head(25)
    st.dataframe(audit_df, width="stretch", hide_index=True)
except Exception as exc:
    st.warning(f"Audit log unavailable: {exc}")
