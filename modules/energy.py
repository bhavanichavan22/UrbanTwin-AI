"""
UrbanTwin AI – Module 6: Energy Management
Monitors electricity demand, renewable share, peak load utilization,
grid shortages, carbon footprint, and energy-saving recommendations.
"""

import streamlit as st

from modules.recommendations import generate_ai_recommendations, render_recommendation_cards
from utils.calculations import get_default_params, simulate_energy
from utils.charts import donut_chart, gauge_chart, line_series_chart
from utils.helpers import render_disclaimer, render_hero, render_kpi_card, render_sector_inputs


def render_energy_module() -> None:
    render_hero(
        "⚡ Energy Management & Grid Simulation",
        "Monitor urban electricity consumption, renewable energy share, peak grid stress, and carbon savings.",
        "Conceptual Urban Power & Renewables Model",
    )
    render_disclaimer()

    col_in, col_out = st.columns([1.05, 1.45])
    with col_in:
        st.subheader("Grid & Renewable Parameters")
        preset = st.radio(
            "Energy Scenario",
            ["Baseline Grid", "Heatwave Peak Demand (+25%)", "Clean Grid (+20% Renewable & Efficiency)"],
            horizontal=True,
        )
        overrides = get_default_params("energy")
        if preset == "Heatwave Peak Demand (+25%)":
            overrides["electricity_demand_mwh"] = round(overrides["electricity_demand_mwh"] * 1.25, 0)
            overrides["peak_demand_factor"] = 1.50
        elif preset == "Clean Grid (+20% Renewable & Efficiency)":
            overrides["renewable_energy_pct"] = min(100.0, overrides["renewable_energy_pct"] + 20.0)
            overrides["efficiency_measures_pct"] = 38.0

        params = render_sector_inputs("energy", prefix="mod_energy", overrides=overrides)
        base_params = get_default_params("energy")
        base_res = simulate_energy(base_params)
        sim_res = simulate_energy(params)

    with col_out:
        st.subheader("Grid Load & Sustainability Metrics")
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            render_kpi_card("Effective Demand", f"{sim_res['effective_demand_mwh']:.0f} MWh", f"{sim_res['per_capita_kwh']:.2f} kWh/person/d", sim_res["severity"])
        with k2:
            render_kpi_card("Renewable Share", f"{sim_res['renewable_energy_pct']:.1f}%", f"{sim_res['renewable_mwh']:.0f} MWh/day clean")
        with k3:
            render_kpi_card("Peak Utilization", f"{sim_res['peak_load_utilization_pct']:.1f}%", f"Shortage: {sim_res['shortage_pct']:.1f}%")
        with k4:
            render_kpi_card("Carbon Footprint", f"{sim_res['carbon_tonnes_day']:.0f} tCO₂/d", f"Reserve Margin: {sim_res['reserve_margin_pct']:.1f}%")

        g1, g2 = st.columns([1, 1.35])
        with g1:
            st.plotly_chart(
                gauge_chart(sim_res["peak_load_utilization_pct"], "Peak Grid Utilization (%)", max_val=120.0, invert_colors=True),
                use_container_width=True,
            )
        with g2:
            st.plotly_chart(
                donut_chart(
                    ["Renewable Supply (MWh)", "Fossil Generation (MWh)"],
                    [sim_res["renewable_mwh"], sim_res["fossil_mwh"]],
                    "Daily Energy Generation Mix",
                ),
                use_container_width=True,
            )

    hours = [f"{h:02d}:00" for h in range(24)]
    cap_mw = round(sim_res["grid_capacity_mwh"] / 24.0, 1)
    st.plotly_chart(
        line_series_chart(
            hours,
            {
                "Hourly Grid Demand (MW)": sim_res["hourly_demand_mw"],
                "Renewable Generation (MW)": sim_res["hourly_renewable_mw"],
            },
            "24-Hour Electricity Demand vs. Renewable Supply Curve",
            x_title="Hour of Day",
            y_title="Power (MW)",
            threshold_line=cap_mw,
            threshold_label=f"Avg Capacity ({cap_mw} MW)",
        ),
        use_container_width=True,
    )

    st.subheader("🎯 Energy-Saving & Grid Resilience Recommendations")
    rec_out = generate_ai_recommendations("energy", base_params, params, base_res, sim_res, {})
    render_recommendation_cards(rec_out["recommendations"])
