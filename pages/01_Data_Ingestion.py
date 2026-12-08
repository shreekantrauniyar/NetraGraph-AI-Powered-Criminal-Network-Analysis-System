"""Data Ingestion & Case Corpus Management Page."""

from __future__ import annotations

import io
import time

import pandas as pd
import streamlit as st
from pypdf import PdfReader

from modules.db import append_dataframe, ensure_database_ready, insert_fir_report, log_audit_event
from modules.ui_components import get_pipeline, render_page_header

st.set_page_config(page_title="Data Ingestion | NetraGraph", page_icon="◆", layout="wide")
render_page_header(
    "Data Ingestion & Corpus Management",
    "Stream structured CDRs, financial ledgers, social logs, and FIR documents into the SQLite graph store",
)

pipeline = get_pipeline()
datasets = pipeline["datasets"]

# Corpus summary strip
m1, m2, m3, m4, m5, m6 = st.columns(6)
m1.metric("Subjects", f"{len(datasets['persons']):,}")
m2.metric("CDR Logs", f"{len(datasets['cdr']):,}")
m3.metric("Transactions", f"{len(datasets['transactions']):,}")
m4.metric("FIR Reports", f"{len(datasets['fir_reports']):,}")
m5.metric("Social Logs", f"{len(datasets['social_media']):,}")
m6.metric("Prior Cases", f"{len(datasets['criminal_history']):,}")

st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

col_a, col_b = st.columns([1.35, 1.0])

with col_a:
    st.subheader("Ingest Evidence Stream")
    target_source = st.selectbox(
        "Target Stream",
        [
            "FIR / Police Reports (TXT / PDF / CSV)",
            "Call Detail Records (CDR CSV)",
            "Financial Transactions (CSV)",
            "Social Media Logs (CSV)",
        ],
    )
    uploaded = st.file_uploader(
        "Select evidence file (CSV, TXT, or PDF)",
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
                prog.progress(100, text="Knowledge graph & risk scores refreshed.")
                st.success(f"Ingested `{uploaded.name}` and updated the unified intelligence graph.")
            except Exception as exc:
                st.error(f"Ingestion error: {exc}")

with col_b:
    st.subheader("Corpus Maintenance")
    st.markdown(
        """
        <div class="ng-workspace-bar" style="margin-bottom:12px;">
            <div style="font-size:13px;font-weight:600;color:#F8FAFC;">Case File OP-NETRA-26 Baseline</div>
            <div style="font-size:12.5px;color:#94A3B8;line-height:1.5;margin-top:4px;">
                Maintains a deterministic local SQLite store (<span class="ng-mono">data/netragraph.db</span>) across
                entity registries, call detail logs, UPI/bank transfers, FIR narratives, social telemetry, and criminal history.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Reset & Reload Baseline Corpus", width="stretch"):
        prog = st.progress(15, text="Regenerating baseline SQLite tables...")
        ensure_database_ready(force_regenerate=True)
        prog.progress(75, text="Rebuilding Knowledge Graph...")
        st.session_state["data_version"] = int(st.session_state.get("data_version", 0)) + 1
        st.cache_resource.clear()
        log_audit_event("DATASET_RESET", "Regenerated baseline case corpus.")
        prog.progress(100, text="Baseline restored.")
        st.success("Baseline case corpus restored cleanly.")

st.divider()
pipeline = get_pipeline()
datasets = pipeline["datasets"]

st.subheader("Evidence Store Inspector")
tabs = st.tabs(
    [
        f"Persons ({len(datasets['persons']):,})",
        f"CDR ({len(datasets['cdr']):,})",
        f"Transactions ({len(datasets['transactions']):,})",
        f"FIR Reports ({len(datasets['fir_reports']):,})",
        f"Social Media ({len(datasets['social_media']):,})",
        f"Criminal History ({len(datasets['criminal_history']):,})",
    ]
)
keys = ["persons", "cdr", "transactions", "fir_reports", "social_media", "criminal_history"]
for tab, k in zip(tabs, keys):
    with tab:
        df = datasets[k]
        st.caption(f"SQLite table `{k}` · showing first 100 of {len(df):,} rows")
        st.dataframe(df.head(100), width="stretch", hide_index=True)
