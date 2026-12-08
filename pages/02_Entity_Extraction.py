"""Entity Extraction & Entity Resolution Workbench."""

from __future__ import annotations

import json
import time

import pandas as pd
import streamlit as st

from modules.db import append_dataframe, insert_fir_report, log_audit_event
from modules.extraction import ENTITY_COLORS, build_resolution_index, extract_entities, get_spacy_warning
from modules.ui_components import get_pipeline, render_page_header

st.set_page_config(page_title="Entity Extraction | NetraGraph", page_icon="◆", layout="wide")
render_page_header(
    "NLP Entity Extraction & Resolution",
    "Automated extraction of persons, phones, UPI handles, bank accounts, vehicles, and crime events from unstructured reports",
)

spacy_warn = get_spacy_warning()
if spacy_warn:
    st.info(spacy_warn)

pipeline = get_pipeline()
datasets = pipeline["datasets"]
persons_df = datasets["persons"]
firs_df = datasets["fir_reports"]

mode = st.radio(
    "Input Source",
    ["Select Existing FIR Report", "Paste Custom FIR / Intelligence Text"],
    horizontal=True,
)

default_text = (
    "On 02/11/2026 at 01:45 IST near Chickpet Market Hub, surveillance spotted white SUV KA-01-MN-4482 "
    "linked to Mohd Irfan (+919845012345). Structured transfers of Rs. 48,500 were routed via "
    "agarwal.fx@okicici (ACCT9001001009) to Vicky Bhai at Indiranagar 100ft Rd for Deccan Logistics Pvt Ltd seizure."
)

selected_meta = None
if mode == "Select Existing FIR Report" and not firs_df.empty:
    fir_labels = [f"{r['fir_id']} | {r['case_number']} | {r['city']} ({r['event_type']})" for _, r in firs_df.iterrows()]
    choice = st.selectbox("Select FIR Document", fir_labels)
    idx = fir_labels.index(choice)
    row = firs_df.iloc[idx]
    selected_meta = row.to_dict()
    input_text = st.text_area("Document Text", value=str(row["report_text"]), height=140)
else:
    input_text = st.text_area("Paste Unstructured FIR, Case Diary, or Intercept Log", value=default_text, height=150)

res_index = build_resolution_index(persons_df)
result = extract_entities(input_text, persons_df=persons_df, res_index=res_index)

st.caption(
    f"Parser: {result['engine']} · Entities Extracted: {len(result['entities'])} · Crime Events: {len(result['events'])}"
)

# Clean unboxed typographic entity key
legend_items = " &nbsp;·&nbsp; ".join(
    f'<span style="font-size:11.5px;color:#CBD5E1;font-weight:500;">'
    f'<span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:{col};margin-right:5px;"></span>'
    f'{lbl}</span>'
    for lbl, col in ENTITY_COLORS.items()
)
st.markdown(f'<div style="margin-bottom:10px;line-height:1.7;">{legend_items}</div>', unsafe_allow_html=True)
st.markdown(result["highlighted_html"], unsafe_allow_html=True)
st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

c1, c2 = st.columns([1.4, 1.0])
with c1:
    st.subheader("Extracted & Resolved Entities")
    ent_df = pd.DataFrame(result["entities"])
    if not ent_df.empty:
        st.dataframe(
            ent_df[["type", "value", "confidence", "source", "resolved_id", "resolved_name"]],
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("No entities detected in the current text.")

with c2:
    st.subheader("Crime Events & Entity Links")
    if result["events"]:
        st.dataframe(pd.DataFrame(result["events"]), width="stretch", hide_index=True)
    else:
        st.info("No explicit crime event triggers detected.")

    if result["resolved_links"]:
        st.markdown("**Resolved Entity-to-Person Links**")
        st.dataframe(pd.DataFrame(result["resolved_links"]), width="stretch", hide_index=True)

with st.expander("Structured Extraction Payload (JSON)"):
    st.code(
        json.dumps(
            {
                "engine": result["engine"],
                "events": result["events"],
                "entities": result["entities"],
                "resolved_links": result["resolved_links"],
            },
            indent=2,
        ),
        language="json",
    )

st.divider()
if st.button("Add Extracted Entities & Report to Unified Graph", type="primary"):
    if not input_text.strip():
        st.warning("Please enter non-empty text before adding to the graph.")
    else:
        src_id = f"FIR_CUSTOM_{int(time.time()) % 100000}"
        ev_label = result["events"][0]["event"] if result["events"] else "intelligence_note"
        insert_fir_report(
            fir_id=src_id,
            case_number=f"CR-2026-{int(time.time()) % 10000}",
            date="2026-10-30",
            police_station=selected_meta["police_station"] if selected_meta else "Cyber & Narcotics Cell",
            city=selected_meta["city"] if selected_meta else "Bengaluru",
            event_type=ev_label,
            ipc_bns_section="BNS Sec 111",
            report_text=input_text.strip(),
        )
        if result["entities"]:
            rows = [
                {
                    "source_id": src_id,
                    "entity_type": e["type"],
                    "entity_value": e["value"],
                    "resolved_person_id": e.get("resolved_id") or "",
                    "confidence": float(e["confidence"]),
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                for e in result["entities"]
            ]
            append_dataframe("ingested_entities", pd.DataFrame(rows))
        st.session_state["data_version"] = int(st.session_state.get("data_version", 0)) + 1
        st.cache_resource.clear()
        log_audit_event("ADD_EXTRACTED_TO_GRAPH", {"source_id": src_id, "entity_count": len(result["entities"])})
        st.success(f"Added `{src_id}` ({len(result['entities'])} entities) into SQLite & rebuilt Knowledge Graph.")
