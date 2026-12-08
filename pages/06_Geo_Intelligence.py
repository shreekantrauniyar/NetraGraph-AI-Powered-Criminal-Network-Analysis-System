"""Offline Geo-Intelligence Page (Tower Pings & FIR Hotspots)."""

from __future__ import annotations

import streamlit as st

from modules.geo_intel import (
    build_geo_datasets,
    create_bengaluru_tower_scatter,
    create_india_corridor_map,
)
from modules.ui_components import get_pipeline, render_page_header

st.set_page_config(page_title="Geo-Intelligence | NetraGraph", page_icon="◆", layout="wide")
render_page_header(
    "Geospatial Corridor Intelligence",
    "Offline cell-tower ping telemetry, nocturnal dispatch density, and city-level FIR incident hotspots",
)

pipeline = get_pipeline()
datasets = pipeline["datasets"]
suspect_df = pipeline["analytics"]["suspect_table"]

geo = build_geo_datasets(datasets, suspect_df)
tower_df = geo["towers"]
fir_geo = geo["fir_hotspots"]

g1, g2, g3, g4 = st.columns(4)
g1.metric("Monitored Cell Towers", f"{len(tower_df):,}")
g2.metric("High-Risk Pings", f"{int(tower_df['high_risk_pings'].sum()) if not tower_df.empty else 0:,}")
g3.metric("Late-Night Pings", f"{int(tower_df['late_night_pings'].sum()) if not tower_df.empty else 0:,}")
g4.metric("FIR Hotspot Cities", f"{len(fir_geo):,}")

st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

cities = ["All Cities"] + sorted(tower_df["tower_city"].dropna().unique().tolist()) if not tower_df.empty else ["All Cities"]
sel_city = st.selectbox("Filter Tower Table by City", cities)

m1, m2 = st.columns(2)
with m1:
    st.plotly_chart(create_india_corridor_map(tower_df, fir_geo), width="stretch")
with m2:
    st.plotly_chart(create_bengaluru_tower_scatter(tower_df), width="stretch")

st.divider()
t1, t2 = st.columns([1.4, 1.0])
with t1:
    st.subheader("Cell-Tower Ping Telemetry")
    show_towers = tower_df if sel_city == "All Cities" else tower_df[tower_df["tower_city"] == sel_city]
    st.dataframe(show_towers, width="stretch", hide_index=True)
with t2:
    st.subheader("City-Level FIR Incident Hotspots")
    st.dataframe(fir_geo, width="stretch", hide_index=True)
