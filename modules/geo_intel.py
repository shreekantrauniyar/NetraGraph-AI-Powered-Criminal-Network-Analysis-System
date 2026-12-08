"""Offline Geo-Intelligence aggregation for tower pings and FIR hotspots."""

from __future__ import annotations

from typing import Dict, Tuple

import pandas as pd
import plotly.graph_objects as go

from modules.ui_components import style_plotly_fig


CITY_COORDS: Dict[str, Tuple[float, float]] = {
    "Bengaluru": (12.9716, 77.5946),
    "Mangaluru": (12.9141, 74.8560),
    "Hubballi": (15.3647, 75.1240),
    "Mysuru": (12.2958, 76.6394),
    "Mumbai": (19.0760, 72.8777),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}


def build_geo_datasets(
    datasets: Dict[str, pd.DataFrame],
    suspect_df: pd.DataFrame,
) -> Dict[str, pd.DataFrame]:
    """Aggregate cell-tower pings, suspect risk overlay, and FIR hotspots."""
    cdr_df = datasets.get("cdr", pd.DataFrame())
    firs_df = datasets.get("fir_reports", pd.DataFrame())
    risk_map = dict(zip(suspect_df["person_id"], suspect_df["risk_score"])) if not suspect_df.empty else {}

    if cdr_df.empty:
        tower_df = pd.DataFrame(columns=["tower_location", "tower_city", "lat", "lon", "total_pings", "high_risk_pings", "late_night_pings", "avg_caller_risk"])
    else:
        df = cdr_df.copy()
        df["caller_risk"] = df["caller_id"].map(lambda x: float(risk_map.get(x, 0.0)))
        df["is_high_risk"] = df["caller_risk"] >= 45.0
        hour = pd.to_numeric(df["timestamp"].fillna("").astype(str).str.slice(11, 13), errors="coerce").fillna(12).astype(int)
        df["is_late"] = hour.isin([23, 0, 1, 2, 3, 4])
        tower_df = (
            df.groupby(["tower_location", "tower_city"])
            .agg(
                lat=("tower_lat", "mean"),
                lon=("tower_lon", "mean"),
                total_pings=("call_id", "count"),
                high_risk_pings=("is_high_risk", "sum"),
                late_night_pings=("is_late", "sum"),
                avg_caller_risk=("caller_risk", "mean"),
            )
            .reset_index()
        )
        tower_df["avg_caller_risk"] = tower_df["avg_caller_risk"].round(1)
        tower_df = tower_df.sort_values("high_risk_pings", ascending=False)

    if firs_df.empty:
        fir_geo = pd.DataFrame(columns=["city", "incidents", "lat", "lon", "event_types"])
    else:
        fg = (
            firs_df.groupby("city")
            .agg(
                incidents=("fir_id", "count"),
                event_types=("event_type", lambda s: ", ".join(sorted(set(str(x) for x in s if pd.notna(x))))),
            )
            .reset_index()
        )
        fg["lat"] = fg["city"].map(lambda c: CITY_COORDS.get(c, (12.9716, 77.5946))[0])
        fg["lon"] = fg["city"].map(lambda c: CITY_COORDS.get(c, (12.9716, 77.5946))[1])
        fir_geo = fg.sort_values("incidents", ascending=False)

    return {"towers": tower_df, "fir_hotspots": fir_geo}


