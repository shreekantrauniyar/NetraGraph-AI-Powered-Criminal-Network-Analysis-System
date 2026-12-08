"""Suspect 360-Degree Intelligence Profile Page."""

from __future__ import annotations

import html
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from modules.ui_components import get_pipeline, render_page_header, style_plotly_fig

st.set_page_config(page_title="Suspect Profile | NetraGraph", page_icon="◆", layout="wide")
render_page_header(
    "Suspect 360° Intelligence Dossier",
    "Unified subject profile, explainable multi-channel risk decomposition, temporal activity, and corroborating evidence",
)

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

prio = str(s_row["priority"])
prio_color = "#F87171" if prio == "Critical" else ("#FBBF24" if prio == "High" else ("#38BDF8" if prio == "Medium" else "#94A3B8"))

col_id, col_lead = st.columns([1.25, 1.75])

with col_id:
    st.markdown(
        f"""
        <div style="display:flex;gap:16px;align-items:center;background:#111827;border:1px solid #1E293B;padding:18px;border-radius:8px;">
          <div style="width:64px;height:64px;border-radius:8px;background:#162032;border:1px solid #334155;
                      display:flex;align-items:center;justify-content:center;font-size:22px;font-weight:700;color:#F8FAFC;flex-shrink:0;">
            {html.escape(initials)}
          </div>
          <div style="min-width:0;">
            <div style="font-size:19px;font-weight:600;color:#F8FAFC;line-height:1.25;">
              {html.escape(name_display)}
              <span class="ng-mono" style="font-size:13px;color:#94A3B8;font-weight:500;">· {html.escape(pid)}</span>
            </div>
            <div style="color:#94A3B8;font-size:12.5px;margin-top:3px;">Aliases: {html.escape(aliases_display)}</div>
            <div style="color:#CBD5E1;font-size:12.5px;margin-top:4px;">
              Age {age_display} · {html.escape(area_display)}, {html.escape(city_display)} · {html.escape(occ_display)}
            </div>
            <div style="margin-top:8px;font-size:12px;display:flex;flex-direction:column;gap:3px;">
              <span style="color:#38BDF8;font-weight:600;">{html.escape(str(s_row['predicted_role']))}</span>
              <span class="ng-mono" style="color:{prio_color};font-weight:600;">
                <span class="ng-sev-dot" style="background:{prio_color};"></span>{html.escape(prio)} Priority ({s_row['risk_score']:.1f}/100)
              </span>
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with col_lead:
    st.markdown(
        f"""
        <div style="background:#111827;border:1px solid #1E293B;padding:16px 18px;border-radius:8px;height:100%;">
          <div style="font-size:11.5px;font-weight:600;letter-spacing:0.06em;text-transform:uppercase;color:#94A3B8;margin-bottom:6px;">
            Investigative Assessment & Lead Summary
          </div>
          <div style="color:#F1F5F9;font-size:13.5px;line-height:1.5;">{html.escape(str(s_row['investigation_lead']))}</div>
          <div style="color:#94A3B8;font-size:12px;margin-top:8px;">
            <strong>Role Rationale:</strong> {html.escape(str(s_row['role_explanation']))}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

# Owned Assets & Identifiers
primary_phone = _s(p_row.get("primary_phone"), "None")
primary_acct = _s(p_row.get("primary_account"), "None")
upi_display = _s(p_row.get("upi_id"), "None")
veh_display = _s(p_row.get("vehicle_plate"), "None")

p_cdr = cdr_df[(cdr_df["caller_id"] == pid) | (cdr_df["receiver_id"] == pid)]
caller_nums = [str(x) for x in cdr_df[cdr_df["caller_id"] == pid]["caller_number"].dropna()]
used_sims = sorted(set(caller_nums).union({primary_phone} if primary_phone != "None" else set()))
used_imeis = sorted(set(str(x) for x in cdr_df[cdr_df["caller_id"] == pid]["imei"].dropna()))

st.markdown(
    f"""
    <div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-bottom:14px;">
      <div style="background:#111827;border:1px solid #1E293B;border-radius:8px;padding:14px 16px;">
        <div style="font-size:12px;color:#94A3B8;margin-bottom:4px;">SIMs / Numbers</div>
        <div class="ng-mono" style="font-size:22px;font-weight:700;color:#F8FAFC;">{len(used_sims)}</div>
        <div class="ng-mono" style="font-size:11.5px;color:#94A3B8;margin-top:3px;">Primary: {html.escape(primary_phone)}</div>
      </div>
      <div style="background:#111827;border:1px solid #1E293B;border-radius:8px;padding:14px 16px;">
        <div style="font-size:12px;color:#94A3B8;margin-bottom:4px;">IMEI Devices</div>
        <div class="ng-mono" style="font-size:22px;font-weight:700;color:#F8FAFC;">{len(used_imeis)}</div>
        <div class="ng-mono" style="font-size:11.5px;color:#94A3B8;margin-top:3px;">Shared Burner IMEIs: {int(s_row['shared_imei_count'])}</div>
      </div>
      <div style="background:#111827;border:1px solid #1E293B;border-radius:8px;padding:14px 16px;">
        <div style="font-size:12px;color:#94A3B8;margin-bottom:4px;">Bank Account</div>
        <div class="ng-mono" style="font-size:18px;font-weight:700;color:#F8FAFC;margin-top:2px;word-break:break-all;">{html.escape(primary_acct)}</div>
        <div class="ng-mono" style="font-size:11.5px;color:#94A3B8;margin-top:4px;">{html.escape(upi_display)}</div>
      </div>
      <div style="background:#111827;border:1px solid #1E293B;border-radius:8px;padding:14px 16px;">
        <div style="font-size:12px;color:#94A3B8;margin-bottom:4px;">Registered Vehicle</div>
        <div class="ng-mono" style="font-size:18px;font-weight:700;color:#F8FAFC;margin-top:2px;">{html.escape(veh_display)}</div>
        <div class="ng-mono" style="font-size:11.5px;color:#94A3B8;margin-top:4px;">Syndicate Cluster #{int(s_row['community_id'])}</div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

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
        color="Points",
        color_continuous_scale=[
            [0.0, "#1E3A5F"],
            [0.5, "#0284C7"],
            [0.85, "#F59E0B"],
            [1.0, "#EF4444"],
        ],
    )
    fig_brk.update_coloraxes(showscale=False)
    style_plotly_fig(fig_brk, title="Explainable Risk Score Decomposition", height=360, show_legend=False)
    fig_brk.update_layout(xaxis_title="Weighted Risk Points", yaxis_title=None)
    st.plotly_chart(fig_brk, width="stretch")

with c_right:
    p_txns = txns_df[(txns_df["from_person_id"] == pid) | (txns_df["to_person_id"] == pid)].copy()
    fig_tl = go.Figure()
    if not p_cdr.empty:
        c_daily = p_cdr.assign(date=p_cdr["timestamp"].fillna("").astype(str).str.slice(0, 10)).groupby("date")["call_id"].count().reset_index()
        fig_tl.add_trace(go.Bar(x=c_daily["date"], y=c_daily["call_id"], name="CDR Calls / Day", marker_color="#38BDF8"))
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
    style_plotly_fig(fig_tl, title="Temporal Activity Timeline (Calls vs. Financial Volume)", height=360, show_legend=True)
    fig_tl.update_layout(
        margin=dict(l=18, r=18, t=64, b=24),
        yaxis=dict(title="Calls", gridcolor="rgba(148, 163, 184, 0.10)"),
        yaxis2=dict(title="Rs.", overlaying="y", side="right", showgrid=False, tickfont=dict(color="#94A3B8", size=11)),
        legend=dict(orientation="h", y=1.01, yanchor="bottom", x=0.0, font=dict(size=11)),
    )
    st.plotly_chart(fig_tl, width="stretch")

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
    st.dataframe(pd.DataFrame(assoc_rows).sort_values("edge_weight", ascending=False), width="stretch", hide_index=True)
else:
    st.info("No direct person-to-person links found.")

c_hist, c_firs = st.columns(2)
with c_hist:
    st.subheader("Prior Criminal History")
    ph = history_df[history_df["person_id"] == pid]
    if not ph.empty:
        st.dataframe(ph[["case_number", "year", "ipc_bns_section", "offense_category", "status", "co_accused_ids"]], width="stretch", hide_index=True)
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
        st.dataframe(pf[["fir_id", "case_number", "date", "city", "event_type", "report_text"]], width="stretch", hide_index=True)
    else:
        st.info("No active FIR mentions resolved to this person.")
