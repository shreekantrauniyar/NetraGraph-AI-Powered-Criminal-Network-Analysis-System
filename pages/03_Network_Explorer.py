"""Interactive Knowledge Graph Explorer (PyVis + Path Finder + Community Filter)."""

from __future__ import annotations

import datetime
import html
import networkx as nx
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from modules.graph_builder import (
    find_common_contacts,
    find_shortest_path,
    get_k_hop_neighborhood,
    resolve_node_query,
)
from modules.ui_components import build_pyvis_html, get_pipeline, render_page_header

st.set_page_config(page_title="Network Explorer | NetraGraph", page_icon="◆", layout="wide")
render_page_header(
    "Knowledge Graph Explorer",
    "Interactive link analysis, shortest-path tracing, Louvain community isolation, and entity neighborhood inspection",
)

with st.sidebar:
    st.markdown("### Temporal Window")
    use_time_filter = st.checkbox("Filter Graph by Date Window", value=False)
    date_end = st.date_input(
        "Show activity up to date",
        value=datetime.date(2026, 10, 30),
        min_value=datetime.date(2026, 8, 1),
        max_value=datetime.date(2026, 10, 31),
        disabled=not use_time_filter,
    )

pipeline = get_pipeline(
    date_start="2026-08-01" if use_time_filter else None,
    date_end=date_end.strftime("%Y-%m-%d") if use_time_filter else None,
)
G = pipeline["G"]
analytics = pipeline["analytics"]
suspect_df: pd.DataFrame = analytics["suspect_table"]
risk_lookup = dict(zip(suspect_df["person_id"], suspect_df["risk_score"]))

# Filter Controls
f1, f2, f3, f4 = st.columns([1.25, 1.15, 1.0, 1.0])
with f1:
    view_preset = st.selectbox(
        "Graph Focus Mode",
        [
            "High-Risk Syndicate Subgraph (Risk >= 30)",
            "Focus on Search / Center Entity (k-hop)",
            "Filter by Louvain Community",
            "Shortest Path Highlight (A ↔ B)",
        ],
    )
with f2:
    color_mode = st.selectbox("Node Color Scheme", ["Node Type", "Community (Louvain)", "Risk Priority"])
with f3:
    min_risk = st.slider("Min Person Risk Score", 0, 90, 25, step=5)
with f4:
    hop_k = st.slider("Expand Neighbours (k-hop)", 1, 3, 2)

fc1, fc2, fc3 = st.columns([1.4, 1.4, 1.2])
all_node_types = ["Person", "Phone", "Account", "Vehicle", "Location", "Organization", "Event", "Case"]
all_edge_types = ["CALLED", "TRANSFERRED_TO", "MENTIONED_IN", "OWNS", "SEEN_AT", "ASSOCIATED_WITH", "CO_ACCUSED"]
with fc1:
    sel_node_types = st.multiselect("Entity Types", all_node_types, default=["Person", "Phone", "Account", "Case", "Organization"])
with fc2:
    sel_edge_types = st.multiselect("Relationship Types", all_edge_types, default=all_edge_types)
with fc3:
    search_q = st.text_input("Center / Search Entity", value="Vikramjit Singh Gill")

# Shortest Path & Common Contacts Panel
with st.expander("Path Finder & Shared Contacts", expanded=(view_preset == "Shortest Path Highlight (A ↔ B)")):
    p_names = suspect_df["name"].tolist() if not suspect_df.empty else []
    if len(p_names) >= 2:
        pc1, pc2, pc3 = st.columns([1.3, 1.3, 1.0])
        with pc1:
            entity_a = st.selectbox("Entity A", p_names, index=0)
        with pc2:
            default_b = min(10, len(p_names) - 1)
            entity_b = st.selectbox("Entity B", p_names, index=default_b)
        with pc3:
            st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
            st.button("Trace Shortest Path", width="stretch")

        path_res = find_shortest_path(G, entity_a, entity_b)
        common_res = find_common_contacts(G, entity_a, entity_b)
        if path_res["found"]:
            st.success(f"Shortest path between **{entity_a}** and **{entity_b}**: **{path_res['hops']} hop(s)**")
            st.dataframe(pd.DataFrame(path_res["steps"]), width="stretch", hide_index=True)
        else:
            st.warning(path_res["error"])

        if common_res:
            st.markdown(f"**Shared Contacts & Intermediaries ({len(common_res)}):**")
            st.dataframe(pd.DataFrame(common_res), width="stretch", hide_index=True)
    else:
        path_res = {"found": False, "path": [], "steps": [], "error": "Insufficient persons loaded."}
        st.info("Load at least two persons to trace shortest paths.")

# Construct Subgraph
highlight_nodes: set[str] = set()
if view_preset == "Shortest Path Highlight (A ↔ B)" and path_res["found"]:
    path_nodes = set(path_res["path"])
    highlight_nodes = path_nodes
    expanded = set(path_nodes)
    ug = nx.Graph(G)
    for pn in path_nodes:
        expanded.update(list(ug.neighbors(pn))[:6])
    sub_raw = G.subgraph(expanded).copy()
elif view_preset == "Focus on Search / Center Entity (k-hop)":
    center_id = resolve_node_query(G, search_q) or "P001"
    highlight_nodes.add(center_id)
    sub_raw = get_k_hop_neighborhood(G, center_id, k=hop_k, max_nodes=110)
