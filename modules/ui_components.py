"""Shared Streamlit UI styling, caching pipeline, and PyVis interactive graph builder."""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, Optional, Tuple

import networkx as nx
import pandas as pd
import streamlit as st
from pyvis.network import Network

from modules.analytics import run_full_analytics
from modules.db import ensure_database_ready, load_all_datasets, load_table
from modules.graph_builder import NODE_COLORS, build_knowledge_graph


COMMUNITY_PALETTE = [
    "#00D4FF", "#F59E0B", "#EF4444", "#10B981", "#A855F7",
    "#EC4899", "#3B82F6", "#84CC16", "#F97316", "#14B8A6",
]


def inject_command_centre_css() -> None:
    """Apply dark tactical command-centre styling across all pages."""
    st.markdown(
        """
        <style>
        .stApp {
            background-color: #0A0E17;
            color: #E2E8F0;
        }
        [data-testid="stSidebar"] {
            background-color: #0F172A;
            border-right: 1px solid #1E293B;
        }
        .ng-header {
            background: linear-gradient(90deg, #0F172A 0%, #111827 65%, #0C2340 100%);
            border: 1px solid #1E293B;
            border-left: 4px solid #00D4FF;
            border-radius: 8px;
            padding: 12px 18px;
            margin-bottom: 16px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .ng-title {
            font-size: 20px;
            font-weight: 700;
            color: #F8FAFC;
            letter-spacing: 0.3px;
        }
        .ng-badge {
            background: #7F1D1D;
            color: #FECACA;
            border: 1px solid #EF4444;
            padding: 4px 10px;
            border-radius: 4px;
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.5px;
        }
        div[data-testid="metric-container"] {
            background-color: #111827;
            border: 1px solid #1E293B;
            border-radius: 8px;
            padding: 12px 16px;
        }
        .ng-alert-card {
            background: #111827;
            border: 1px solid #1E293B;
            border-left: 4px solid #EF4444;
            border-radius: 6px;
            padding: 10px 14px;
            margin-bottom: 8px;
            font-size: 13px;
        }
        .ng-alert-high {
            border-left-color: #F59E0B;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(subtitle: str = "") -> None:
    """Render the mandatory NetraGraph command-centre banner."""
    inject_command_centre_css()
    sub_html = f'<div style="color:#94A3B8;font-size:12px;margin-top:2px;">{subtitle}</div>' if subtitle else ""
    st.markdown(
        f"""
        <div class="ng-header">
            <div>
                <div class="ng-title">NetraGraph – MHA | SIH 2026 | PS 26189 | SYNTHETIC DATA</div>
                {sub_html}
            </div>
            <div class="ng-badge">DEMO • SYNTHETIC RECORDS ONLY</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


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
            bgcolor="#0A0E17",
            font_color="#E2E8F0",
            directed=True,
            notebook=False,
            cdn_resources="in_line",
        )
    except TypeError:
        net = Network(
            height=height,
            width="100%",
            bgcolor="#0A0E17",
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
            color = "#EF4444" if risk >= 70 else ("#F59E0B" if risk >= 50 else ("#00D4FF" if risk >= 30 else "#475569"))
        else:
            color = NODE_COLORS.get(ntype, "#94A3B8")

        size = float(14 + (kas * 0.32)) if ntype == "Person" else 13.0
        border_w = 4 if nid_str in highlight_set else 1.5
        border_col = "#FACC15" if nid_str in highlight_set else "#F8FAFC"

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
        "ASSOCIATED_WITH": "#A855F7",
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
    # Strip external CDN Bootstrap/script/link tags from PyVis template so 100% offline works cleanly
    raw_html = re.sub(r'<link[^>]+href=["\']https?://[^"\']+["\'][^>]*/?>', "", raw_html, flags=re.I)
    raw_html = re.sub(r'<script[^>]+src=["\']https?://[^"\']+["\'][^>]*>\s*</script>', "", raw_html, flags=re.I)
    # Inject dark container polish + PNG snapshot button + fast stabilization fit
    export_bar = """
    <style>
      body, .card { background: #0A0E17 !important; border: none !important; margin: 0 !important; padding: 0 !important; }
      #mynetwork { border: 1px solid #1E293B !important; border-radius: 8px; }
    </style>
    <div style="position:fixed;top:10px;right:14px;z-index:9999;">
      <button onclick="downloadGraphPng()" style="background:#0F172A;color:#00D4FF;border:1px solid #00D4FF;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:600;font-size:12px;">
        Export Canvas PNG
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
