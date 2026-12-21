"""
UrbanTwin AI – Interactive Plotly Visualization Library
Consistent light-theme charts in blue, teal, and emerald palettes.
"""

from typing import Dict, List, Optional
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

PALETTE = {
    "navy": "#0F4C81",
    "blue": "#1E88E5",
    "teal": "#0D9488",
    "green": "#10B981",
    "amber": "#F59E0B",
    "red": "#EF4444",
    "slate": "#64748B",
    "bg": "#FFFFFF",
    "grid": "#E6EFF6",
}


def _apply_layout(fig: go.Figure, title: str, height: int = 360) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color="#0F2942", family="Inter, sans-serif")),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#FFFFFF",
        height=height,
        margin=dict(l=36, r=24, t=48, b=36),
        font=dict(family="Inter, sans-serif", color="#1E3A5F", size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        xaxis=dict(gridcolor=PALETTE["grid"], showline=True, linecolor="#CBD5E1"),
        yaxis=dict(gridcolor=PALETTE["grid"], showline=True, linecolor="#CBD5E1"),
    )
    return fig


def gauge_chart(value: float, title: str, max_val: float = 100.0, invert_colors: bool = False) -> go.Figure:
    """Render a clean KPI gauge chart."""
    if not invert_colors:
        steps = [
            {"range": [0, max_val * 0.45], "color": "#FEE2E2"},
            {"range": [max_val * 0.45, max_val * 0.72], "color": "#FEF3C7"},
            {"range": [max_val * 0.72, max_val], "color": "#DCFCE7"},
        ]
        bar_color = PALETTE["teal"]
    else:
        steps = [
            {"range": [0, max_val * 0.50], "color": "#DCFCE7"},
            {"range": [max_val * 0.50, max_val * 0.78], "color": "#FEF3C7"},
            {"range": [max_val * 0.78, max_val], "color": "#FEE2E2"},
        ]
        bar_color = PALETTE["blue"]

    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=value,
            number={"font": {"size": 30, "color": "#0F2942"}},
            title={"text": title, "font": {"size": 14, "color": "#0F4C81"}},
            gauge={
                "axis": {"range": [0, max_val], "tickcolor": "#64748B"},
                "bar": {"color": bar_color},
                "bgcolor": "#F8FAFC",
                "borderwidth": 1,
                "bordercolor": "#E2EDF5",
                "steps": steps,
            },
        )
    )
    fig.update_layout(height=250, margin=dict(l=20, r=20, t=42, b=16), paper_bgcolor="rgba(0,0,0,0)")
    return fig


def sector_radar_chart(sector_scores: Dict[str, float], title: str = "5-Sector City Health Radar") -> go.Figure:
    categories = list(sector_scores.keys())
    values = list(sector_scores.values())
    categories_closed = categories + [categories[0]]
    values_closed = values + [values[0]]

    fig = go.Figure()
    fig.add_trace(
        go.Scatterpolar(
            r=values_closed,
            theta=categories_closed,
            fill="toself",
            fillcolor="rgba(13, 148, 136, 0.22)",
            line=dict(color=PALETTE["teal"], width=2.5),
            name="Sector Health (0–100)",
        )
    )
    fig.update_layout(
        polar=dict(
            radialaxis=dict(visible=True, range=[0, 100], gridcolor="#DCEAF4"),
            angularaxis=dict(gridcolor="#DCEAF4"),
            bgcolor="#FFFFFF",
        ),
        title=dict(text=title, font=dict(size=15, color="#0F2942")),
        showlegend=False,
        height=350,
        margin=dict(l=40, r=40, t=48, b=30),
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def grouped_comparison_chart(
    labels: List[str],
    baseline_vals: List[float],
    simulated_vals: List[float],
    title: str = "Baseline vs Simulated Comparison",
    yaxis_title: str = "Value",
) -> go.Figure:
    fig = go.Figure(
        data=[
            go.Bar(name="Baseline", x=labels, y=baseline_vals, marker_color=PALETTE["blue"]),
            go.Bar(name="Simulated Scenario", x=labels, y=simulated_vals, marker_color=PALETTE["teal"]),
        ]
    )
    fig.update_layout(barmode="group")
    fig.update_yaxes(title_text=yaxis_title)
    return _apply_layout(fig, title)


def line_series_chart(
    x_vals: List,
    series_dict: Dict[str, List[float]],
    title: str,
    x_title: str = "Time",
    y_title: str = "Value",
    threshold_line: Optional[float] = None,
    threshold_label: str = "Critical Threshold",
) -> go.Figure:
    colors = [PALETTE["navy"], PALETTE["teal"], PALETTE["green"], PALETTE["amber"]]
    fig = go.Figure()
    for idx, (name, y_vals) in enumerate(series_dict.items()):
        fig.add_trace(
            go.Scatter(
                x=x_vals,
                y=y_vals,
                mode="lines+markers",
                name=name,
                line=dict(color=colors[idx % len(colors)], width=2.5),
                marker=dict(size=5),
            )
        )
    if threshold_line is not None:
        fig.add_hline(
            y=threshold_line,
            line_dash="dash",
            line_color=PALETTE["red"],
            annotation_text=threshold_label,
            annotation_position="top left",
        )
    fig.update_xaxes(title_text=x_title)
    fig.update_yaxes(title_text=y_title)
    return _apply_layout(fig, title)


def forecast_chart(history_df: pd.DataFrame, forecast_df: pd.DataFrame, title: str, y_title: str) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=history_df["date"],
            y=history_df["actual"],
            mode="lines",
            name="Synthetic Telemetry History",
            line=dict(color=PALETTE["blue"], width=2.2),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=forecast_df["date"],
            y=forecast_df["forecast"],
            mode="lines+markers",
            name="ML Forecast (RandomForest)",
            line=dict(color=PALETTE["teal"], width=2.5, dash="dot"),
            marker=dict(size=6),
        )
    )
    fig.update_yaxes(title_text=y_title)
    return _apply_layout(fig, title, height=340)


def donut_chart(labels: List[str], values: List[float], title: str) -> go.Figure:
    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=values,
                hole=0.52,
                marker=dict(colors=[PALETTE["green"], PALETTE["blue"], PALETTE["teal"], PALETTE["amber"], PALETTE["red"]]),
            )
        ]
    )
    return _apply_layout(fig, title, height=330)
