"""Pattern, Anomaly & Link Prediction Detection Workbench."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from modules.ui_components import get_pipeline, render_page_header

st.set_page_config(page_title="Pattern & Anomaly Detection | NetraGraph", page_icon="◆", layout="wide")
render_page_header(
    "Pattern, Anomaly & ML Detection",
    "Automated multi-layer detection across telecom device reuse, structuring, money-laundering cycles, and Isolation Forest anomalies",
)

pipeline = get_pipeline()
analytics = pipeline["analytics"]
suspect_df: pd.DataFrame = analytics["suspect_table"]

d1, d2, d3, d4 = st.columns(4)
d1.metric("Flagged Burner IMEIs", f"{len(analytics['burner_phones']['imei_table']):,}")
d2.metric("Structuring Accounts", f"{len(analytics['structuring']):,}")
d3.metric("Laundering Cycles", f"{len(analytics['circular_flows']):,}")
d4.metric("Isolation Forest Outliers", f"{int(suspect_df['iso_flagged'].sum()):,}")

st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

tabs = st.tabs(
    [
        "Burner Phones & IMEIs",
        "Late-Night Bursts",
        "Structuring / Smurfing",
        "Circular Money Flows",
        "Rapid Pass-Through",
        "Repeat Offenders",
        "Isolation Forest ML",
        "Link Prediction",
    ]
)

with tabs[0]:
    st.subheader("Burner-Phone & Shared IMEI Detector")
    st.caption(
        "Flags IMEI hardware devices rotating multiple SIM cards or shared across multiple suspects."
    )
    burner = analytics["burner_phones"]
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Flagged IMEIs (Multi-SIM / Multi-Owner)**")
        st.dataframe(burner["imei_table"], width="stretch", hide_index=True)
    with c2:
        st.markdown("**Suspects Rotating Multiple SIMs**")
        st.dataframe(burner["person_sim_table"], width="stretch", hide_index=True)

with tabs[1]:
    st.subheader("Late-Night Call Burst Detector (23:00 – 04:59 IST)")
    st.caption(
        "Identifies suspects with elevated nocturnal call volume typical of smuggling dispatch windows."
    )
    st.dataframe(analytics["late_night"], width="stretch", hide_index=True)

with tabs[2]:
    st.subheader("Structuring / Smurfing Detector (Sub-Rs. 50,000 Transfers)")
    st.caption(
        "Detects repeated inbound deposits clustered between Rs. 45,000 and Rs. 49,999 below cash reporting thresholds."
    )
    st.dataframe(analytics["structuring"], width="stretch", hide_index=True)

with tabs[3]:
    st.subheader("Circular Money-Laundering Flow Detector (Cycle Detection)")
    st.caption(
        "Runs directed Strongly Connected Component cycle analysis on banking/UPI transfers to uncover round-tripping hawala loops."
    )
    cyc_df = analytics["circular_flows"]
    if not cyc_df.empty:
        st.dataframe(cyc_df, width="stretch", hide_index=True)
    else:
        st.info("No circular money flows detected.")

with tabs[4]:
    st.subheader("Rapid In-Out Pass-Through Mule Account Detector")
    st.caption(
        "Flags accounts receiving large inflows and forwarding >= 75% of funds outward within 4 hours."
    )
    pt_df = analytics["passthrough"]
    if not pt_df.empty:
        st.dataframe(pt_df, width="stretch", hide_index=True)
    else:
        st.info("No rapid pass-through accounts detected.")

with tabs[5]:
    st.subheader("Multi-Case Repeat Offenders")
    st.caption(
        "Aggregates prior criminal history cases (NDPS, PMLA, BNS 111, IPC 420) with resolved active FIR mentions."
    )
    st.dataframe(analytics["repeat_offenders"], width="stretch", hide_index=True)

with tabs[6]:
    st.subheader("Isolation Forest Unsupervised Behavioural Anomaly Detection")
    st.caption(
        "Trains an offline scikit-learn Isolation Forest across 12 standardized telecom, financial, graph, and criminal features."
    )
    iso_df = suspect_df[suspect_df["iso_flagged"]][
        [
            "person_id", "name", "city", "predicted_role", "iso_anomaly_score",
            "risk_score", "unique_sims", "late_night_calls", "structured_rx",
            "passthrough_events", "cycle_count", "fir_mentions",
        ]
    ]
    st.dataframe(iso_df, width="stretch", hide_index=True)

with tabs[7]:
    st.subheader("Link Prediction: Probable Hidden Connections (Adamic-Adar & Jaccard)")
    st.caption(
        "Predicts unrecorded relationships between elevated-risk actors based on shared neighborhood topology."
    )
    st.dataframe(analytics["link_predictions"], width="stretch", hide_index=True)
