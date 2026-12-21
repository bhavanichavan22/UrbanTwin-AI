"""
UrbanTwin AI – Module 2: Traffic Management Simulation
BPR travel-time model, normal vs peak-hour comparison, capacity & signal adjustments,
and congestion/emission visualization.
"""

import streamlit as st

from modules.recommendations import generate_ai_recommendations, render_recommendation_cards
from utils.calculations import get_default_params, simulate_traffic
from utils.charts import gauge_chart, grouped_comparison_chart, line_series_chart
from utils.helpers import render_disclaimer, render_hero, render_kpi_card, render_sector_inputs


def render_traffic_module() -> None:
    render_hero(
        "🚦 Traffic Management Simulation",
        "Simulate traffic density, vehicle volume, road capacity, signal timing, and peak-hour travel delays (BPR Model).",
        "Conceptual BPR Transportation Model",
    )
    render_disclaimer()

    col_in, col_out = st.columns([1.05, 1.45])
    with col_in:
        st.subheader("Configure Corridor Parameters")
        preset = st.radio(
            "Scenario Mode",
            ["Custom Configuration", "Normal Off-Peak (1.0×)", "Morning Peak Rush (1.45×)", "Severe Event Surge (+35% Volume)"],
            horizontal=True,
        )
        overrides = get_default_params("traffic")
        if preset == "Normal Off-Peak (1.0×)":
            overrides["peak_hour_multiplier"] = 1.0
        elif preset == "Morning Peak Rush (1.45×)":
            overrides["peak_hour_multiplier"] = 1.45
        elif preset == "Severe Event Surge (+35% Volume)":
            overrides["num_vehicles"] = int(overrides["num_vehicles"] * 1.35)
            overrides["peak_hour_multiplier"] = 1.5

        params = render_sector_inputs("traffic", prefix="mod_traffic", overrides=overrides)

        normal_params = dict(params)
        normal_params["peak_hour_multiplier"] = 1.0
        normal_res = simulate_traffic(normal_params)
        peak_res = simulate_traffic(params)

    with col_out:
        st.subheader("Simulated Traffic Impact")
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            render_kpi_card("Congestion Index", f"{peak_res['congestion_index']:.1f}%", f"Normal: {normal_res['congestion_index']:.1f}%", peak_res["severity"])
        with k2:
            render_kpi_card("Avg Travel Time", f"{peak_res['avg_travel_time_min']:.1f} min", f"Free-flow: {peak_res['free_flow_time_min']:.0f} min")
        with k3:
            render_kpi_card("Total Delay", f"+{peak_res['total_delay_min']:.1f} min", f"Avg Speed: {peak_res['avg_speed_kmh']:.1f} km/h")
        with k4:
            render_kpi_card("V/C Ratio", f"{peak_res['vc_ratio']:.2f}", f"Emission Index: {peak_res['emission_factor']:.1f}")

        g1, g2 = st.columns([1, 1.5])
        with g1:
            st.plotly_chart(
                gauge_chart(peak_res["congestion_index"], "Congestion Index (%)", max_val=100.0, invert_colors=True),
                use_container_width=True,
            )
        with g2:
            st.plotly_chart(
                grouped_comparison_chart(
                    ["Congestion (%)", "Travel Time (min)", "Delay (min)", "Emission Index"],
                    [
                        normal_res["congestion_index"],
                        normal_res["avg_travel_time_min"],
                        normal_res["total_delay_min"],
                        normal_res["emission_factor"],
                    ],
                    [
                        peak_res["congestion_index"],
                        peak_res["avg_travel_time_min"],
                        peak_res["total_delay_min"],
                        peak_res["emission_factor"],
                    ],
                    title="Normal (1.0×) vs Configured Peak Scenario",
                ),
                use_container_width=True,
            )

    hours = [f"{h:02d}:00" for h in range(24)]
    c_chart1, c_chart2 = st.columns(2)
    with c_chart1:
        st.plotly_chart(
            line_series_chart(
                hours,
                {"Hourly Congestion (%)": peak_res["hourly_congestion"]},
                "24-Hour Corridor Congestion Profile",
                x_title="Hour of Day",
                y_title="Congestion Index (%)",
                threshold_line=85.0,
                threshold_label="Critical (85%)",
            ),
            use_container_width=True,
        )
    with c_chart2:
        st.plotly_chart(
            line_series_chart(
                hours,
                {"Estimated Travel Time (min)": peak_res["hourly_travel_time"]},
                "24-Hour Network Travel Time (BPR Curve)",
                x_title="Hour of Day",
                y_title="Travel Time (min)",
            ),
            use_container_width=True,
        )

    st.subheader("🎯 Traffic Optimization Recommendations")
    rec_out = generate_ai_recommendations("traffic", normal_params, params, normal_res, peak_res, {})
    render_recommendation_cards(rec_out["recommendations"])
