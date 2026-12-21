"""
UrbanTwin AI – Module 3: Water Resource Management
Monitors consumption, supply-demand gap, rainfall replenishment,
reservoir drawdown trajectory, and conservation recommendations.
"""

import streamlit as st

from modules.recommendations import generate_ai_recommendations, render_recommendation_cards
from utils.calculations import get_default_params, simulate_water
from utils.charts import gauge_chart, grouped_comparison_chart, line_series_chart
from utils.helpers import render_disclaimer, render_hero, render_kpi_card, render_sector_inputs


def render_water_module() -> None:
    render_hero(
        "💧 Water Resource Management",
        "Analyze municipal water supply vs demand, non-revenue water leakage, rainfall scenarios, and reservoir depletion.",
        "Conceptual Hydrological Water Stress Model",
    )
    render_disclaimer()

    col_in, col_out = st.columns([1.05, 1.45])
    with col_in:
        st.subheader("Hydrological & Supply Parameters")
        scenario = st.radio(
            "Rainfall / Stress Preset",
            ["Baseline Climate", "Drought (-40% Rainfall)", "Monsoon Surplus (+35% Rainfall)"],
            horizontal=True,
        )
        overrides = get_default_params("water")
        if scenario == "Drought (-40% Rainfall)":
            overrides["annual_rainfall_mm"] = round(overrides["annual_rainfall_mm"] * 0.6, 0)
            overrides["reservoir_level_pct"] = 40.0
        elif scenario == "Monsoon Surplus (+35% Rainfall)":
            overrides["annual_rainfall_mm"] = round(overrides["annual_rainfall_mm"] * 1.35, 0)
            overrides["reservoir_level_pct"] = 72.0

        params = render_sector_inputs("water", prefix="mod_water", overrides=overrides)
        base_params = get_default_params("water")
        base_res = simulate_water(base_params)
        sim_res = simulate_water(params)

    with col_out:
        st.subheader("Water Balance & Stress Indicators")
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            render_kpi_card("Water Stress Index", f"{sim_res['water_stress_index']:.2f}", "Critical >= 0.75", sim_res["severity"])
        with k2:
            render_kpi_card("Daily Demand", f"{sim_res['daily_demand_ml']:.1f} ML", f"Leakage: {sim_res['leakage_loss_ml']:.1f} ML/d")
        with k3:
            render_kpi_card("Available Supply", f"{sim_res['daily_supply_ml']:.1f} ML", f"Rain inflow: {sim_res['daily_rainfall_inflow_ml']:.1f} ML/d")
        with k4:
            render_kpi_card("Rationing Horizon", f"{sim_res['rationing_days']:.0f} days", f"Shortage: {sim_res['shortage_severity_pct']:.1f}%")

        g1, g2 = st.columns([1, 1.5])
        with g1:
            st.plotly_chart(
                gauge_chart(sim_res["end_reservoir_level_pct"], "Projected End Reservoir Fill (%)", max_val=100.0),
                use_container_width=True,
            )
        with g2:
            st.plotly_chart(
                grouped_comparison_chart(
                    ["Demand (ML/d)", "Supply (ML/d)", "Leakage (ML/d)", "Shortage (%)"],
                    [
                        base_res["daily_demand_ml"],
                        base_res["daily_supply_ml"],
                        base_res["leakage_loss_ml"],
                        base_res["shortage_severity_pct"],
                    ],
                    [
                        sim_res["daily_demand_ml"],
                        sim_res["daily_supply_ml"],
                        sim_res["leakage_loss_ml"],
                        sim_res["shortage_severity_pct"],
                    ],
                    title="Baseline vs Selected Water Scenario",
                ),
                use_container_width=True,
            )

    days = list(range(1, len(sim_res["reservoir_level_series"]) + 1))
    st.plotly_chart(
        line_series_chart(
            days,
            {
                "Configured Reservoir Level (%)": sim_res["reservoir_level_series"],
                "Baseline Reservoir Level (%)": base_res["reservoir_level_series"][: len(days)]
                if len(base_res["reservoir_level_series"]) >= len(days)
                else sim_res["reservoir_level_series"],
            },
            f"Reservoir Storage Trajectory Over {len(days)} Days",
            x_title="Simulation Day",
            y_title="Reservoir Fill Level (%)",
            threshold_line=20.0,
            threshold_label="Emergency Reserve (20%)",
        ),
        use_container_width=True,
    )

    st.subheader("🎯 Water Conservation & Supply Recommendations")
    rec_out = generate_ai_recommendations("water", base_params, params, base_res, sim_res, {})
    render_recommendation_cards(rec_out["recommendations"])
