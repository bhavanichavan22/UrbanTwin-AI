"""
UrbanTwin AI – Module 1: Smart City Dashboard
Displays Overall City Health Score, 5-Sector KPIs, Active Alerts,
Interactive Telemetry Charts, and Scikit-learn ML Forecast Trends.
"""

import streamlit as st

from config import Config
from database.db import get_alerts, get_simulations, load_city_metrics_df
from utils.calculations import compute_city_health_snapshot, forecast_telemetry_metric
from utils.charts import forecast_chart, gauge_chart, line_series_chart, sector_radar_chart
from utils.helpers import render_disclaimer, render_hero, render_kpi_card, severity_pill


def render_dashboard_module() -> None:
    render_hero(
        "🏙️ UrbanTwin AI – Smart City Command Dashboard",
        "Unified digital twin overview across Traffic, Water, Waste, Air Quality, and Energy systems.",
        "Synthetic Telemetry + Conceptual Models",
    )
    render_disclaimer()

    snapshot = compute_city_health_snapshot()
    sectors = snapshot["sectors"]
    chs = snapshot["city_health_score"]
    active_alerts = get_alerts(include_acknowledged=False)
    sims = get_simulations(limit=5)

    # Top KPI Row
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    with c1:
        sev = "Normal" if chs >= 70 else ("Warning" if chs >= 50 else "Critical")
        render_kpi_card("City Health Score", f"{chs:.1f}/100", f"Urban Stress: {snapshot['urban_stress_index']:.1f}", sev)
    with c2:
        tr = sectors["traffic"]
        render_kpi_card("Traffic Congestion", f"{tr['congestion_index']:.1f}%", f"Travel: {tr['avg_travel_time_min']:.1f} min", tr["severity"])
    with c3:
        wa = sectors["water"]
        render_kpi_card("Water Availability", f"{wa['water_availability_pct']:.1f}%", f"WSI: {wa['water_stress_index']:.2f}", wa["severity"])
    with c4:
        ws = sectors["waste"]
        render_kpi_card("Waste Efficiency", f"{ws['collection_efficiency_score']:.1f}%", f"Recycling: {ws['recycling_rate_pct']:.0f}%", ws["severity"])
    with c5:
        aq = sectors["air_quality"]
        render_kpi_card("Air Quality (AQI)", f"{aq['estimated_aqi']:.0f}", f"{aq['aqi_category']} · PM2.5 {aq['pm25']}", aq["severity"])
    with c6:
        en = sectors["energy"]
        render_kpi_card("Energy Demand", f"{en['effective_demand_mwh']:.0f} MWh", f"Renewable: {en['renewable_energy_pct']:.0f}%", en["severity"])

    st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)

    # Gauge + Radar + Active Alerts Summary
    col_left, col_mid, col_right = st.columns([1.05, 1.35, 1.1])
    with col_left:
        st.plotly_chart(gauge_chart(chs, "Overall City Health Score", max_val=100.0), use_container_width=True)
        st.caption("Computed across all 5 urban sectors using baseline city parameters.")

    with col_mid:
        radar_scores = {
            "Traffic": sectors["traffic"]["sector_health_score"],
            "Water": sectors["water"]["sector_health_score"],
            "Waste": sectors["waste"]["sector_health_score"],
            "Air Quality": sectors["air_quality"]["sector_health_score"],
            "Energy": sectors["energy"]["sector_health_score"],
        }
        st.plotly_chart(sector_radar_chart(radar_scores), use_container_width=True)

    with col_right:
        st.markdown(f"<div class='ut-card'><div class='ut-card-title'>🚨 Active City Alerts ({len(active_alerts)})</div>", unsafe_allow_html=True)
        if not active_alerts:
            st.success("All monitored sectors are operating within normal thresholds.")
        else:
            for a in active_alerts[:4]:
                st.markdown(
                    f"<div style='margin-bottom:8px;padding-bottom:6px;border-bottom:1px solid #EEF4F8;'>"
                    f"{severity_pill(a['severity'])} <strong style='font-size:0.87rem;'>{a['title']}</strong><br>"
                    f"<span style='font-size:0.80rem;color:#475569;'>{a['message']}</span></div>",
                    unsafe_allow_html=True,
                )
        st.markdown("</div>", unsafe_allow_html=True)

    # Synthetic Telemetry Trends + Scikit-learn Forecast
    df = load_city_metrics_df()
    if not df.empty:
        st.markdown("---")
        st.subheader("📈 Historical Synthetic Telemetry & Scikit-Learn ML Forecast")
        st.caption("Data Source: Synthetic 180-day smart-city telemetry stored in SQLite (`city_metrics`).")

        t1, t2 = st.columns([1.2, 1.0])
        with t1:
            recent = df.tail(60)
            fig_multi = line_series_chart(
                recent["date"].tolist(),
                {
                    "Congestion Index (%)": recent["congestion_index"].tolist(),
                    "Reservoir Level (%)": recent["reservoir_level_pct"].tolist(),
                    "Waste Efficiency (%)": recent["waste_collection_eff_pct"].tolist(),
                    "Renewable Energy (%)": recent["renewable_energy_pct"].tolist(),
                },
                "60-Day Multi-Sector Performance Indicators (Synthetic)",
                x_title="Date",
                y_title="Percentage (%)",
            )
            st.plotly_chart(fig_multi, use_container_width=True)

        with t2:
            metric_map = {
                "Air Quality Index (AQI)": ("aqi", "AQI"),
                "Traffic Congestion Index (%)": ("congestion_index", "Congestion (%)"),
                "Energy Demand (MWh/day)": ("energy_demand_mwh", "MWh/day"),
                "Reservoir Level (%)": ("reservoir_level_pct", "Fill (%)"),
            }
            selected_m = st.selectbox("ML Forecast Target (14-Day Horizon)", list(metric_map.keys()))
            col_name, y_lbl = metric_map[selected_m]
            fc = forecast_telemetry_metric(df, col_name, horizon_days=14)
            st.plotly_chart(
                forecast_chart(fc["history"], fc["forecast"], f"RandomForest Forecast: {selected_m}", y_lbl),
                use_container_width=True,
            )
            st.caption(f"ML Holdout Validation (Synthetic Split) — MAE: **{fc['mae']}**, R²: **{fc['r2']}** | Indicative ML Estimate")

    # Recent Simulations
    st.markdown("---")
    st.subheader("🧪 Recent Scenario Simulations")
    if not sims:
        st.info("No simulations saved yet. Visit **AI Scenario Simulator** in the sidebar to run your first What-If scenario.")
    else:
        for s in sims:
            sec_label = Config.SECTORS.get(s["sector"], {}).get("label", s["sector"])
            icon = Config.SECTORS.get(s["sector"], {}).get("icon", "🏙️")
            st.markdown(
                f"<div class='ut-card' style='padding:12px 16px;margin-bottom:8px;'>"
                f"<strong>{icon} {s['scenario_name']}</strong> &nbsp; {severity_pill(s['severity'])} "
                f"<span style='float:right;color:#64748B;font-size:0.82rem;'>{s['created_at']}</span><br>"
                f"<span style='font-size:0.85rem;color:#475569;'>Sector: {sec_label} · Health Score: <b>{s['city_health_score']:.1f}/100</b></span>"
                f"</div>",
                unsafe_allow_html=True,
            )
