"""NetraGraph Command Centre — Main Dashboard (SIH 2026 | PS 26189)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from modules.db import ensure_database_ready, log_audit_event
from modules.nl_query import execute_nl_query
from modules.ui_components import get_pipeline, render_page_header

st.set_page_config(
    page_title="NetraGraph | MHA SIH 2026 PS 26189",
    page_icon="🕸️",
    layout="wide",
    initial_sidebar_state="expanded",
)

render_page_header(
    "AI-Powered Criminal Network Analysis & Financial-Telecom Fusion Command Centre"
)

# Sidebar quick controls
with st.sidebar:
    st.markdown("### Command Controls")
    if st.button("Load Demo Case (Auto-Highlight Ring)", type="primary", use_container_width=True):
        ensure_database_ready(force_regenerate=False)
        st.session_state["demo_loaded"] = True
        log_audit_event("LOAD_DEMO_CASE", "Loaded 250-person synthetic dataset with 15-member ring.")
        st.rerun()

    if st.button("Regenerate Synthetic Dataset", use_container_width=True):
        ensure_database_ready(force_regenerate=True)
        st.session_state["data_version"] = int(st.session_state.get("data_version", 0)) + 1
        st.session_state["demo_loaded"] = True
        st.cache_resource.clear()
        st.rerun()

    st.divider()
    st.caption("System Status: 100% Offline Mode | Zero API Keys Required")

pipeline = get_pipeline()
datasets = pipeline["datasets"]
G = pipeline["G"]
person_graph = pipeline["person_graph"]
analytics = pipeline["analytics"]
suspect_df: pd.DataFrame = analytics["suspect_table"]

# Top Demo Callout Banner & Demo Mode 5-Minute Click Path
if "demo_loaded" not in st.session_state:
    st.session_state["demo_loaded"] = False

top_col1, top_col2 = st.columns([3, 1])
with top_col1:
    if st.session_state.get("demo_loaded") and not suspect_df.empty:
        crit_cnt = int((suspect_df["priority"] == "Critical").sum())
        high_cnt = int((suspect_df["priority"] == "High").sum())
        top_cluster = int(suspect_df.iloc[0]["community_id"])
        st.success(
            f"Demo Case Active: Highlighting {crit_cnt} Critical and {high_cnt} High-risk actors "
            f"anchored in Syndicate Cluster #{top_cluster} (Kingpin #1: {suspect_df.iloc[0]['name']})."
        )
    else:
        st.info(
            "Click **Load Demo Case** to activate and highlight the uncovered 15-member drug-trafficking & hawala syndicate."
        )
with top_col2:
    if st.button("Load Demo Case", key="dash_load_demo", type="primary", use_container_width=True):
        ensure_database_ready(force_regenerate=False)
        st.session_state["demo_loaded"] = True
        log_audit_event("LOAD_DEMO_CASE", "Activated demo ring highlight from Dashboard.")
        st.rerun()

with st.expander("Demo Mode — 5-Minute Judge Walkthrough Click Path", expanded=True):
    st.markdown(
        """
        1. **0:00 – 0:45 | Dashboard (`app.py`)**: Click **Load Demo Case** above to auto-highlight the 15-member ring in the Top-10 Priority Suspects and Live Alert Feed.
        2. **0:45 – 1:45 | Entity Extraction (`02_Entity_Extraction`)**: Pick a Hinglish FIR mentioning `"Mohd Irfan"`, vehicle `KA-01-MN-4482`, and Rs. 48,500 transfer; see `P002` alias resolution and click **Add to Graph**.
        3. **1:45 – 2:45 | Network Explorer (`03_Network_Explorer`)**: Color by **Community (Louvain)**, trace **Shortest Path** (`Vikramjit Singh Gill` ↔ `Farhan Siddiqui`), and export HTML/PNG.
        4. **2:45 – 3:45 | Pattern & Anomaly Detection (`05_Pattern_Anomaly_Detection`)**: Walk through **Burner Phones (shared IMEIs)**, **Structuring (< Rs. 50k)**, **Circular Money Flows**, and **Isolation Forest ML**.
        5. **3:45 – 5:00 | 360° Profile, NL Query & Report (`04`, `08`, `07`)**: Inspect `Vikramjit Singh Gill`'s explainable risk breakdown, run `"who is connected to Vikramjit Singh Gill"`, and download the PDF Case Dossier.
        """
    )

if suspect_df.empty:
    st.warning("No records loaded in SQLite. Open Data Ingestion or click Regenerate Synthetic Dataset.")
    st.stop()

# KPI Row
k1, k2, k3, k4, k5 = st.columns(5)
high_risk_count = int(suspect_df["priority"].isin(["Critical", "High"]).sum())
k1.metric("Unified Entities", f"{G.number_of_nodes():,}", f"{len(datasets['persons'])} Persons")
k2.metric("Relationships", f"{G.number_of_edges():,}", f"{person_graph.number_of_edges()} Person Links")
k3.metric("Detected Clusters", f"{suspect_df['community_id'].nunique()}", "Louvain Modularity")
k4.metric("High-Risk Suspects", f"{high_risk_count}", "Critical + High")
k5.metric("Active AI Alerts", f"{len(analytics['alerts'])}", f"{len(analytics['circular_flows'])} Cycles")

# Quick Natural-Language Query Bar
st.markdown("#### Natural-Language Investigation Query Bar")
q_col1, q_col2 = st.columns([5, 1])
with q_col1:
    quick_q = st.text_input(
        "Ask NetraGraph (offline rule-based parser)",
        placeholder="e.g. show top 5 key actors | who is connected to Vikramjit Singh Gill | path between Vikramjit Singh Gill and Farhan Siddiqui",
        label_visibility="collapsed",
        key="dash_nl_query",
    )
with q_col2:
    run_q = st.button("Run Query", use_container_width=True)

if run_q and quick_q.strip():
    q_res = execute_nl_query(quick_q, datasets, G, person_graph, analytics)
    st.markdown(q_res["answer"])
    if not q_res["table"].empty:
        st.dataframe(q_res["table"], use_container_width=True, hide_index=True)

st.divider()

# Top-10 Priority Suspects & Alert Feed
left_col, right_col = st.columns([1.65, 1.0])

with left_col:
    st.subheader("Top-10 Priority Suspects (Explainable Risk Ranking)")
    top10 = suspect_df.head(10)[
        [
            "person_id",
            "name",
            "city",
            "predicted_role",
            "risk_score",
            "key_actor_score",
            "priority",
            "community_id",
            "investigation_lead",
        ]
    ].copy()
    if st.session_state.get("demo_loaded"):
        def _highlight_ring_row(row: pd.Series) -> list[str]:
            if row["priority"] in ("Critical", "High"):
                return ["background-color: rgba(239, 68, 68, 0.18); color: #F8FAFC;"] * len(row)
            return ["background-color: rgba(0, 212, 255, 0.10); color: #E2E8F0;"] * len(row)
        display_top10 = top10.style.apply(_highlight_ring_row, axis=1)
    else:
        display_top10 = top10

    st.dataframe(
        display_top10,
        use_container_width=True,
        hide_index=True,
        column_config={
            "risk_score": st.column_config.ProgressColumn("Risk Score", min_value=0, max_value=100, format="%.1f"),
            "key_actor_score": st.column_config.NumberColumn("Key Actor", format="%.1f"),
            "community_id": st.column_config.NumberColumn("Cluster", format="%d"),
        },
    )

with right_col:
    st.subheader("Live Intelligence Alert Feed")
    for al in analytics["alerts"][:7]:
        css_cls = "ng-alert-card" if al["severity"] == "CRITICAL" else "ng-alert-card ng-alert-high"
        st.markdown(
            f"""
            <div class="{css_cls}">
                <div style="display:flex;justify-content:space-between;font-weight:700;margin-bottom:4px;">
                    <span style="color:#F8FAFC;">[{al['severity']}] {al['entity']}</span>
                    <span style="color:#00D4FF;">{al['score']}</span>
                </div>
                <div style="color:#94A3B8;font-size:11px;margin-bottom:3px;">{al['category']}</div>
                <div style="color:#E2E8F0;">{al['message']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

st.divider()

# Three Plotly Analytical Charts
c1, c2, c3 = st.columns(3)

with c1:
    fig_risk = px.histogram(
        suspect_df,
        x="risk_score",
        color="priority",
        nbins=20,
        title="Population Risk Score Distribution",
        color_discrete_map={
            "Critical": "#EF4444",
            "High": "#F59E0B",
            "Medium": "#00D4FF",
            "Low": "#475569",
        },
    )
    fig_risk.update_layout(
        paper_bgcolor="#0A0E17",
        plot_bgcolor="#111827",
        font=dict(color="#E2E8F0"),
        height=340,
        margin=dict(l=15, r=15, t=45, b=20),
    )
    st.plotly_chart(fig_risk, use_container_width=True)

with c2:
    cdr_df = datasets["cdr"].copy()
    if not cdr_df.empty:
        dt = pd.to_datetime(cdr_df["timestamp"], errors="coerce")
        cdr_df["hour"] = dt.dt.hour
        cdr_df["dow"] = dt.dt.day_name().str.slice(0, 3)
        dow_order = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        piv = cdr_df.pivot_table(index="dow", columns="hour", values="call_id", aggfunc="count", fill_value=0)
        piv = piv.reindex([d for d in dow_order if d in piv.index])
        fig_heat = go.Figure(
            data=go.Heatmap(
                z=piv.values,
                x=[f"{h:02d}:00" for h in piv.columns],
                y=piv.index.tolist(),
                colorscale="Viridis",
            )
        )
    else:
        fig_heat = go.Figure()
    fig_heat.update_layout(
        title="CDR Call Activity Heatmap (Day × Hour IST)",
        paper_bgcolor="#0A0E17",
        plot_bgcolor="#111827",
        font=dict(color="#E2E8F0"),
        height=340,
        margin=dict(l=15, r=15, t=45, b=20),
    )
    st.plotly_chart(fig_heat, use_container_width=True)

with c3:
    firs_df = datasets["fir_reports"]
    if not firs_df.empty:
        ev_counts = firs_df["event_type"].value_counts().reset_index()
        ev_counts.columns = ["event_type", "count"]
        fig_ev = px.bar(
            ev_counts,
            x="event_type",
            y="count",
            color="count",
            title="FIR Case & Crime Event Breakdown",
            color_continuous_scale="Teal",
        )
    else:
        fig_ev = go.Figure()
    fig_ev.update_layout(
        paper_bgcolor="#0A0E17",
        plot_bgcolor="#111827",
        font=dict(color="#E2E8F0"),
        height=340,
        margin=dict(l=15, r=15, t=45, b=20),
        showlegend=False,
    )
    st.plotly_chart(fig_ev, use_container_width=True)
