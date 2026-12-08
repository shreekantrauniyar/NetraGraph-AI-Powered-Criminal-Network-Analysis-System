"""Investigator Case Dossier Export Page (PDF & HTML)."""

from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components

from modules.db import log_audit_event
from modules.report_gen import generate_html_report, generate_pdf_report
from modules.ui_components import get_pipeline, render_page_header

st.set_page_config(page_title="Investigator Report | NetraGraph", page_icon="📄", layout="wide")
render_page_header("Automated Investigator Dossier & Evidence Report Generator")

pipeline = get_pipeline()
G = pipeline["G"]
analytics = pipeline["analytics"]

c1, c2 = st.columns([2, 1])
with c1:
    case_title = st.text_input(
        "Case / Operation Title",
        value="Operation Netra — Bengaluru-Mangaluru-Mumbai Narcotics & Hawala Syndicate",
    )
with c2:
    top_n = st.slider("Top Suspects to Include", 5, 25, 12)

html_report = generate_html_report(case_title, G, analytics, top_n=top_n)
pdf_bytes = generate_pdf_report(case_title, G, analytics, top_n=min(top_n, 15))

b1, b2, _ = st.columns([1, 1, 2])
with b1:
    if st.download_button(
        "Download PDF Case Dossier",
        data=pdf_bytes,
        file_name="netragraph_case_report.pdf",
        mime="application/pdf",
        type="primary",
        use_container_width=True,
    ):
        log_audit_event("EXPORT_PDF_REPORT", {"case_title": case_title, "top_n": top_n})

with b2:
    if st.download_button(
        "Download HTML Case Dossier",
        data=html_report.encode("utf-8"),
        file_name="netragraph_case_report.html",
        mime="text/html",
        use_container_width=True,
    ):
        log_audit_event("EXPORT_HTML_REPORT", {"case_title": case_title, "top_n": top_n})

st.subheader("Live Dossier Preview")
components.html(html_report, height=720, scrolling=True)
