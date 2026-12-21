"""
UrbanTwin AI – Module 10: Alerts & Notifications
Monitors critical urban thresholds across all 5 sectors, records simulation-triggered
alerts in SQLite, and detects anomalies in historical synthetic telemetry.
"""

from typing import Any, Dict, List, Optional
import streamlit as st

from config import Config
from database.db import acknowledge_alert, create_alert, get_alerts, load_city_metrics_df
from utils.calculations import detect_telemetry_anomalies
from utils.helpers import render_disclaimer, render_hero, render_kpi_card, severity_pill


def evaluate_and_record_alerts(sector: str, sim_results: Dict[str, Any], simulation_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """Inspect simulation outputs and log threshold breaches into SQLite alerts."""
    triggered: List[Dict[str, Any]] = []

    if sector == "traffic":
        ci = float(sim_results.get("congestion_index", 0))
        if ci >= 85.0:
            triggered.append(("CRITICAL", "Severe Traffic Gridlock", f"Congestion Index reached {ci:.1f}% (critical >85%).", "congestion_index", ci, 85.0))
        elif ci >= 60.0:
            triggered.append(("WARNING", "High Corridor Congestion", f"Congestion Index reached {ci:.1f}% (warning >60%).", "congestion_index", ci, 60.0))

    elif sector == "water":
        wsi = float(sim_results.get("water_stress_index", 0))
        end_lvl = float(sim_results.get("end_reservoir_level_pct", 100))
        if wsi >= 0.75 or end_lvl < 20.0:
            triggered.append(("CRITICAL", "Critical Water Shortage Risk", f"Water Stress Index {wsi:.2f}, ending reservoir {end_lvl:.1f}%.", "water_stress_index", wsi, 0.75))
        elif wsi >= 0.50 or end_lvl < 35.0:
            triggered.append(("WARNING", "Moderate-High Water Stress", f"Water Stress Index {wsi:.2f}, ending reservoir {end_lvl:.1f}%.", "water_stress_index", wsi, 0.50))

    elif sector == "waste":
        ori = float(sim_results.get("overflow_risk_index", 0))
        ces = float(sim_results.get("collection_efficiency_score", 100))
        if ori >= 0.75 or ces < 60.0:
            triggered.append(("CRITICAL", "Landfill Overflow / Collection Failure", f"Overflow Risk {ori:.2f}, Collection Efficiency {ces:.1f}%.", "overflow_risk_index", ori, 0.75))
        elif ori >= 0.55 or ces < 80.0:
            triggered.append(("WARNING", "Waste Collection Backlog Warning", f"Overflow Risk {ori:.2f}, Collection Efficiency {ces:.1f}%.", "overflow_risk_index", ori, 0.55))

    elif sector == "air_quality":
        aqi = float(sim_results.get("estimated_aqi", 0))
        if aqi > 200.0:
            triggered.append(("CRITICAL", "Poor / Hazardous Air Quality Alert", f"Estimated AQI surged to {aqi:.0f} ({sim_results.get('aqi_category', '')}).", "estimated_aqi", aqi, 200.0))
        elif aqi > 100.0:
            triggered.append(("WARNING", "Moderate Air Quality Advisory", f"Estimated AQI reached {aqi:.0f} ({sim_results.get('aqi_category', '')}).", "estimated_aqi", aqi, 100.0))

    elif sector == "energy":
        util = float(sim_results.get("peak_load_utilization_pct", 0))
        shortage = float(sim_results.get("shortage_pct", 0))
        if shortage > 5.0 or util >= 95.0:
            triggered.append(("CRITICAL", "Grid Overload & Power Shortage", f"Peak grid utilization {util:.1f}%, supply deficit {shortage:.1f}%.", "peak_load_utilization_pct", util, 95.0))
        elif util >= 80.0:
            triggered.append(("WARNING", "High Peak Energy Demand", f"Peak grid utilization reached {util:.1f}% of rated capacity.", "peak_load_utilization_pct", util, 80.0))

    recorded = []
    for sev, title, msg, m_name, m_val, thresh in triggered:
        aid = create_alert(sector, sev, title, msg, m_name, m_val, thresh, simulation_id=simulation_id)
        recorded.append({"alert_id": aid, "severity": sev, "title": title, "message": msg})
    return recorded


def render_alerts_module() -> None:
    render_hero(
        "🚨 Alerts & Notifications Center",
        "Threshold-based warnings across Traffic, Water, Waste, Air Quality, and Energy plus ML anomaly detection.",
        "Real-Time Rule Alerts + IsolationForest Telemetry Scan",
    )
    render_disclaimer()

    all_alerts = get_alerts(include_acknowledged=True)
    active_alerts = [a for a in all_alerts if not a["is_acknowledged"]]
    crit_count = sum(1 for a in active_alerts if a["severity"] == "CRITICAL")
    warn_count = sum(1 for a in active_alerts if a["severity"] == "WARNING")
    info_count = sum(1 for a in active_alerts if a["severity"] == "INFO")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Active Alerts", str(len(active_alerts)), "Unacknowledged items", "Critical" if crit_count else "Normal")
    with c2:
        render_kpi_card("Critical", str(crit_count), "Immediate action needed", "Critical" if crit_count else "Normal")
    with c3:
        render_kpi_card("Warnings", str(warn_count), "Approaching thresholds", "Warning" if warn_count else "Normal")
    with c4:
        render_kpi_card("Advisory / Info", str(info_count), "Optimization opportunities", "Info")

    st.markdown("---")
    f1, f2, f3 = st.columns(3)
    with f1:
        sec_filter = st.selectbox(
            "Filter by Sector",
            ["all"] + list(Config.SECTORS.keys()),
            format_func=lambda k: "All Sectors" if k == "all" else Config.SECTORS[k]["label"],
        )
    with f2:
        sev_filter = st.selectbox("Filter by Severity", ["all", "CRITICAL", "WARNING", "INFO"])
    with f3:
        show_ack = st.checkbox("Show Acknowledged Alerts", value=False)

    filtered = get_alerts(include_acknowledged=show_ack, sector=sec_filter, severity=sev_filter)
    st.subheader(f"Alert Feed ({len(filtered)})")

    if not filtered:
        st.success("No alerts match the current filter criteria.")
    else:
        for alert in filtered:
            sev = alert["severity"]
            cls = "ut-alert-crit" if sev == "CRITICAL" else ("ut-alert-warn" if sev == "WARNING" else "ut-alert-info")
            sec_meta = Config.SECTORS.get(alert["sector"], {"icon": "🏙️", "label": alert["sector"]})
            col_a, col_b = st.columns([5, 1])
            with col_a:
                st.markdown(
                    f"""
                    <div class="ut-alert {cls}">
                        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
                            <strong>{sec_meta['icon']} {alert['title']}</strong>
                            <span>{severity_pill(sev)} &nbsp;<small>{alert['created_at']}</small></span>
                        </div>
                        <div style="margin-top:4px;font-size:0.90rem;">{alert['message']}</div>
                        <div style="margin-top:4px;font-size:0.78rem;opacity:0.85;">
                            Sector: {sec_meta['label']} · Metric: <code>{alert['metric_name']}</code> = <b>{alert['metric_value']:.2f}</b> (Threshold: {alert['threshold']:.2f})
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with col_b:
                if not alert["is_acknowledged"]:
                    if st.button("Acknowledge", key=f"ack_{alert['alert_id']}", use_container_width=True):
                        acknowledge_alert(alert["alert_id"], True)
                        st.rerun()
                else:
                    if st.button("Reopen", key=f"reopen_{alert['alert_id']}", use_container_width=True):
                        acknowledge_alert(alert["alert_id"], False)
                        st.rerun()

    st.markdown("---")
    st.subheader("🤖 Scikit-Learn Telemetry Anomaly Scanner (IsolationForest)")
    st.caption("Scans the 180-day synthetic city telemetry dataset to surface multi-sector outlier days.")
    df = load_city_metrics_df()
    if not df.empty:
        anomalies = detect_telemetry_anomalies(df)
        st.dataframe(
            anomalies[["date", "congestion_index", "reservoir_level_pct", "waste_collection_eff_pct", "aqi", "energy_demand_mwh"]],
            use_container_width=True,
            hide_index=True,
        )
