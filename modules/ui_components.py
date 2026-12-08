"""Shared Streamlit UI styling, chart theming, caching pipeline, and PyVis graph builder."""

from __future__ import annotations

import html
import re
from typing import Any, Dict, Iterable, Optional

import networkx as nx
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from pyvis.network import Network

from modules.analytics import run_full_analytics
from modules.db import ensure_database_ready, load_all_datasets, load_table
from modules.graph_builder import NODE_COLORS, build_knowledge_graph


COMMUNITY_PALETTE = [
    "#38BDF8", "#F59E0B", "#EF4444", "#10B981", "#A78BFA",
    "#F472B6", "#60A5FA", "#A3E635", "#FB923C", "#2DD4BF",
]

UI_FONT_STACK = (
    '"Plus Jakarta Sans", "Manrope", "SF Pro Display", -apple-system, '
    'BlinkMacSystemFont, "Segoe UI", sans-serif'
)
MONO_FONT_STACK = (
    '"JetBrains Mono", "IBM Plex Mono", "SFMono-Regular", Consolas, monospace'
)


def inject_command_centre_css() -> None:
    """Apply a cohesive obsidian-and-slate intelligence workstation theme across all pages."""
    st.markdown(
        f"""
        <style>
        :root {{
            --ng-bg: #0B101B;
            --ng-surface: #111827;
            --ng-surface-2: #162032;
            --ng-border: #1E293B;
            --ng-border-strong: #334155;
            --ng-text: #F1F5F9;
            --ng-text-muted: #94A3B8;
            --ng-text-dim: #64748B;
            --ng-accent: #38BDF8;
            --ng-critical: #EF4444;
            --ng-high: #F59E0B;
            --ng-ok: #10B981;
        }}

        html, body, [class*="css"] {{
            font-family: {UI_FONT_STACK};
            letter-spacing: 0.008em;
        }}

        .stApp {{
            background-color: var(--ng-bg);
            color: var(--ng-text);
        }}

        /* Subtle top toolbar cleanup — remove prototype Deploy button & menu chrome */
        [data-testid="stToolbar"] [data-testid="stAppDeployButton"],
        [data-testid="stToolbar"] [data-testid="stDeployButton"],
        [data-testid="stToolbar"] [data-testid="stMainMenu"],
        .stAppDeployButton,
        #MainMenu,
        footer {{
            display: none !important;
        }}
        header[data-testid="stHeader"] {{
            background: rgba(11, 16, 27, 0.72) !important;
            backdrop-filter: blur(8px);
        }}

        /* Main container spacing */
        .block-container {{
            padding-top: 3.1rem !important;
            padding-bottom: 2.5rem !important;
            max-width: 1520px;
        }}

        /* Sidebar architecture & navigation polish */
        [data-testid="stSidebar"] {{
            background-color: #0D1422;
            border-right: 1px solid var(--ng-border);
        }}
        [data-testid="stSidebar"]::before {{
            content: "NETRAGRAPH";
            display: block;
            font-family: {MONO_FONT_STACK};
            font-size: 13px;
            font-weight: 700;
            letter-spacing: 0.14em;
            color: #F8FAFC;
            padding: 18px 20px 4px 20px;
        }}
        [data-testid="stSidebarNav"] {{
            padding-top: 8px;
        }}
        [data-testid="stSidebarNav"] ul {{
            padding: 0 10px;
        }}
        a[data-testid="stSidebarNavLink"] {{
            border-radius: 6px;
            margin-bottom: 2px;
            padding: 6px 10px !important;
            transition: background-color 140ms ease, color 140ms ease;
        }}
        a[data-testid="stSidebarNavLink"]:hover {{
            background-color: rgba(56, 189, 248, 0.08);
        }}
        a[data-testid="stSidebarNavLink"][aria-current="page"] {{
            background-color: rgba(56, 189, 248, 0.12);
            border: 1px solid rgba(56, 189, 248, 0.25);
        }}
        a[data-testid="stSidebarNavLink"] span,
        a[data-testid="stSidebarNavLink"] p {{
            font-size: 13.5px !important;
            font-weight: 500;
            color: #CBD5E1;
        }}
        a[data-testid="stSidebarNavLink"][aria-current="page"] span,
        a[data-testid="stSidebarNavLink"][aria-current="page"] p {{
            color: #F8FAFC !important;
            font-weight: 600 !important;
        }}
        /* Rename the root 'app' nav label cleanly */
        [data-testid="stSidebarNav"] li:first-child a[data-testid="stSidebarNavLink"] p {{
            font-size: 0 !important;
            line-height: normal !important;
        }}
        [data-testid="stSidebarNav"] li:first-child a[data-testid="stSidebarNavLink"] p::after {{
            content: "Command Overview";
            font-size: 13.5px !important;
            color: inherit !important;
        }}

        /* Multiselect chips — muted obsidian steel instead of bright cyan */
        [data-baseweb="tag"] {{
            background-color: #162032 !important;
            border: 1px solid #334155 !important;
            color: #E2E8F0 !important;
            border-radius: 5px !important;
        }}
        [data-baseweb="tag"] span {{
            color: #E2E8F0 !important;
            font-size: 12px !important;
        }}
        [data-baseweb="tag"] svg {{
            fill: #94A3B8 !important;
        }}

        /* Page header */
        .ng-header {{
            background: var(--ng-surface);
            border: 1px solid var(--ng-border);
            border-radius: 8px;
            padding: 16px 20px;
            margin-bottom: 18px;
            display: flex;
            justify-content: space-between;
            align-items: flex-end;
            gap: 16px;
            flex-wrap: wrap;
        }}
        .ng-eyebrow {{
            font-family: {MONO_FONT_STACK};
            font-size: 11px;
            font-weight: 600;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: var(--ng-accent);
            margin-bottom: 4px;
        }}
        .ng-title {{
            font-size: 21px;
            font-weight: 600;
            color: #F8FAFC;
            letter-spacing: -0.015em;
            line-height: 1.25;
        }}
        .ng-subtitle {{
            color: var(--ng-text-muted);
            font-size: 13px;
            margin-top: 3px;
            line-height: 1.4;
        }}
        .ng-status-meta {{
            display: flex;
            align-items: center;
            gap: 10px;
            font-family: {MONO_FONT_STACK};
            font-size: 11.5px;
            color: var(--ng-text-muted);
            white-space: nowrap;
        }}
        .ng-status-dot {{
            display: inline-block;
            width: 7px;
            height: 7px;
            border-radius: 50%;
            background-color: var(--ng-ok);
            margin-right: 5px;
        }}

        /* Headings */
        h2, h3, h4, .stSubheader {{
            letter-spacing: -0.01em;
            color: #F8FAFC;
        }}

        /* KPI metric cards — clean hairline border & tabular numbers */
        div[data-testid="metric-container"],
        div[data-testid="stMetric"] {{
            background-color: var(--ng-surface);
            border: 1px solid var(--ng-border);
            border-radius: 8px;
            padding: 14px 16px;
        }}
        [data-testid="stMetricLabel"] p {{
            font-size: 12px !important;
            font-weight: 500 !important;
            color: var(--ng-text-muted) !important;
            letter-spacing: 0.02em;
        }}
        [data-testid="stMetricValue"] {{
            font-variant-numeric: tabular-nums;
            font-weight: 700 !important;
            letter-spacing: -0.02em;
            color: #F8FAFC !important;
        }}
        [data-testid="stMetricDelta"] {{
            font-variant-numeric: tabular-nums;
            font-size: 12px !important;
            color: var(--ng-text-muted) !important;
        }}
        [data-testid="stMetricDelta"] svg {{
            display: none !important;
        }}
        [data-testid="stMetricDelta"] > div {{
            background-color: transparent !important;
            padding: 0 !important;
            color: var(--ng-text-muted) !important;
        }}

        /* Alert feed rows — crisp hairline framing without heavy left bars */
        .ng-alert-card {{
            background: var(--ng-surface);
            border: 1px solid var(--ng-border);
            border-radius: 8px;
            padding: 11px 14px;
            margin-bottom: 8px;
            font-size: 12.5px;
            transition: border-color 140ms ease, background-color 140ms ease;
        }}
        .ng-alert-card:hover {{
            border-color: var(--ng-border-strong);
            background: var(--ng-surface-2);
        }}
        .ng-sev-dot {{
            display: inline-block;
            width: 7px;
            height: 7px;
            border-radius: 50%;
            margin-right: 6px;
            vertical-align: middle;
        }}
        .ng-mono {{
            font-family: {MONO_FONT_STACK};
            font-variant-numeric: tabular-nums;
        }}

        /* Case Workspace Strip */
        .ng-workspace-bar {{
            background: var(--ng-surface);
            border: 1px solid var(--ng-border);
            border-radius: 8px;
            padding: 12px 16px;
            display: flex;
            flex-direction: column;
            gap: 2px;
        }}

        /* Buttons */
        .stButton > button, .stDownloadButton > button {{
            border-radius: 6px !important;
            font-weight: 500 !important;
            font-size: 13px !important;
            transition: all 140ms ease !important;
        }}
        .stButton > button[kind="secondary"],
        .stDownloadButton > button[kind="secondary"] {{
            background-color: var(--ng-surface) !important;
            border: 1px solid var(--ng-border-strong) !important;
            color: var(--ng-text) !important;
        }}
        .stButton > button[kind="secondary"]:hover,
        .stDownloadButton > button[kind="secondary"]:hover {{
            border-color: var(--ng-accent) !important;
            color: #F8FAFC !important;
        }}
        .stButton > button[kind="primary"],
        .stDownloadButton > button[kind="primary"] {{
            background-color: #0284C7 !important;
            border: 1px solid #0EA5E9 !important;
            color: #F8FAFC !important;
        }}
        .stButton > button[kind="primary"]:hover,
        .stDownloadButton > button[kind="primary"]:hover {{
            background-color: #0EA5E9 !important;
        }}

        /* Tabs */
        .stTabs [data-baseweb="tab-list"] {{
            gap: 6px;
            border-bottom: 1px solid var(--ng-border);
            padding-bottom: 0;
        }}
        .stTabs [data-baseweb="tab"] {{
            background: transparent !important;
            border-radius: 6px 6px 0 0;
            padding: 8px 14px;
            color: var(--ng-text-muted);
            font-size: 13px;
            font-weight: 500;
        }}
        .stTabs [aria-selected="true"] {{
            color: #F8FAFC !important;
            font-weight: 600 !important;
        }}

        /* Dataframes & Inputs */
        [data-testid="stDataFrame"] {{
            border: 1px solid var(--ng-border);
            border-radius: 8px;
            overflow: hidden;
            font-variant-numeric: tabular-nums;
        }}
        [data-testid="stExpander"] {{
            background-color: var(--ng-surface);
            border: 1px solid var(--ng-border) !important;
            border-radius: 8px !important;
        }}
        hr {{
            border-color: var(--ng-border) !important;
            margin: 1.25rem 0 !important;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(
    title: str = "NetraGraph",
    subtitle: str = "",
    eyebrow: str = "NETRAGRAPH WORKBENCH  ·  CASE FILE OP-NETRA-26",
) -> None:
    """Render a clean intelligence workstation page header."""
    inject_command_centre_css()
    safe_title = html.escape(title)
    safe_eyebrow = html.escape(eyebrow)
    sub_html = f'<div class="ng-subtitle">{html.escape(subtitle)}</div>' if subtitle else ""
    st.markdown(
        f"""
        <div class="ng-header">
            <div>
                <div class="ng-eyebrow">{safe_eyebrow}</div>
                <div class="ng-title">{safe_title}</div>
                {sub_html}
            </div>
            <div class="ng-status-meta">
                <span><span class="ng-status-dot"></span>Offline Local Engine</span>
                <span>·</span>
                <span>SQLite + Graph Fusion</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def style_plotly_fig(
    fig: go.Figure,
    title: Optional[str] = None,
    height: int = 340,
    show_legend: bool = True,
) -> go.Figure:
    """Apply consistent obsidian workstation styling to Plotly figures."""
    layout_kwargs: Dict[str, Any] = dict(
        paper_bgcolor="#111827",
        plot_bgcolor="#0F172A",
        font=dict(family=UI_FONT_STACK, color="#CBD5E1", size=12),
        height=height,
        margin=dict(l=18, r=18, t=46 if title else 24, b=24),
        showlegend=show_legend,
        hoverlabel=dict(
            bgcolor="#0B101B",
            bordercolor="#334155",
            font=dict(family=UI_FONT_STACK, color="#F8FAFC", size=12),
        ),
        xaxis=dict(
            gridcolor="rgba(148, 163, 184, 0.10)",
            zerolinecolor="rgba(148, 163, 184, 0.16)",
            tickfont=dict(color="#94A3B8", size=11),
            title_font=dict(color="#94A3B8", size=11),
        ),
        yaxis=dict(
            gridcolor="rgba(148, 163, 184, 0.10)",
            zerolinecolor="rgba(148, 163, 184, 0.16)",
            tickfont=dict(color="#94A3B8", size=11),
            title_font=dict(color="#94A3B8", size=11),
        ),
    )
    if title:
        layout_kwargs["title"] = dict(
            text=title,
            font=dict(size=14, color="#F1F5F9", family=UI_FONT_STACK),
            x=0.02,
            xanchor="left",
        )
    fig.update_layout(**layout_kwargs)
    return fig


@st.cache_resource(show_spinner="Building unified intelligence graph & running AI detectors...")
def get_cached_pipeline(
    cache_version: int = 0,
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
) -> Dict[str, Any]:
    """Cached pipeline returning datasets, graphs, and analytics in <2 seconds."""
    ensure_database_ready()
    datasets = load_all_datasets()
    try:
        ingested_df = load_table("ingested_entities")
    except Exception:
        ingested_df = pd.DataFrame()
    date_range = (date_start, date_end) if (date_start and date_end) else None
    G, person_graph = build_knowledge_graph(datasets, date_range=date_range, ingested_df=ingested_df)
    analytics = run_full_analytics(datasets, G, person_graph)
    return {
        "datasets": datasets,
        "G": G,
        "person_graph": person_graph,
        "analytics": analytics,
    }


def get_pipeline(date_start: Optional[str] = None, date_end: Optional[str] = None) -> Dict[str, Any]:
    """Convenience wrapper reading session cache_version."""
    ver = int(st.session_state.get("data_version", 0))
    return get_cached_pipeline(cache_version=ver, date_start=date_start, date_end=date_end)


def build_pyvis_html(
    subgraph: nx.MultiDiGraph,
    suspect_df: pd.DataFrame,
    color_by: str = "Node Type",
    highlight_nodes: Optional[Iterable[str]] = None,
    height: str = "640px",
) -> str:
    """Render a dark interactive PyVis network with PNG export button embedded."""
    highlight_set = set(highlight_nodes or [])
    risk_lookup = dict(zip(suspect_df["person_id"], suspect_df["risk_score"])) if not suspect_df.empty else {}
    kas_lookup = dict(zip(suspect_df["person_id"], suspect_df["key_actor_score"])) if not suspect_df.empty else {}
    comm_lookup = dict(zip(suspect_df["person_id"], suspect_df["community_id"])) if not suspect_df.empty else {}
    role_lookup = dict(zip(suspect_df["person_id"], suspect_df["predicted_role"])) if not suspect_df.empty else {}

    try:
        net = Network(
            height=height,
            width="100%",
            bgcolor="#0B101B",
            font_color="#E2E8F0",
            directed=True,
            notebook=False,
            cdn_resources="in_line",
        )
    except TypeError:
        net = Network(
            height=height,
            width="100%",
            bgcolor="#0B101B",
            font_color="#E2E8F0",
            directed=True,
            notebook=False,
        )
    net.barnes_hut(gravity=-6500, central_gravity=0.45, spring_length=120, spring_strength=0.05, damping=0.18)
    net.set_options(
        """
        var options = {
          "physics": {
            "enabled": true,
            "barnesHut": {
              "gravitationalConstant": -6500,
              "centralGravity": 0.45,
              "springLength": 120,
              "springConstant": 0.05,
              "damping": 0.18,
              "avoidOverlap": 0.25
            },
            "stabilization": {
              "enabled": true,
              "iterations": 150,
              "updateInterval": 25,
              "fit": true
            }
          },
          "interaction": {
            "hover": true,
            "tooltipDelay": 120
          }
        }
        """
    )

    for nid, data in subgraph.nodes(data=True):
        nid_str = str(nid)
        ntype = str(data.get("node_type", "Entity"))
        label = str(data.get("label", nid_str))
        risk = float(risk_lookup.get(nid_str, 0.0))
        kas = float(kas_lookup.get(nid_str, 0.0))
        comm = int(comm_lookup.get(nid_str, -1))
        role = str(role_lookup.get(nid_str, ntype))

        if color_by == "Community (Louvain)" and ntype == "Person" and comm >= 0:
            color = COMMUNITY_PALETTE[comm % len(COMMUNITY_PALETTE)]
        elif color_by == "Risk Priority" and ntype == "Person":
            color = "#EF4444" if risk >= 70 else ("#F59E0B" if risk >= 50 else ("#38BDF8" if risk >= 30 else "#475569"))
        else:
            color = NODE_COLORS.get(ntype, "#94A3B8")

        size = float(14 + (kas * 0.32)) if ntype == "Person" else 13.0
        border_w = 4 if nid_str in highlight_set else 1.5
        border_col = "#FACC15" if nid_str in highlight_set else "#E2E8F0"

        title = (
            f"{label} ({nid_str})\n"
            f"Type: {ntype} | Role: {role}\n"
            f"Risk Score: {risk:.1f}/100 | Key Actor: {kas:.1f}"
        )
        net.add_node(
            nid_str,
            label=label[:22],
            title=title,
            size=size,
            color={"background": color, "border": border_col, "highlight": {"background": "#FACC15", "border": "#FFFFFF"}},
            borderWidth=int(border_w),
            shape="dot" if ntype == "Person" else "diamond",
        )

    edge_colors = {
        "CALLED": "#38BDF8",
        "TRANSFERRED_TO": "#10B981",
        "MENTIONED_IN": "#F97316",
        "OWNS": "#64748B",
        "SEEN_AT": "#34D399",
        "ASSOCIATED_WITH": "#A78BFA",
        "CO_ACCUSED": "#EF4444",
    }

    for u, v, data in subgraph.edges(data=True):
        rel = str(data.get("rel_type", "LINKED"))
        w = float(data.get("weight", 1.0))
        cnt = int(data.get("count", 1))
        e_col = "#FACC15" if (str(u) in highlight_set and str(v) in highlight_set) else edge_colors.get(rel, "#64748B")
        net.add_edge(
            str(u),
            str(v),
            title=f"{rel} (count={cnt}, weight={w:.1f})",
            width=float(min(6.0, 1.0 + w * 0.35)),
            color=e_col,
            arrows="to",
        )

    raw_html = net.generate_html()
    raw_html = re.sub(r'<link[^>]+href=["\']https?://[^"\']+["\'][^>]*/?>', "", raw_html, flags=re.I)
    raw_html = re.sub(r'<script[^>]+src=["\']https?://[^"\']+["\'][^>]*>\s*</script>', "", raw_html, flags=re.I)
    export_bar = """
    <style>
      body, .card { background: #0B101B !important; border: none !important; margin: 0 !important; padding: 0 !important; }
      #mynetwork { border: 1px solid #1E293B !important; border-radius: 8px; }
    </style>
    <div style="position:fixed;top:12px;right:14px;z-index:9999;">
      <button onclick="downloadGraphPng()" style="background:#111827;color:#E2E8F0;border:1px solid #334155;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:500;font-size:12px;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;">
        Export PNG
      </button>
    </div>
    <script>
      (function () {
        function fitReady() {
          if (!window.network) return;
          window.network.stopSimulation();
          window.network.fit({ animation: false });
          window.network.redraw();
        }
        if (window.network) {
          window.network.once("stabilizationIterationsDone", function () {
            window.network.setOptions({ physics: false });
            window.network.fit({ animation: false });
          });
          setTimeout(fitReady, 1200);
        }
      })();
      function downloadGraphPng() {
        var canvas = document.querySelector('#mynetwork canvas');
        if (!canvas) return;
        var link = document.createElement('a');
        link.download = 'netragraph_network.png';
        link.href = canvas.toDataURL('image/png');
        link.click();
      }
    </script>
    """
    return raw_html.replace("</body>", export_bar + "\n</body>")
