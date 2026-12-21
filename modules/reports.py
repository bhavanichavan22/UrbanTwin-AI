"""
UrbanTwin AI – Module 9: Reports & Analytics
Simulation history, sector-wise performance summaries, side-by-side scenario
comparison, downloadable PDF reports, and CSV data export.
"""

import pandas as pd
import plotly.express as px
import streamlit as st

from config import Config
from database.db import delete_simulation, get_simulation_by_id, get_simulations, load_city_metrics_df, log_report
from modules.recommendations import render_recommendation_cards
from utils.charts import grouped_comparison_chart
from utils.helpers import (
    generate_simulation_pdf_bytes,
    render_disclaimer,
    render_hero,
    render_kpi_card,
    severity_pill,
    simulation_to_csv_bytes,
)


def render_reports_module() -> None:
    render_hero(
        "📑 Reports & Urban Analytics",
        "Explore simulation history, compare scenarios side-by-side, and export PDF & CSV performance reports.",
        "ReportLab PDF + Pandas CSV Analytics",
    )
    render_disclaimer()

    sims = get_simulations(limit=100)
    telemetry_df = load_city_metrics_df()

    tab_hist, tab_cmp, tab_sector = st.tabs([
        "🗂️ Simulation History & Exports",
        "⚖️ Before / After & Multi-Scenario Comparison",
        "📊 Sector-Wise Performance Summary",
    ])

    # ------------------------------------------------------------------
    # Tab 1: Simulation History & Exports
    # ------------------------------------------------------------------
    with tab_hist:
        f1, f2 = st.columns([1, 2])
        with f1:
            sec_filter = st.selectbox(
                "Filter Sector",
                ["all"] + list(Config.SECTORS.keys()),
                format_func=lambda k: "All Sectors" if k == "all" else Config.SECTORS[k]["label"],
            )
        with f2:
            search_q = st.text_input("Search Scenario Name", placeholder="e.g., Drought, Vehicle, Clean Grid...")

        filtered = [
            s for s in sims
            if (sec_filter == "all" or s["sector"] == sec_filter)
            and (not search_q.strip() or search_q.lower() in s["scenario_name"].lower())
        ]

        if not filtered:
            st.info("No saved simulations found. Run a simulation in **AI Scenario Simulator** to populate history.")
        else:
            summary_rows = [
                {
                    "ID": s["simulation_id"],
                    "Scenario": s["scenario_name"],
                    "Sector": Config.SECTORS.get(s["sector"], {}).get("label", s["sector"]),
                    "Severity": s["severity"],
                    "Health Score": s["city_health_score"],
                    "Timestamp": s["created_at"],
                }
                for s in filtered
            ]
            hist_df = pd.DataFrame(summary_rows)
            st.dataframe(hist_df, use_container_width=True, hide_index=True)

            st.download_button(
                "⬇️ Export Full Simulation History (CSV)",
                data=hist_df.to_csv(index=False).encode("utf-8"),
                file_name="UrbanTwin_Simulation_History.csv",
                mime="text/csv",
            )

            st.markdown("---")
            st.subheader("Inspect & Export Individual Simulation Report")
            selected_id = st.selectbox(
                "Select Simulation ID",
                [s["simulation_id"] for s in filtered],
                format_func=lambda sid: next(
                    f"#{x['simulation_id']} · {x['scenario_name']} ({x['severity']})"
                    for x in filtered if x["simulation_id"] == sid
                ),
            )
            detail = get_simulation_by_id(selected_id)
            if detail:
                c1, c2, c3 = st.columns(3)
                c1.metric("Sector", Config.SECTORS.get(detail["sector"], {}).get("label", detail["sector"]))
                c2.metric("Severity", detail["severity"])
                c3.metric("Sector Health Score", f"{detail['city_health_score']:.1f}/100")

                if detail.get("ai_summary"):
                    st.markdown(f"<div class='ut-card'><div class='ut-card-title'>AI Executive Summary</div>{detail['ai_summary']}</div>", unsafe_allow_html=True)

                if detail.get("recommendations"):
                    with st.expander("View Saved Recommendations", expanded=False):
                        render_recommendation_cards(detail["recommendations"])

                b1, b2, b3 = st.columns(3)
                with b1:
                    pdf_data = generate_simulation_pdf_bytes(detail, detail.get("recommendations", []))
                    fname = f"UrbanTwin_Report_{detail['simulation_id']}.pdf"
                    if st.download_button("📄 Download PDF Report", data=pdf_data, file_name=fname, mime="application/pdf", use_container_width=True):
                        log_report(detail["simulation_id"], "PDF", fname)
                with b2:
                    csv_data = simulation_to_csv_bytes(detail)
                    st.download_button(
                        "📊 Download Metrics CSV",
                        data=csv_data,
                        file_name=f"UrbanTwin_Metrics_{detail['simulation_id']}.csv",
                        mime="text/csv",
                        use_container_width=True,
                    )
                with b3:
                    if st.button("🗑️ Delete Simulation", use_container_width=True):
                        delete_simulation(detail["simulation_id"])
                        st.success("Simulation deleted.")
                        st.rerun()

    # ------------------------------------------------------------------
    # Tab 2: Multi-Scenario Comparison
    # ------------------------------------------------------------------
    with tab_cmp:
        st.subheader("Side-by-Side Scenario Comparison")
        cmp_sector = st.selectbox(
            "Select Sector to Compare",
            list(Config.SECTORS.keys()),
            format_func=lambda k: f"{Config.SECTORS[k]['icon']} {Config.SECTORS[k]['label']}",
        )
        sector_sims = [s for s in sims if s["sector"] == cmp_sector]
        if len(sector_sims) < 2:
            st.info("Run and save at least 2 simulations in this sector to compare them side-by-side.")
        else:
            sel_ids = st.multiselect(
                "Pick 2 Scenarios to Compare",
                [s["simulation_id"] for s in sector_sims],
                default=[sector_sims[0]["simulation_id"], sector_sims[1]["simulation_id"]],
                max_selections=2,
                format_func=lambda sid: next(
                    f"#{x['simulation_id']} · {x['scenario_name']} ({x['created_at']})"
                    for x in sector_sims if x["simulation_id"] == sid
                ),
            )
            if len(sel_ids) == 2:
                s1 = next(x for x in sector_sims if x["simulation_id"] == sel_ids[0])
                s2 = next(x for x in sector_sims if x["simulation_id"] == sel_ids[1])

                numeric_keys = [
                    k for k, v in s1["simulated_results"].items()
                    if isinstance(v, (int, float)) and isinstance(s2["simulated_results"].get(k), (int, float))
                ]
                cmp_rows = []
                for k in numeric_keys:
                    v1 = s1["simulated_results"][k]
                    v2 = s2["simulated_results"][k]
                    cmp_rows.append({
                        "Metric": k.replace("_", " ").title(),
                        s1["scenario_name"]: v1,
                        s2["scenario_name"]: v2,
                        "Difference": round(v2 - v1, 2),
                    })
                st.dataframe(pd.DataFrame(cmp_rows), use_container_width=True, hide_index=True)

                chart_keys = numeric_keys[:5]
                st.plotly_chart(
                    grouped_comparison_chart(
                        [k.replace("_", " ").title() for k in chart_keys],
                        [s1["simulated_results"][k] for k in chart_keys],
                        [s2["simulated_results"][k] for k in chart_keys],
                        title=f"Comparison: {s1['scenario_name']} vs {s2['scenario_name']}",
                    ),
                    use_container_width=True,
                )

    # ------------------------------------------------------------------
    # Tab 3: Sector-Wise Performance Summary
    # ------------------------------------------------------------------
    with tab_sector:
        st.subheader("City Performance Summary (Synthetic Telemetry + Simulation Activity)")
        if not telemetry_df.empty:
            k1, k2, k3, k4 = st.columns(4)
            with k1:
                render_kpi_card("Avg Congestion", f"{telemetry_df['congestion_index'].mean():.1f}%", "180-day synthetic mean")
            with k2:
                render_kpi_card("Avg Reservoir Fill", f"{telemetry_df['reservoir_level_pct'].mean():.1f}%", f"Min: {telemetry_df['reservoir_level_pct'].min():.1f}%")
            with k3:
                render_kpi_card("Avg AQI", f"{telemetry_df['aqi'].mean():.0f}", f"Peak AQI: {telemetry_df['aqi'].max():.0f}")
            with k4:
                render_kpi_card("Avg Renewable Mix", f"{telemetry_df['renewable_energy_pct'].mean():.1f}%", f"Avg Demand: {telemetry_df['energy_demand_mwh'].mean():.0f} MWh")

            corr_cols = [
                "congestion_index", "reservoir_level_pct", "waste_collection_eff_pct",
                "aqi", "energy_demand_mwh", "renewable_energy_pct",
            ]
            corr = telemetry_df[corr_cols].corr().round(2)
            fig_corr = px.imshow(
                corr,
                text_auto=True,
                color_continuous_scale="Teal",
                title="Cross-Sector Correlation Matrix (Synthetic Telemetry)",
            )
            fig_corr.update_layout(height=420, paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig_corr, use_container_width=True)

        if sims:
            sim_df = pd.DataFrame(sims)
            sec_summary = sim_df.groupby("sector").agg(
                Total_Runs=("simulation_id", "count"),
                Avg_Health_Score=("city_health_score", "mean"),
            ).reset_index()
            sec_summary["Sector"] = sec_summary["sector"].map(lambda k: Config.SECTORS.get(k, {}).get("label", k))
            sec_summary["Avg_Health_Score"] = sec_summary["Avg_Health_Score"].round(1)
            st.dataframe(sec_summary[["Sector", "Total_Runs", "Avg_Health_Score"]], use_container_width=True, hide_index=True)
