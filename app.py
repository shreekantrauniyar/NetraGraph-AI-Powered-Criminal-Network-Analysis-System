"""NetraGraph Command Overview — Main Intelligence Workbench."""

from __future__ import annotations

import html
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from modules.db import ensure_database_ready, log_audit_event
from modules.nl_query import execute_nl_query
from modules.ui_components import get_pipeline, render_page_header, style_plotly_fig

st.set_page_config(
    page_title="Command Overview | NetraGraph",
    page_icon="◆",
    layout="wide",
    initial_sidebar_state="expanded",
)

render_page_header(
    "Command Overview",
    "Multi-source telecom, financial, and criminal intelligence fusion across Case OP-NETRA-26",
)

# Sidebar operations
with st.sidebar:
    st.markdown("### Case Operations")
    if st.button("Focus Priority Syndicate", type="primary", width="stretch"):
        ensure_database_ready(force_regenerate=False)
        st.session_state["demo_loaded"] = True
        log_audit_event("LOAD_DEMO_CASE", "Focused 15-member syndicate ring in Command Overview.")
        st.rerun()

    if st.button("Reset Case Database", width="stretch"):
        ensure_database_ready(force_regenerate=True)
        st.session_state["data_version"] = int(st.session_state.get("data_version", 0)) + 1
        st.session_state["demo_loaded"] = True
        st.cache_resource.clear()
        st.rerun()

    st.divider()
    st.caption("Local SQLite + NetworkX Fusion  ·  Offline Mode")

pipeline = get_pipeline()
datasets = pipeline["datasets"]
G = pipeline["G"]
person_graph = pipeline["person_graph"]
analytics = pipeline["analytics"]
suspect_df: pd.DataFrame = analytics["suspect_table"]

if "demo_loaded" not in st.session_state:
    st.session_state["demo_loaded"] = False