def create_india_corridor_map(tower_df: pd.DataFrame, fir_geo: pd.DataFrame) -> go.Figure:
    """Create an offline dark-mode Plotly Scattergeo map across Indian corridors."""
    fig = go.Figure()

    if not tower_df.empty:
        city_agg = (
            tower_df.groupby("tower_city")
            .agg(
                lat=("lat", "mean"),
                lon=("lon", "mean"),
                high_risk_pings=("high_risk_pings", "sum"),
                total_pings=("total_pings", "sum"),
                late_night_pings=("late_night_pings", "sum"),
            )
            .reset_index()
        )
        fig.add_trace(
            go.Scattergeo(
                lat=city_agg["lat"],
                lon=city_agg["lon"],
                text=city_agg.apply(
                    lambda r: (
                        f"<b>{r['tower_city']}</b><br>"
                        f"Total CDR Pings: {r['total_pings']}<br>"
                        f"High-Risk Pings: {r['high_risk_pings']}<br>"
                        f"Late-Night Pings: {r['late_night_pings']}"
                    ),
                    axis=1,
                ),
                hoverinfo="text",
                marker=dict(
                    size=city_agg["high_risk_pings"].clip(lower=10, upper=45) * 0.8 + 10,
                    color=city_agg["high_risk_pings"],
                    colorscale=[
                        [0.0, "#0284C7"],
                        [0.5, "#F59E0B"],
                        [1.0, "#EF4444"],
                    ],
                    showscale=True,
                    colorbar=dict(title="High-Risk<br>Pings", thickness=10, len=0.75, tickfont=dict(size=10, color="#94A3B8")),
                    line=dict(width=1.5, color="#E2E8F0"),
                    opacity=0.90,
                ),
                name="CDR Tower Clusters",
            )
        )

    if not fir_geo.empty:
        fig.add_trace(
            go.Scattergeo(
                lat=fir_geo["lat"],
                lon=fir_geo["lon"],
                text=fir_geo.apply(
                    lambda r: f"<b>{r['city']} FIRs: {r['incidents']}</b><br>Events: {r['event_types']}",
                    axis=1,
                ),
                hoverinfo="text",
                marker=dict(
                    size=9,
                    symbol="diamond",
                    color="#38BDF8",
                    line=dict(width=1, color="#F8FAFC"),
                ),
                name="FIR Incident Cities",
            )
        )

    fig.update_geos(
        scope="asia",
        center=dict(lat=16.5, lon=77.5),
        projection_scale=4.2,
        showland=True,
        landcolor="#162032",
        showocean=True,
        oceancolor="#0B101B",
        showcountries=True,
        countrycolor="#334155",
        showsubunits=True,
        subunitcolor="#1E293B",
        bgcolor="#0B101B",
    )
    style_plotly_fig(fig, title="Syndicate Corridor & CDR Hotspot Vector Map", height=470, show_legend=True)
    fig.update_layout(
        margin=dict(l=10, r=10, t=46, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=0.02, x=0.02, bgcolor="rgba(17,24,39,0.78)"),
    )
    return fig


def create_bengaluru_tower_scatter(tower_df: pd.DataFrame) -> go.Figure:
    """Create a zoomed Bengaluru metro tower-ping tactical scatter plot."""
    blr = tower_df[tower_df["tower_city"] == "Bengaluru"].copy() if not tower_df.empty else pd.DataFrame()
    fig = go.Figure()
    if not blr.empty:
        fig.add_trace(
            go.Scatter(
                x=blr["lon"],
                y=blr["lat"],
                mode="markers+text",
                text=blr["tower_location"],
                textposition="top center",
                textfont=dict(size=10, color="#CBD5E1"),
                hovertext=blr.apply(
                    lambda r: (
                        f"<b>{r['tower_location']}</b><br>"
                        f"High-Risk Pings: {r['high_risk_pings']} / {r['total_pings']}<br>"
                        f"Late-Night Pings: {r['late_night_pings']}<br>"
                        f"Avg Caller Risk: {r['avg_caller_risk']}"
                    ),
                    axis=1,
                ),
                hoverinfo="text",
                marker=dict(
                    size=blr["high_risk_pings"].clip(lower=10) * 0.45 + 12,
                    color=blr["late_night_pings"],
                    colorscale=[
                        [0.0, "#1E3A5F"],
                        [0.45, "#0284C7"],
                        [0.75, "#F59E0B"],
                        [1.0, "#EF4444"],
                    ],
                    showscale=True,
                    colorbar=dict(title="Late-Night<br>Pings", thickness=10, len=0.75, tickfont=dict(size=10, color="#94A3B8")),
                    line=dict(width=1.2, color="#E2E8F0"),
                ),
            )
        )
    style_plotly_fig(fig, title="Bengaluru Metro Cell-Tower Ping Density", height=470, show_legend=False)
    fig.update_layout(
        xaxis_title="Longitude (°E)",
        yaxis_title="Latitude (°N)",
        margin=dict(l=20, r=20, t=46, b=32),
    )
    return fig
