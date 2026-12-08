"""Suspect 360-Degree Intelligence Profile Page."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from modules.ui_components import get_pipeline, render_page_header

st.set_page_config(page_title="Suspect Profile | NetraGraph", page_icon="🕵️", layout="wide")
render_page_header("Suspect 360-Degree Intelligence Dossier")

pipeline = get_pipeline()
datasets = pipeline["datasets"]
G = pipeline["G"]
person_graph = pipeline["person_graph"]
analytics = pipeline["analytics"]

suspect_df: pd.DataFrame = analytics["suspect_table"]
persons_df = datasets["persons"]
cdr_df = datasets["cdr"]
txns_df = datasets["transactions"]
history_df = datasets["criminal_history"]
firs_df = datasets["fir_reports"]

if suspect_df.empty or persons_df.empty:
    st.info("No suspect records available. Load or generate data in Data Ingestion first.")
    st.stop()

options = [f"{r['person_id']} — {r['name']} (Risk: {r['risk_score']:.1f} | {r['predicted_role']})" for _, r in suspect_df.iterrows()]
selected = st.selectbox("Select Suspect / Person of Interest", options, index=0)
pid = selected.split(" — ")[0].strip()

s_row = suspect_df[suspect_df["person_id"] == pid].iloc[0]
p_row = persons_df[persons_df["person_id"] == pid].iloc[0]

def _s(val: object, fallback: str = "") -> str:
    return fallback if val is None or pd.isna(val) or not str(val).strip() else str(val).strip()


name_display = _s(p_row.get("name"), pid)
initials = "".join(w[0].upper() for w in name_display.split()[:2]) or "NG"
aliases_display = _s(p_row.get("aliases"), "None recorded")
age_display = int(float(p_row["age"])) if pd.notna(p_row.get("age")) else "N/A"
area_display = _s(p_row.get("area"), "Unknown")
city_display = _s(p_row.get("city"), "Unknown")
occ_display = _s(p_row.get("occupation"), "Unknown")
col_id, col_lead = st.columns([1.2, 1.8])

with col_id:
    st.markdown(
        f"""
        <div style="display:flex;gap:16px;align-items:center;background:#111827;border:1px solid #1E293B;padding:16px;border-radius:10px;">
          <div style="width:72px;height:72px;border-radius:50%;background:linear-gradient(135deg,#00D4FF,#1D4ED8);
                      display:flex;align-items:center;justify-content:center;font-size:26px;font-weight:800;color:#0A0E17;flex-shrink:0;">
            {initials}
          </div>
          <div>
            <div style="font-size:20px;font-weight:700;color:#F8FAFC;">{name_display} ({pid})</div>
            <div style="color:#94A3B8;font-size:13px;">Aliases: {aliases_display}</div>
            <div style="color:#CBD5E1;font-size:13px;margin-top:4px;">
              Age: {age_display} | {area_display}, {city_display} | {occ_display}
            </div>
            <div style="margin-top:6px;">
              <span style="background:#0F172A;border:1px solid #00D4FF;color:#00D4FF;padding:2px 8px;border-radius:4px;font-size:11px;font-weight:700;">
                {s_row['predicted_role']}
              </span>
              <span style="background:#7F1D1D;color:#FECACA;padding:2px 8px;border-radius:4px;font-size:11px;font-weight:700;margin-left:6px;">
                Priority: {s_row['priority']} ({s_row['risk_score']:.1f}/100)
              </span>
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with col_lead:
    st.markdown("#### AI-Generated Investigation Lead")
    st.warning(s_row["investigation_lead"])
    st.caption(f"Role Justification: {s_row['role_explanation']}")

st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)

# Owned Assets & Identifiers
primary_phone = _s(p_row.get("primary_phone"), "None")
primary_acct = _s(p_row.get("primary_account"), "None")
upi_display = _s(p_row.get("upi_id"), "None")
veh_display = _s(p_row.get("vehicle_plate"), "None")

p_cdr = cdr_df[(cdr_df["caller_id"] == pid) | (cdr_df["receiver_id"] == pid)]
caller_nums = [str(x) for x in cdr_df[cdr_df["caller_id"] == pid]["caller_number"].dropna()]
used_sims = sorted(set(caller_nums).union({primary_phone} if primary_phone != "None" else set()))
used_imeis = sorted(set(str(x) for x in cdr_df[cdr_df["caller_id"] == pid]["imei"].dropna()))

a1, a2, a3, a4 = st.columns(4)
a1.metric("SIMs / Phone Numbers", len(used_sims), f"Primary: {primary_phone}")
a2.metric("IMEI Devices", len(used_imeis), f"Shared Burner IMEIs: {int(s_row['shared_imei_count'])}")
a3.metric("Bank Account / UPI", primary_acct, upi_display)
a4.metric("Registered Vehicle", veh_display, f"Cluster #{int(s_row['community_id'])}")

# Explainable Risk Breakdown Chart & Timeline
c_left, c_right = st.columns([1.0, 1.4])