top_col1, top_col2 = st.columns([3.4, 1.0])
with top_col1:
    if st.session_state.get("demo_loaded") and not suspect_df.empty:
        crit_cnt = int((suspect_df["priority"] == "Critical").sum())
        high_cnt = int((suspect_df["priority"] == "High").sum())
        top_cluster = int(suspect_df.iloc[0]["community_id"])
        st.success(
            f"Demo Case Active: Highlighting {crit_cnt} Critical and {high_cnt} High-risk actors "
            f"anchored in Syndicate Cluster #{top_cluster} (Primary Hub: {suspect_df.iloc[0]['name']})."
        )
    else:
        st.markdown(
            f"""
            <div class="ng-workspace-bar">
                <div style="font-size:13.5px;font-weight:600;color:#F8FAFC;">
                    Operation Netra — Bengaluru–Mangaluru–Mumbai Corridor
                </div>
                <div style="font-size:12px;color:#94A3B8;">
                    {len(datasets['persons']):,} Subjects · {len(datasets['cdr']):,} CDR Records ·
                    {len(datasets['transactions']):,} Financial Transfers · {len(datasets['fir_reports']):,} Case FIRs
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
with top_col2:
    btn_label = "Refresh Ring Focus" if st.session_state.get("demo_loaded") else "Focus Syndicate Ring"
    if st.button(btn_label, key="dash_load_demo", type="primary", width="stretch"):
        ensure_database_ready(force_regenerate=False)
        st.session_state["demo_loaded"] = True
        log_audit_event("LOAD_DEMO_CASE", "Activated syndicate ring highlight from Command Overview.")
        st.rerun()

if suspect_df.empty:
    st.warning("No records loaded in SQLite. Open Data Ingestion or click Reset Case Database.")
    st.stop()

st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

# KPI Row
k1, k2, k3, k4, k5 = st.columns(5)
high_risk_count = int(suspect_df["priority"].isin(["Critical", "High"]).sum())
k1.metric("Unified Entities", f"{G.number_of_nodes():,}", f"{len(datasets['persons']):,} Persons", delta_color="off")
k2.metric("Graph Relationships", f"{G.number_of_edges():,}", f"{person_graph.number_of_edges():,} Person Links", delta_color="off")
k3.metric("Detected Clusters", f"{suspect_df['community_id'].nunique()}", "Louvain Communities", delta_color="off")
k4.metric("High-Risk Actors", f"{high_risk_count}", "Critical + High", delta_color="off")
k5.metric("Active Risk Alerts", f"{len(analytics['alerts'])}", f"{len(analytics['circular_flows'])} Money Cycles", delta_color="off")

# Quick Natural-Language Query Bar
st.markdown("##### Intelligence Query")
q_col1, q_col2 = st.columns([5.2, 1.0])
with q_col1:
    quick_q = st.text_input(
        "Investigation Query",
        placeholder="Ask across the graph: show top 5 key actors  ·  who is connected to Vikramjit Singh Gill  ·  show circular flows",
        label_visibility="collapsed",
        key="dash_nl_query",
    )
with q_col2:
    run_q = st.button("Analyze", width="stretch")

if run_q and quick_q.strip():
    q_res = execute_nl_query(quick_q, datasets, G, person_graph, analytics)
    st.markdown(q_res["answer"])
    if not q_res["table"].empty:
        st.dataframe(q_res["table"], width="stretch", hide_index=True)

st.divider()

# Top-10 Priority Suspects & Alert Feed
left_col, right_col = st.columns([1.85, 1.0])

with left_col:
    st.subheader("Priority Suspects")
    st.caption("Composite risk ranking across graph centrality, telecom anomalies, financial velocity, and FIR history")
    top10 = suspect_df.head(10)[
        [
            "person_id",
            "name",
            "city",
            "predicted_role",
            "risk_score",
            "priority",
            "community_id",
        ]
    ].copy()
    if st.session_state.get("demo_loaded"):
        def _highlight_ring_row(row: pd.Series) -> list[str]:
            if row["priority"] in ("Critical", "High"):
                return ["background-color: rgba(239, 68, 68, 0.14); color: #F8FAFC;"] * len(row)
            return ["background-color: rgba(56, 189, 248, 0.08); color: #E2E8F0;"] * len(row)
        display_top10 = top10.style.apply(_highlight_ring_row, axis=1)
    else:
        display_top10 = top10

    st.dataframe(
        display_top10,
        width="stretch",
        hide_index=True,
        height=440,
        column_config={
            "person_id": st.column_config.TextColumn("ID", width=58),
            "name": st.column_config.TextColumn("Subject", width=155),
            "city": st.column_config.TextColumn("City", width=86),
            "predicted_role": st.column_config.TextColumn("Role", width=145),
            "risk_score": st.column_config.ProgressColumn("Risk", min_value=0, max_value=100, format="%.1f", width=110),
            "priority": st.column_config.TextColumn("Tier", width=70),
            "community_id": st.column_config.NumberColumn("Cluster", format="%d", width=62),
        },
    )

with right_col:
    st.subheader("Intelligence Alert Feed")
    st.caption(f"Showing top {min(6, len(analytics['alerts']))} automated detections by severity")
    for al in analytics["alerts"][:6]:
        is_crit = al["severity"] == "CRITICAL"
        sev_col = "#F87171" if is_crit else "#FBBF24"
        sev_label = "Critical" if is_crit else "High"
        st.markdown(
            f"""
            <div class="ng-alert-card">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;gap:8px;">
                    <div style="font-weight:600;color:#F8FAFC;font-size:13px;">
                        <span class="ng-sev-dot" style="background:{sev_col};"></span>{html.escape(str(al['entity']))}
                    </div>
                    <span class="ng-mono" style="color:{sev_col};font-size:11.5px;font-weight:600;">
                        {sev_label} · {html.escape(str(al['score']))}
                    </span>
                </div>
                <div style="color:#64748B;font-size:11px;font-weight:500;margin-bottom:4px;">{html.escape(str(al['category']))}</div>
                <div style="color:#CBD5E1;font-size:12.5px;line-height:1.45;">{html.escape(str(al['message']))}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

st.divider()

# Three Harmonized Analytical Charts
c1, c2, c3 = st.columns(3)

with c1:
    fig_risk = px.histogram(
        suspect_df,
        x="risk_score",
        color="priority",
        nbins=20,
        category_orders={"priority": ["Critical", "High", "Medium", "Low"]},
        color_discrete_map={
            "Critical": "#EF4444",
            "High": "#F59E0B",
            "Medium": "#38BDF8",
            "Low": "#334155",
        },
    )
    style_plotly_fig(fig_risk, title="Population Risk Score Distribution", height=340)
    fig_risk.update_layout(
        xaxis_title="Composite Risk Score",
        yaxis_title="Subjects",
        legend=dict(
            orientation="v",
            yanchor="top",
            y=0.96,
            xanchor="right",
            x=0.98,
            title=None,
            bgcolor="rgba(17, 24, 39, 0.78)",
            font=dict(size=10.5),
        ),
        bargap=0.08,
    )
    st.plotly_chart(fig_risk, width="stretch")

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
                x=[f"{h:02d}" for h in piv.columns],
                y=piv.index.tolist(),
                xgap=1,
                ygap=1,
                colorscale=[
                    [0.0, "#0F172A"],
                    [0.35, "#1E3A5F"],
                    [0.70, "#0284C7"],
                    [1.0, "#38BDF8"],
                ],
                colorbar=dict(thickness=10, len=0.85, tickfont=dict(size=10, color="#94A3B8")),
            )
        )
    else:
        fig_heat = go.Figure()
    style_plotly_fig(fig_heat, title="CDR Activity Heatmap (Day × Hour IST)", height=340, show_legend=False)
    fig_heat.update_layout(xaxis_title="Hour (IST)", yaxis_title=None)
    st.plotly_chart(fig_heat, width="stretch")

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
            color_continuous_scale=[
                [0.0, "#1E3A5F"],
                [0.5, "#0284C7"],
                [1.0, "#38BDF8"],
            ],
        )
        fig_ev.update_coloraxes(showscale=False)
    else:
        fig_ev = go.Figure()
    style_plotly_fig(fig_ev, title="FIR Case Event Distribution", height=340, show_legend=False)
    fig_ev.update_layout(xaxis_title=None, yaxis_title="FIR Count")
    st.plotly_chart(fig_ev, width="stretch")
