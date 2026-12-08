"""Case Dossier Report Generator (PDF via ReportLab & HTML via Jinja2)."""

from __future__ import annotations

import io
from datetime import datetime, timezone
from typing import Any, Dict
from xml.sax.saxutils import escape as xml_escape

import networkx as nx
import pandas as pd
from jinja2 import Template
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>NetraGraph Investigation Dossier - {{ case_title }}</title>
<style>
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: #0B101B; color: #E2E8F0; margin: 0; padding: 28px; }
  .container { max-width: 1020px; margin: auto; background: #111827; border: 1px solid #1E293B; border-radius: 10px; padding: 30px; }
  .banner { background: #162032; border: 1px solid #1E293B; border-radius: 8px; padding: 14px 18px; margin-bottom: 22px; }
  .eyebrow { font-size: 11px; letter-spacing: 0.09em; text-transform: uppercase; color: #38BDF8; font-weight: 600; margin-bottom: 4px; }
  h1, h2 { color: #F8FAFC; margin-top: 24px; }
  h1 { font-size: 22px; margin-top: 8px; }
  h2 { font-size: 16px; border-bottom: 1px solid #1E293B; padding-bottom: 6px; }
  .kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 16px 0 24px; }
  .kpi { background: #0F172A; border: 1px solid #1E293B; border-radius: 8px; padding: 14px; text-align: center; }
  .kpi .val { font-size: 22px; font-weight: 700; color: #F8FAFC; font-variant-numeric: tabular-nums; }
  .kpi .lbl { font-size: 11px; color: #94A3B8; text-transform: uppercase; margin-top: 2px; }
  table { width: 100%; border-collapse: collapse; margin: 12px 0 24px; font-size: 13px; font-variant-numeric: tabular-nums; }
  th, td { border: 1px solid #1E293B; padding: 8px 10px; text-align: left; }
  th { background: #0F172A; color: #94A3B8; font-weight: 600; font-size: 12px; }
  .tier { font-weight: 600; font-size: 12px; }
  .Critical { color: #F87171; }
  .High { color: #FBBF24; }
  .footer { margin-top: 32px; font-size: 12px; color: #64748B; border-top: 1px solid #1E293B; padding-top: 16px; }
</style>
</head>
<body>
<div class="container">
  <div class="banner">
    <div class="eyebrow">NetraGraph Intelligence Workbench · Case File OP-NETRA-26</div>
    <span style="color:#94A3B8;font-size:13px;">Automated Multi-Source Intelligence Dossier — Generated {{ generated_at }}</span>
  </div>
  <h1>{{ case_title }}</h1>
  <p style="color:#CBD5E1;line-height:1.55;">{{ executive_summary }}</p>

  <div class="kpis">
    <div class="kpi"><div class="val">{{ kpis.entities }}</div><div class="lbl">Graph Entities</div></div>
    <div class="kpi"><div class="val">{{ kpis.edges }}</div><div class="lbl">Relationships</div></div>
    <div class="kpi"><div class="val">{{ kpis.clusters }}</div><div class="lbl">Louvain Clusters</div></div>
    <div class="kpi"><div class="val">{{ kpis.high_risk }}</div><div class="lbl">Critical/High Actors</div></div>
  </div>

  <h2>Top Priority Key Actors & Explainable AI Leads</h2>
  <table>
    <thead>
      <tr><th>ID</th><th>Name</th><th>Role</th><th>Risk</th><th>Priority</th><th>AI Investigation Lead</th></tr>
    </thead>
    <tbody>
    {% for row in top_suspects %}
      <tr>
        <td>{{ row.person_id }}</td>
        <td><strong>{{ row.name }}</strong></td>
        <td>{{ row.predicted_role }}</td>
        <td>{{ row.risk_score }}/100</td>
        <td><span class="tier {{ row.priority }}">{{ row.priority }}</span></td>
        <td>{{ row.investigation_lead }}</td>
      </tr>
    {% endfor %}
    </tbody>
  </table>

  <h2>Key Anomaly & Pattern Findings</h2>
  <ul>
    <li><strong>Burner Phones / Shared IMEIs:</strong> {{ findings.burner_imeis }} flagged IMEIs exhibiting multi-SIM rotation or cross-suspect handoff.</li>
    <li><strong>Structuring / Smurfing:</strong> {{ findings.structuring }} accounts receiving sub-Rs. 50,000 structured deposits.</li>
    <li><strong>Circular Hawala Flows:</strong> {{ findings.cycles }} closed multi-hop money-laundering cycles detected.</li>
    <li><strong>Rapid Pass-Through Accounts:</strong> {{ findings.passthrough }} accounts forwarding >=75% of funds within 4 hours.</li>
    <li><strong>Repeat Multi-Case Offenders:</strong> {{ findings.repeat_offenders }} actors linked to 2+ FIR/historical cases.</li>
  </ul>

  <h2>Recommended Investigative Actions (Human-in-the-Loop)</h2>
  <ol>
  {% for act in actions %}
    <li>{{ act }}</li>
  {% endfor %}
  </ol>

  <div class="footer">
    Disclaimer: NetraGraph outputs are decision-support leads requiring human investigator verification, due process, and judicial authorization before enforcement action. All records in this demo are 100% synthetic.
  </div>
</div>
</body>
</html>
"""


def _build_actions(analytics: Dict[str, Any]) -> list[str]:
    top = analytics["suspect_table"].head(3)
    top_names = ", ".join(f"{r['name']} ({r['person_id']})" for _, r in top.iterrows())
    return [
        f"Seek judicial authorization for financial freeze & FIU-IND STR correlation on top central hubs: {top_names}.",
        "Subpoena telecom KYC and tower-dump correlation for IMEIs shared across multiple suspects (e.g., 358901234567891 / 358901234567892 / 358901234567893).",
        "Issue look-out & vehicle surveillance alerts along the Mangaluru Port -> Hubballi -> Yeshwanthpur -> Indiranagar corridor.",
        "Audit structured sub-Rs. 50,000 deposits and rapid pass-through bullion/forex accounts under PMLA Sec 3/4.",
        "Cross-verify predicted hidden links via human field intelligence before formal charge-sheeting under BNS Sec 111 / NDPS.",
    ]


def generate_html_report(
    case_title: str,
    G: nx.MultiDiGraph,
    analytics: Dict[str, Any],
    top_n: int = 12,
) -> str:
    """Render a standalone styled HTML intelligence dossier."""
    suspect_df: pd.DataFrame = analytics["suspect_table"]
    high_risk = int((suspect_df["priority"].isin(["Critical", "High"])).sum())
    kpis = {
        "entities": G.number_of_nodes(),
        "edges": G.number_of_edges(),
        "clusters": int(suspect_df["community_id"].nunique()),
        "high_risk": high_risk,
    }
    findings = {
        "burner_imeis": len(analytics["burner_phones"]["imei_table"]),
        "structuring": len(analytics["structuring"]),
        "cycles": len(analytics["circular_flows"]),
        "passthrough": len(analytics["passthrough"]),
        "repeat_offenders": len(analytics["repeat_offenders"]),
    }
    summary = (
        f"Automated multi-source fusion across CDR, banking/UPI transactions, FIR narratives, social posts, "
        f"and criminal history identified {high_risk} Critical/High-priority actors organized around a multi-city "
        f"narcotics and hawala laundering syndicate."
    )
    tpl = Template(HTML_TEMPLATE)
    return tpl.render(
        case_title=case_title,
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        executive_summary=summary,
        kpis=kpis,
        top_suspects=suspect_df.head(top_n).to_dict(orient="records"),
        findings=findings,
        actions=_build_actions(analytics),
    )


def generate_pdf_report(
    case_title: str,
    G: nx.MultiDiGraph,
    analytics: Dict[str, Any],
    top_n: int = 10,
) -> bytes:
    """Generate a clean, printable PDF intelligence dossier via ReportLab."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "NGTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=6,
    )
    h2_style = ParagraphStyle(
        "NGH2",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#0369A1"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle("NGBody", parent=styles["Normal"], fontSize=9.5, leading=13)
    cell_style = ParagraphStyle("NGCell", parent=styles["Normal"], fontSize=8, leading=10)

    suspect_df: pd.DataFrame = analytics["suspect_table"]
    high_risk = int((suspect_df["priority"].isin(["Critical", "High"])).sum())

    elements = [
        Paragraph(f"NetraGraph Case Dossier: {xml_escape(case_title)}", title_style),
        Paragraph(
            f"<b>NetraGraph Intelligence Workbench · Case File OP-NETRA-26</b> &nbsp;|&nbsp; "
            f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            body_style,
        ),
        Spacer(1, 8),
        Paragraph(
            f"Unified Graph Summary: <b>{G.number_of_nodes()}</b> entities, <b>{G.number_of_edges()}</b> relationships, "
            f"<b>{suspect_df['community_id'].nunique()}</b> Louvain communities, and <b>{high_risk}</b> Critical/High-risk actors.",
            body_style,
        ),
        Paragraph("Top Priority Suspects & Explainable Leads", h2_style),
    ]

    table_data = [["ID", "Name", "Role", "Risk", "Investigation Lead"]]
    for _, r in suspect_df.head(top_n).iterrows():
        lead_clean = xml_escape(str(r["investigation_lead"]).replace("₹", "Rs. "))
        name_clean = xml_escape(str(r["name"]))
        role_clean = xml_escape(str(r["predicted_role"]))
        table_data.append(
            [
                xml_escape(str(r["person_id"])),
                Paragraph(f"<b>{name_clean}</b>", cell_style),
                Paragraph(role_clean, cell_style),
                f"{r['risk_score']:.1f}",
                Paragraph(lead_clean, cell_style),
            ]
        )

    tbl = Table(table_data, colWidths=[1.3 * cm, 3.2 * cm, 2.8 * cm, 1.3 * cm, 9.2 * cm], repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ]
        )
    )
    elements.append(tbl)

    elements.append(Paragraph("Anomaly Detector Summary", h2_style))
    elements.append(
        Paragraph(
            f"- Burner / Shared IMEIs flagged: <b>{len(analytics['burner_phones']['imei_table'])}</b><br/>"
            f"- Structuring (sub-Rs. 50,000) receivers: <b>{len(analytics['structuring'])}</b><br/>"
            f"- Circular money-laundering cycles: <b>{len(analytics['circular_flows'])}</b><br/>"
            f"- Rapid pass-through accounts: <b>{len(analytics['passthrough'])}</b><br/>"
            f"- Multi-case repeat offenders: <b>{len(analytics['repeat_offenders'])}</b>",
            body_style,
        )
    )

    elements.append(Paragraph("Recommended Investigative Actions", h2_style))
    for idx, act in enumerate(_build_actions(analytics), start=1):
        elements.append(Paragraph(f"{idx}. {xml_escape(act)}", body_style))

    elements.append(Spacer(1, 10))
    elements.append(
        Paragraph(
            "<i>Ethics & Governance Notice: All leads are decision-support indicators generated from 100% synthetic data "
            "and require human investigator validation prior to legal action.</i>",
            cell_style,
        )
    )
    doc.build(elements)
    return buf.getvalue()
