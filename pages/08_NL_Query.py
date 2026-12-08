"""Natural-Language Investigation Query Interface."""

from __future__ import annotations

import streamlit as st

from modules.db import log_audit_event
from modules.nl_query import execute_nl_query
from modules.ui_components import get_pipeline, render_page_header

st.set_page_config(page_title="NL Query | NetraGraph", page_icon="◆", layout="wide")
render_page_header(
    "Investigation Query Console",
    "Deterministic natural-language search across actors, shortest paths, shared contacts, financial thresholds, and FIR records",
)

pipeline = get_pipeline()
datasets = pipeline["datasets"]
G = pipeline["G"]
person_graph = pipeline["person_graph"]
analytics = pipeline["analytics"]

st.caption("Local Deterministic Graph Parser · Zero External Network Calls")

examples = [
    "show top 5 key actors",
    "who is connected to Vikramjit Singh Gill",
    "path between Vikramjit Singh Gill and Farhan Siddiqui",
    "common contacts between Mohammed Irfan Khan and Sandeep Kulkarni",
    "transactions above 50000 from ACCT9001001009",
    "show circular flows",
    "show burner phones",
    "firs mentioning Chickpet",
]

if "nl_query_box" not in st.session_state:
    st.session_state["nl_query_box"] = "show top 5 key actors"

st.markdown("**Sample Investigation Queries**")
cols = st.columns(4)
for idx, ex in enumerate(examples):
    if cols[idx % 4].button(ex, key=f"ex_{idx}", width="stretch"):
        st.session_state["nl_query_box"] = ex

query_text = st.text_input(
    "Investigation Query",
    key="nl_query_box",
)

if query_text.strip():
    res = execute_nl_query(query_text, datasets, G, person_graph, analytics)
    log_audit_event("NL_QUERY", {"query": query_text, "intent": res["intent"]})
    st.caption(f"Resolved Intent: `{res['intent']}`")
    st.success(res["answer"])
    if not res["table"].empty:
        st.dataframe(res["table"], width="stretch", hide_index=True)
