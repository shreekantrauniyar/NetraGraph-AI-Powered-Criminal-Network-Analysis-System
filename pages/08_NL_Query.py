"""Natural-Language Investigation Query Interface."""

from __future__ import annotations

import os

import streamlit as st

from modules.db import log_audit_event
from modules.nl_query import execute_nl_query
from modules.ui_components import get_pipeline, render_page_header

st.set_page_config(page_title="NL Query | NetraGraph", page_icon="💬", layout="wide")
render_page_header("Natural-Language Investigation Query Engine (100% Offline Rule Parser)")

pipeline = get_pipeline()
datasets = pipeline["datasets"]
G = pipeline["G"]
person_graph = pipeline["person_graph"]
analytics = pipeline["analytics"]

mode_label = (
    "Rule Parser + Optional Anthropic Claude Enrichment (ANTHROPIC_API_KEY detected)"
    if os.environ.get("ANTHROPIC_API_KEY")
    else "Offline Deterministic Intent Parser (No API Key Required)"
)
st.caption(f"Active Mode: `{mode_label}`")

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

st.markdown("**Quick Example Queries:**")
cols = st.columns(4)
for idx, ex in enumerate(examples):
    if cols[idx % 4].button(ex, key=f"ex_{idx}", use_container_width=True):
        st.session_state["nl_query_box"] = ex

query_text = st.text_input(
    "Enter your investigation question",
    key="nl_query_box",
)

if query_text.strip():
    res = execute_nl_query(query_text, datasets, G, person_graph, analytics)
    log_audit_event("NL_QUERY", {"query": query_text, "intent": res["intent"]})
    st.markdown(f"**Intent Detected:** `{res['intent']}`")
    st.success(res["answer"])
    if not res["table"].empty:
        st.dataframe(res["table"], use_container_width=True, hide_index=True)
