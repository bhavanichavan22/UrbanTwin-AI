"""
UrbanTwin AI – Module 4: Waste Management
Monitors daily waste generation, collection efficiency, recycling diversion,
smart-bin capacity utilization, and landfill overflow risk.
"""

import pandas as pd
import plotly.express as px
import streamlit as st

from modules.recommendations import generate_ai_recommendations, render_recommendation_cards
from utils.calculations import get_default_params, simulate_waste
from utils.charts import donut_chart, gauge_chart, line_series_chart
from utils.helpers import render_disclaimer, render_hero, render_kpi_card, render_sector_inputs


def render_waste_module() -> None:
    render_hero(
        "♻️ Waste Management Simulation",
        "Simulate daily solid waste generation, collection efficiency, smart-bin capacity, recycling, and landfill lifespan.",
        "Conceptual Solid Waste & Landfill Dynamics Model",
    )
    render_disclaimer()

    col_in, col_out = st.columns([1.05, 1.45])
    with col_in:
        st.subheader("Waste Operations Parameters")
        preset = st.radio(
            "Waste Scenario Preset",
            ["Standard Operations", "Festival Surge (+25% Waste)", "Circular Economy (45% Recycling, 7x Pickup)"],
            horizontal=True,
        )
        overrides = get_default_params("waste")
        if preset == "Festival Surge (+25% Waste)":
            overrides["waste_generation_rate"] = round(overrides["waste_generation_rate"] * 1.25, 2)
            overrides["bin_capacity_utilization_pct"] = 84.0
        elif preset == "Circular Economy (45% Recycling, 7x Pickup)":
            overrides["recycling_rate_pct"] = 45.0
            overrides["collection_frequency"] = 7
            overrides["collection_efficiency_pct"] = 95.0

        params = render_sector_inputs("waste", prefix="mod_waste", overrides=overrides)
        base_params = get_default_params("waste")
        base_res = simulate_waste(base_params)
        sim_res = simulate_waste(params)

    with col_out:
        st.subheader("Waste Collection & Landfill KPIs")
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            render_kpi_card("Daily Generation", f"{sim_res['daily_generation_tonnes']:.1f} T", f"Uncollected: {sim_res['daily_uncollected_tonnes']:.1f} T/d", sim_res["severity"])
        with k2:
            render_kpi_card("Collection Eff.", f"{sim_res['collection_efficiency_score']:.1f}%", f"Collected: {sim_res['daily_collected_tonnes']:.1f} T/d")
        with k3:
            render_kpi_card("Recycling Share", f"{sim_res['recycling_rate_pct']:.0f}%", f"Diverted: {sim_res['daily_recycled_tonnes']:.1f} T/d")
        with k4:
            render_kpi_card("Landfill Remaining", f"{sim_res['landfill_days_remaining']:.0f} days", f"Overflow Risk: {sim_res['overflow_risk_index']:.2f}")

        g1, g2 = st.columns([1, 1.35])
        with g1:
            st.plotly_chart(
                gauge_chart(sim_res["collection_efficiency_score"], "Collection Efficiency (%)", max_val=100.0),
                use_container_width=True,
            )
        with g2:
            st.plotly_chart(
                donut_chart(
                    ["Recycled / Diverted (T/d)", "Sent to Landfill (T/d)", "Uncollected Backlog (T/d)"],
                    [
                        sim_res["daily_recycled_tonnes"],
                        sim_res["daily_to_landfill_tonnes"],
                        sim_res["daily_uncollected_tonnes"],
                    ],
                    "Daily Waste Stream Disposition",
                ),
                use_container_width=True,
            )

    days = list(range(1, len(sim_res["landfill_fill_series"]) + 1))
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(
            line_series_chart(
                days,
                {"Landfill Fill (%)": sim_res["landfill_fill_series"]},
                "Projected Landfill Capacity Utilization",
                x_title="Simulation Day",
                y_title="Fill Level (%)",
                threshold_line=90.0,
                threshold_label="Near Full (90%)",
            ),
            use_container_width=True,
        )
    with c2:
        # Zone smart-bin capacity monitor (derived from projected bin utilization)
        proj = sim_res["projected_bin_utilization_pct"]
        zones_df = pd.DataFrame({
            "City Zone": ["Central Business", "Market District", "North Residential", "Industrial Park", "Transit Hub"],
            "Bin Fill (%)": [
                min(100.0, round(proj * 1.15, 1)),
                min(100.0, round(proj * 1.22, 1)),
                round(proj * 0.85, 1),
                round(proj * 0.92, 1),
                min(100.0, round(proj * 1.10, 1)),
            ],
        })
        fig_bins = px.bar(
            zones_df,
            x="City Zone",
            y="Bin Fill (%)",
            color="Bin Fill (%)",
            color_continuous_scale=["#10B981", "#F59E0B", "#EF4444"],
            range_color=[30, 100],
            title="Smart-Bin Capacity Monitor by Urban Zone (Simulated)",
        )
        fig_bins.update_layout(height=360, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FFFFFF")
        st.plotly_chart(fig_bins, use_container_width=True)

    st.subheader("🎯 Waste Optimization Recommendations")
    rec_out = generate_ai_recommendations("waste", base_params, params, base_res, sim_res, {})
    render_recommendation_cards(rec_out["recommendations"])
