"""Data Ingestion & Pipeline Control Page."""

from __future__ import annotations

import io
import time

import pandas as pd
import streamlit as st
from pypdf import PdfReader

from modules.db import append_dataframe, ensure_database_ready, insert_fir_report, log_audit_event
from modules.ui_components import get_pipeline, render_page_header

st.set_page_config(page_title="Data Ingestion | NetraGraph", page_icon="📥", layout="wide")
render_page_header("Multi-Source Data Ingestion & SQLite Fusion Pipeline")

col_a, col_b = st.columns([1.2, 1.0])

with col_a:
    st.subheader("Upload Evidence Files (CSV / TXT / PDF)")
    target_source = st.selectbox(
        "Target Ingestion Stream",
        ["FIR / Police Reports (TXT / PDF / CSV)", "Call Detail Records (CDR CSV)", "Financial Transactions (CSV)", "Social Media Logs (CSV)"],
    )
    uploaded = st.file_uploader(
        "Select file to ingest into SQLite & rebuild graph",
        type=["csv", "txt", "pdf"],
    )

    if uploaded is not None:
        if st.button("Run Ingestion Pipeline", type="primary"):
            prog = st.progress(0, text="Validating uploaded file...")
            time.sleep(0.15)
            try:
                if target_source.startswith("FIR"):
                    raw_text = ""
                    if uploaded.name.lower().endswith(".pdf"):
                        reader = PdfReader(io.BytesIO(uploaded.read()))
                        raw_text = "\n".join(page.extract_text() or "" for page in reader.pages)
                        prog.progress(35, text="Extracted text from PDF...")
                    elif uploaded.name.lower().endswith(".csv"):
                        df_up = pd.read_csv(uploaded)
                        req_cols = {"fir_id", "case_number", "date", "police_station", "city", "event_type", "ipc_bns_section", "report_text"}
                        if not req_cols.issubset(set(df_up.columns)):
                            st.error(f"CSV must contain columns: {sorted(req_cols)}")
                            st.stop()
                        added = append_dataframe("fir_reports", df_up[list(req_cols)])
                        prog.progress(85, text=f"Inserted {added} FIR records into SQLite...")
                    else:
                        raw_text = uploaded.read().decode("utf-8", errors="ignore")
                        prog.progress(35, text="Decoded plain-text FIR document...")

                    if raw_text.strip():
                        new_id = f"FIR_UP_{int(time.time()) % 100000}"
                        insert_fir_report(
                            fir_id=new_id,
                            case_number=f"CR-2026-{int(time.time()) % 10000}",
                            date="2026-10-30",
                            police_station="Uploaded Unit PS",
                            city="Bengaluru",
                            event_type="seizure",
                            ipc_bns_section="BNS Sec 111",
                            report_text=raw_text.strip()[:4000],
                        )
                        prog.progress(85, text=f"Stored {new_id} in SQLite fir_reports...")
                else:
                    if not uploaded.name.lower().endswith(".csv"):
                        st.error("Please upload a CSV file for CDR, Transactions, or Social Media streams.")
                        st.stop()
                    df_up = pd.read_csv(uploaded)
                    prog.progress(45, text=f"Parsed {len(df_up)} rows...")
                    table_map = {
                        "Call Detail Records (CDR CSV)": "cdr",
                        "Financial Transactions (CSV)": "transactions",
                        "Social Media Logs (CSV)": "social_media",
                    }
                    tbl = table_map[target_source]
                    added = append_dataframe(tbl, df_up)
                    prog.progress(85, text=f"Inserted {added} new row(s) into {tbl}...")

                st.session_state["data_version"] = int(st.session_state.get("data_version", 0)) + 1
                st.cache_resource.clear()
                log_audit_event("DATA_INGESTED", {"file": uploaded.name, "stream": target_source})
                prog.progress(100, text="Knowledge graph & AI risk scores refreshed!")
                st.success(f"Successfully ingested `{uploaded.name}` and updated the unified graph.")
            except Exception as exc:
                st.error(f"Ingestion error: {exc}")

with col_b:
    st.subheader("Sample Dataset Controls")
    st.write(
        "The project ships with a deterministic **100% SYNTHETIC** dataset containing "
        "250 persons, 8,000 CDRs, 3,000 bank/UPI transactions, 60 FIRs, 150 social posts, "
        "and 65 criminal history records."
    )
    if st.button("Reset & Reload Clean Sample Data", use_container_width=True):
        prog = st.progress(15, text="Regenerating synthetic CSV & SQLite tables...")
        ensure_database_ready(force_regenerate=True)
        prog.progress(75, text="Rebuilding Knowledge Graph...")
        st.session_state["data_version"] = int(st.session_state.get("data_version", 0)) + 1
        st.cache_resource.clear()
        log_audit_event("DATASET_RESET", "Regenerated clean synthetic dataset.")
        prog.progress(100, text="Ready!")
        st.success("Synthetic sample dataset regenerated cleanly.")

st.divider()
pipeline = get_pipeline()
datasets = pipeline["datasets"]

st.subheader("SQLite Live Table Explorer")
tabs = st.tabs(["Persons (250)", "CDR (8,000)", "Transactions (3,000)", "FIR Reports (60)", "Social Media (150)", "Criminal History"])
keys = ["persons", "cdr", "transactions", "fir_reports", "social_media", "criminal_history"]
for tab, k in zip(tabs, keys):
    with tab:
        df = datasets[k]
        st.caption(f"Total rows in SQLite `{k}`: **{len(df):,}**")
        st.dataframe(df.head(100), use_container_width=True, hide_index=True)
