"""Offline Geo-Intelligence Page (Tower Pings & FIR Hotspots)."""

from __future__ import annotations

import streamlit as st

from modules.geo_intel import (
    build_geo_datasets,
    create_bengaluru_tower_scatter,
    create_india_corridor_map,
)
from modules.ui_components import get_pipeline, render_page_header

st.set_page_config(page_title="Geo-Intelligence | NetraGraph", page_icon="🗺️", layout="wide")
render_page_header("Offline Geospatial Intelligence: Cell-Tower Pings & Incident Hotspots")

pipeline = get_pipeline()
datasets = pipeline["datasets"]
suspect_df = pipeline["analytics"]["suspect_table"]

geo = build_geo_datasets(datasets, suspect_df)
tower_df = geo["towers"]
fir_geo = geo["fir_hotspots"]

cities = ["All Cities"] + sorted(tower_df["tower_city"].dropna().unique().tolist()) if not tower_df.empty else ["All Cities"]
sel_city = st.selectbox("Filter Tower Table by City", cities)

m1, m2 = st.columns(2)
with m1:
    st.plotly_chart(create_india_corridor_map(tower_df, fir_geo), use_container_width=True)
with m2:
    st.plotly_chart(create_bengaluru_tower_scatter(tower_df), use_container_width=True)

st.divider()
t1, t2 = st.columns([1.4, 1.0])
with t1:
    st.subheader("Cell-Tower Ping Intelligence")
    show_towers = tower_df if sel_city == "All Cities" else tower_df[tower_df["tower_city"] == sel_city]
    st.dataframe(show_towers, use_container_width=True, hide_index=True)
with t2:
    st.subheader("City-Level FIR Incident Hotspots")
    st.dataframe(fir_geo, use_container_width=True, hide_index=True)
