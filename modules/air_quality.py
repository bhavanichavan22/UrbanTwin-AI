"""
UrbanTwin AI – Module 5: Air Quality Monitoring
Composite CPCB/WHO AQI, PM2.5, PM10, CO2, NO2 estimates, wind dispersion,
green cover absorption, and industrial/vehicular pollution scenarios.
"""

import streamlit as st

from modules.recommendations import generate_ai_recommendations, render_recommendation_cards
from utils.calculations import get_default_params, simulate_air_quality
from utils.charts import donut_chart, gauge_chart, line_series_chart
from utils.helpers import render_disclaimer, render_hero, render_kpi_card, render_sector_inputs


def render_air_quality_module() -> None:
    render_hero(
        "🌫️ Air Quality Monitoring & Simulation",
        "Monitor AQI, PM2.5, PM10, CO₂, and NO₂ levels across industrial, vehicular, wind, and green-cover scenarios.",
        "Conceptual CPCB / WHO Composite AQI Model",
    )
    render_disclaimer()

    col_in, col_out = st.columns([1.05, 1.45])
    with col_in:
        st.subheader("Emission & Dispersion Parameters")
        preset = st.radio(
            "Air Quality Scenario",
            ["Baseline Conditions", "Industrial & Diesel Surge", "Clean Air Transit + Green Belt"],
            horizontal=True,
        )
        overrides = get_default_params("air_quality")
        if preset == "Industrial & Diesel Surge":
            overrides["industrial_emission_factor"] = 72.0
            overrides["diesel_fraction_pct"] = 50.0
            overrides["wind_speed_kmh"] = 6.0
        elif preset == "Clean Air Transit + Green Belt":
            overrides["diesel_fraction_pct"] = 10.0
            overrides["green_cover_index"] = 48.0
            overrides["industrial_emission_factor"] = 28.0

        params = render_sector_inputs("air_quality", prefix="mod_aqi", overrides=overrides)
        base_params = get_default_params("air_quality")
        base_res = simulate_air_quality(base_params)
        sim_res = simulate_air_quality(params)

    with col_out:
        st.subheader("Air Pollution Indicators")
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            render_kpi_card("Estimated AQI", f"{sim_res['estimated_aqi']:.0f}", f"Category: {sim_res['aqi_category']}", sim_res["severity"])
        with k2:
            render_kpi_card("PM2.5 / PM10", f"{sim_res['pm25']:.1f} µg/m³", f"PM10: {sim_res['pm10']:.1f} µg/m³")
        with k3:
            render_kpi_card("CO₂ / NO₂", f"{sim_res['co2_ppm']:.0f} ppm", f"NO₂: {sim_res['no2']:.1f} µg/m³")
        with k4:
            render_kpi_card("Affected Population", f"{sim_res['affected_population']:,}", f"Health Risk Index: {sim_res['health_risk_index']:.2f}")

        g1, g2 = st.columns([1, 1.35])
        with g1:
            st.plotly_chart(
                gauge_chart(sim_res["estimated_aqi"], "Composite AQI (0–500)", max_val=500.0, invert_colors=True),
                use_container_width=True,
            )
        with g2:
            st.plotly_chart(
                donut_chart(
                    ["Vehicle Emissions Score", "Industrial Contribution"],
                    [sim_res["vehicle_emission_score"], sim_res["industrial_contribution"]],
                    "Relative Pollution Source Contribution",
                ),
                use_container_width=True,
            )

    hours = [f"{h:02d}:00" for h in range(24)]
    st.plotly_chart(
        line_series_chart(
            hours,
            {
                "Configured AQI Profile": sim_res["hourly_aqi_profile"],
                "Baseline AQI Profile": base_res["hourly_aqi_profile"],
            },
            "24-Hour Diurnal AQI Variation (Traffic Peak Coupling)",
            x_title="Hour of Day",
            y_title="Estimated AQI",
            threshold_line=200.0,
            threshold_label="Poor Air Quality (AQI 200)",
        ),
        use_container_width=True,
    )

    st.subheader("🎯 Air Quality Improvement Recommendations")
    rec_out = generate_ai_recommendations("air_quality", base_params, params, base_res, sim_res, {})
    render_recommendation_cards(rec_out["recommendations"])