with c_left:
    pillars = pd.DataFrame(
        {
            "Factor": [
                "Network Centrality (max 20)",
                "Telecom / Burner SIMs (max 20)",
                "Financial Crime Signals (max 25)",
                "FIR & Criminal History (max 20)",
                "Isolation Forest ML (max 10)",
                "Coded Social Chatter (max 5)",
            ],
            "Points": [
                s_row["pts_network"],
                s_row["pts_telecom"],
                s_row["pts_financial"],
                s_row["pts_fir_history"],
                s_row["pts_isolation_forest"],
                s_row["pts_social"],
            ],
        }
    )
    fig_brk = px.bar(
        pillars,
        x="Points",
        y="Factor",
        orientation="h",
        title="Explainable AI Risk Score Breakdown",
        color="Points",
        color_continuous_scale="Turbo",
    )
    fig_brk.update_layout(
        paper_bgcolor="#0A0E17",
        plot_bgcolor="#111827",
        font=dict(color="#E2E8F0"),
        height=360,
        margin=dict(l=15, r=15, t=45, b=20),
        showlegend=False,
    )
    st.plotly_chart(fig_brk, use_container_width=True)

with c_right:
    # Unified calls + transactions timeline
    p_txns = txns_df[(txns_df["from_person_id"] == pid) | (txns_df["to_person_id"] == pid)].copy()
    fig_tl = go.Figure()
    if not p_cdr.empty:
        c_daily = p_cdr.assign(date=p_cdr["timestamp"].fillna("").astype(str).str.slice(0, 10)).groupby("date")["call_id"].count().reset_index()
        fig_tl.add_trace(go.Bar(x=c_daily["date"], y=c_daily["call_id"], name="CDR Calls / Day", marker_color="#00D4FF"))
    if not p_txns.empty:
        t_daily = p_txns.assign(date=p_txns["timestamp"].fillna("").astype(str).str.slice(0, 10)).groupby("date")["amount"].sum().reset_index()
        fig_tl.add_trace(
            go.Scatter(
                x=t_daily["date"],
                y=t_daily["amount"],
                name="Txn Volume (Rs.)",
                yaxis="y2",
                mode="lines+markers",
                line=dict(color="#F59E0B", width=2),
            )
        )
    fig_tl.update_layout(
        title="Temporal Activity Timeline (Calls vs. Financial Volume)",
        paper_bgcolor="#0A0E17",
        plot_bgcolor="#111827",
        font=dict(color="#E2E8F0"),
        height=360,
        margin=dict(l=15, r=15, t=45, b=20),
        yaxis=dict(title="Calls"),
        yaxis2=dict(title="Rs.", overlaying="y", side="right"),
        legend=dict(orientation="h", y=1.08),
    )
    st.plotly_chart(fig_tl, use_container_width=True)

# Linked Associates & Cases
st.subheader("Linked Associates & Multi-Channel Evidence")
assoc_rows = []
if person_graph.has_node(pid):
    for nb in person_graph.neighbors(pid):
        ed = person_graph[pid][nb]
        nb_info = suspect_df[suspect_df["person_id"] == nb]
        assoc_rows.append(
            {
                "person_id": nb,
                "name": str(person_graph.nodes[nb].get("label", nb)),
                "role": str(nb_info.iloc[0]["predicted_role"]) if not nb_info.empty else "",
                "risk_score": float(nb_info.iloc[0]["risk_score"]) if not nb_info.empty else 0.0,
                "channels": ", ".join(ed.get("channels", [])),
                "calls": ed.get("call_count", 0),
                "late_calls": ed.get("late_night_calls", 0),
                "txn_amount_rs": ed.get("txn_amount", 0.0),
                "shared_imeis": ", ".join(ed.get("shared_imeis", [])),
                "edge_weight": ed.get("weight", 0.0),
            }
        )
if assoc_rows:
    st.dataframe(pd.DataFrame(assoc_rows).sort_values("edge_weight", ascending=False), use_container_width=True, hide_index=True)
else:
    st.info("No direct person-to-person links found.")

c_hist, c_firs = st.columns(2)
with c_hist:
    st.subheader("Prior Criminal History")
    ph = history_df[history_df["person_id"] == pid]
    if not ph.empty:
        st.dataframe(ph[["case_number", "year", "ipc_bns_section", "offense_category", "status", "co_accused_ids"]], use_container_width=True, hide_index=True)
    else:
        st.info("No prior criminal history entries.")

with c_firs:
    st.subheader("Active FIR Mentions")
    fir_cases = [
        G.nodes[nb].get("fir_id")
        for nb in G.neighbors(pid)
        if G.nodes[nb].get("node_type") == "Case" and str(G.nodes[nb].get("fir_id", "")).startswith("FIR")
    ] if G.has_node(pid) else []
    pf = firs_df[firs_df["fir_id"].isin(fir_cases)]
    if not pf.empty:
        st.dataframe(pf[["fir_id", "case_number", "date", "city", "event_type", "report_text"]], use_container_width=True, hide_index=True)
    else:
        st.info("No active FIR mentions resolved to this person.")
