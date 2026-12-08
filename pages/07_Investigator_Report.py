"""Investigator Case Dossier Export Page (PDF & HTML)."""

from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components

from modules.db import log_audit_event
from modules.report_gen import generate_html_report, generate_pdf_report
from modules.ui_components import get_pipeline, render_page_header

st.set_page_config(page_title="Investigator Report | NetraGraph", page_icon="◆", layout="wide")
render_page_header(
    "Investigator Dossier Export",
    "Compile structured multi-source findings, priority subject rankings, and recommended enforcement actions into PDF or HTML briefs",
)

pipeline = get_pipeline()
G = pipeline["G"]
analytics = pipeline["analytics"]

c1, c2 = st.columns([2.2, 1.0])
with c1:
    case_title = st.text_input(
        "Case / Operation Title",
        value="Operation Netra — Bengaluru–Mangaluru–Mumbai Narcotics & Hawala Syndicate",
    )
with c2:
    top_n = st.slider("Top Suspects to Include", 5, 25, 12)

html_report = generate_html_report(case_title, G, analytics, top_n=top_n)


def _build_pdf_dossier(
    _title: str = case_title,
    _graph=G,
    _analytics=analytics,
    _top_n: int = top_n,
) -> bytes:
    pdf_data = generate_pdf_report(_title, _graph, _analytics, top_n=min(_top_n, 15))
    log_audit_event("EXPORT_PDF_REPORT", {"case_title": _title, "top_n": _top_n})
    return pdf_data


def _build_html_dossier(
    _title: str = case_title,
    _html: str = html_report,
    _top_n: int = top_n,
) -> bytes:
    log_audit_event("EXPORT_HTML_REPORT", {"case_title": _title, "top_n": _top_n})
    return _html.encode("utf-8")


b1, b2, _ = st.columns([1.1, 1.1, 2.0])
with b1:
    st.download_button(
        "Download PDF Case Dossier",
        data=_build_pdf_dossier,
        file_name="netragraph_case_report.pdf",
        mime="application/pdf",
        key="download_pdf_dossier",
        on_click="ignore",
        type="primary",
        width="stretch",
    )

with b2:
    st.download_button(
        "Download HTML Case Dossier",
        data=_build_html_dossier,
        file_name="netragraph_case_report.html",
        mime="text/html",
        key="download_html_dossier",
        on_click="ignore",
        width="stretch",
    )

st.divider()
st.subheader("Dossier Live Preview")
components.html(html_report, height=720, scrolling=True)