elif view_preset == "Filter by Louvain Community":
    top_comm = int(suspect_df.iloc[0]["community_id"]) if not suspect_df.empty else 0
    comm_ids = sorted(suspect_df["community_id"].unique().tolist())
    chosen_comm = st.selectbox("Select Louvain Community ID", comm_ids, index=comm_ids.index(top_comm) if top_comm in comm_ids else 0)
    comm_persons = set(suspect_df[suspect_df["community_id"] == chosen_comm]["person_id"])
    expanded = set(comm_persons)
    ug = nx.Graph(G)
    for cp in list(comm_persons)[:25]:
        for nb in list(ug.neighbors(cp))[:4]:
            if G.nodes[nb].get("node_type") in sel_node_types:
                expanded.add(nb)
    sub_raw = G.subgraph(list(expanded)[:120]).copy()
else:
    high_persons = set(suspect_df[suspect_df["risk_score"] >= max(min_risk, 1)]["person_id"].head(30))
    if not high_persons:
        high_persons = set(suspect_df["person_id"].head(15))
    expanded = set(high_persons)
    ug = nx.Graph(G)
    for hp in high_persons:
        for nb in sorted(ug.neighbors(hp), key=lambda x: ug[hp][x].get("weight", 1.0), reverse=True)[:5]:
            expanded.add(nb)
    sub_raw = G.subgraph(list(expanded)[:130]).copy()

keep_nodes = [
    n for n, d in sub_raw.nodes(data=True)
    if d.get("node_type") in sel_node_types
    and (d.get("node_type") != "Person" or risk_lookup.get(n, 0.0) >= min_risk or n in highlight_nodes)
]
filtered_G = nx.MultiDiGraph()
for n in keep_nodes:
    filtered_G.add_node(n, **sub_raw.nodes[n])
for u, v, d in sub_raw.edges(data=True):
    if u in filtered_G and v in filtered_G and d.get("rel_type") in sel_edge_types:
        filtered_G.add_edge(u, v, **d)

g_col, insp_col = st.columns([2.2, 1.0])

with g_col:
    if filtered_G.number_of_nodes() == 0:
        st.warning("No nodes match the current filters. Lower Min Person Risk Score or enable more Entity Types.")
    else:
        pyvis_html = build_pyvis_html(
            filtered_G,
            suspect_df=suspect_df,
            color_by=color_mode,
            highlight_nodes=highlight_nodes,
            height="620px",
        )
        components.html(pyvis_html, height=640, scrolling=False)
        dl_col1, dl_col2 = st.columns([1.2, 2.0])
        with dl_col1:
            st.download_button(
                "Download Interactive Graph (HTML)",
                data=lambda _html=pyvis_html: _html.encode("utf-8"),
                file_name="netragraph_network.html",
                mime="text/html",
                key="download_pyvis_html",
                on_click="ignore",
            )
        with dl_col2:
            st.caption(
                f"Subgraph: {filtered_G.number_of_nodes()} nodes · {filtered_G.number_of_edges()} edges"
            )

with insp_col:
    st.subheader("Entity Inspector")
    node_options = [f"{filtered_G.nodes[n].get('label', n)} ({n})" for n in filtered_G.nodes()]
    if node_options:
        resolved_search = resolve_node_query(filtered_G, search_q)
        def_idx = 0
        if resolved_search:
            for i, opt in enumerate(node_options):
                if f"({resolved_search})" in opt:
                    def_idx = i
                    break
        picked = st.selectbox("Inspect Node", node_options, index=def_idx)
        sel_nid = picked.rsplit("(", 1)[-1].rstrip(")")
        ndata = filtered_G.nodes[sel_nid]
        ntype = str(ndata.get("node_type", ""))
        nlabel = str(ndata.get("label", sel_nid))
        st.markdown(
            f"""
            <div class="ng-workspace-bar" style="margin-bottom:10px;">
                <div style="font-size:15px;font-weight:600;color:#F8FAFC;">{html.escape(nlabel)}</div>
                <div class="ng-mono" style="font-size:11.5px;color:#94A3B8;">{html.escape(sel_nid)} · {html.escape(ntype)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if ntype == "Person":
            prow = suspect_df[suspect_df["person_id"] == sel_nid]
            if not prow.empty:
                r = prow.iloc[0]
                st.metric("Composite Risk Score", f"{r['risk_score']:.1f}/100", r["priority"])
                st.markdown(
                    f"**Assessed Role:** {r['predicted_role']}  \n"
                    f"**Cluster:** #{int(r['community_id'])} · **City:** {r['city']}"
                )
                st.info(r["investigation_lead"])
        else:
            prop_rows = [
                {"attribute": str(k), "value": str(v)}
                for k, v in ndata.items()
                if k not in ("label", "node_type") and v not in (None, "")
            ]
            if prop_rows:
                st.dataframe(pd.DataFrame(prop_rows), width="stretch", hide_index=True)

        ug_f = nx.Graph(filtered_G)
        nb_rows = [
            {
                "neighbor_id": nb,
                "label": str(filtered_G.nodes[nb].get("label", nb)),
                "type": str(filtered_G.nodes[nb].get("node_type", "")),
            }
            for nb in list(ug_f.neighbors(sel_nid))[:15]
        ]
        st.caption(f"Direct Connections ({len(nb_rows)} shown)")
        if nb_rows:
            st.dataframe(pd.DataFrame(nb_rows), width="stretch", hide_index=True)
    else:
        st.info("No nodes in current view to inspect.")
