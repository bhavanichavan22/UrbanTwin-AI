"""
UrbanTwin AI – Module 8: AI Recommendation Engine
Generates prioritized, plain-language urban policy recommendations using
an LLM API (Gemini / OpenAI) when configured, with a deterministic
multi-criteria rule-based fallback engine (Report Sec 6.9 & 7.7).
"""

import json
import os
from typing import Any, Dict, List, Tuple

import requests
import streamlit as st

from config import Config
from database.db import get_recent_recommendations, get_simulations
from utils.helpers import render_disclaimer, render_hero, severity_pill

SCORE_MAP = {"High": 3.0, "Medium": 2.0, "Low": 1.0}
FEASIBILITY_MAP = {"Low": 3.0, "Medium": 2.0, "High": 1.0}  # Low difficulty = High feasibility


def score_and_rank_recommendations(raw_recs: List[Dict[str, Any]], severity: str) -> List[Dict[str, Any]]:
    """Apply Report Sec 7.7 multi-criteria composite scoring (1.0 to 3.0)."""
    urgency_label = "High" if severity == "Critical" else ("Medium" if severity == "Warning" else "Low")
    urgency_val = SCORE_MAP[urgency_label]

    scored = []
    for rec in raw_recs:
        imp = rec.get("impact", "Medium").title()
        feas = rec.get("feasibility", "Medium").title()
        cost = rec.get("cost_efficiency", "Medium").title()

        imp_val = SCORE_MAP.get(imp, 2.0)
        feas_val = SCORE_MAP.get(feas, 2.0)
        cost_val = SCORE_MAP.get(cost, 2.0)

        composite = 0.40 * imp_val + 0.25 * feas_val + 0.20 * urgency_val + 0.15 * cost_val
        item = dict(rec)
        item["impact"] = imp
        item["feasibility"] = feas
        item["urgency"] = urgency_label
        item["cost_efficiency"] = cost
        item["composite_score"] = round(composite, 2)
        scored.append(item)

    scored.sort(key=lambda x: x["composite_score"], reverse=True)
    for idx, item in enumerate(scored, start=1):
        item["rank"] = idx
    return scored


def _get_active_llm_credentials() -> Tuple[str, str]:
    provider = st.session_state.get("llm_provider", Config.LLM_PROVIDER)
    if provider == "openai":
        key = st.session_state.get("openai_api_key", "") or Config.OPENAI_API_KEY or os.getenv("OPENAI_API_KEY", "")
    else:
        key = st.session_state.get("gemini_api_key", "") or Config.GEMINI_API_KEY or os.getenv("GEMINI_API_KEY", "")
    return provider, key.strip()


def _call_llm(prompt: str) -> Dict[str, Any] | None:
    provider, api_key = _get_active_llm_credentials()
    if not api_key:
        return None

    try:
        if provider == "openai":
            resp = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": Config.OPENAI_MODEL,
                    "temperature": 0.3,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": "You are UrbanTwin AI, an expert smart-city decision-support analyst. Return valid JSON only."},
                        {"role": "user", "content": prompt},
                    ],
                },
                timeout=25,
            )
            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"]
            data = json.loads(text)
            data["source"] = f"OpenAI ({Config.OPENAI_MODEL})"
            return data
        else:
            from google import genai
            client = genai.Client(api_key=api_key)
            resp = client.models.generate_content(
                model=Config.GEMINI_MODEL,
                contents=prompt,
            )
            text = (resp.text or "").strip()
            if text.startswith("```"):
                text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
            data = json.loads(text)
            data["source"] = f"Gemini ({Config.GEMINI_MODEL})"
            return data
    except Exception:
        return None


def _rule_based_recommendations(
    sector: str,
    b_res: Dict[str, Any],
    s_res: Dict[str, Any],
    deltas: Dict[str, Any],
) -> Dict[str, Any]:
    """Deterministic, high-quality domain-aware recommendations when LLM API is unavailable."""
    sev = s_res.get("severity", "Normal")

    if sector == "traffic":
        ci = s_res.get("congestion_index", 0)
        tt = s_res.get("avg_travel_time_min", 0)
        summary = (
            f"Under the simulated traffic scenario, the Corridor Congestion Index reached {ci:.1f}% "
            f"({sev} status) with an average travel time of {tt:.1f} minutes. "
            f"When the Volume-to-Capacity (V/C) ratio approaches or exceeds 0.85, the BPR delay curve "
            f"causes travel delays and vehicle emissions to rise sharply."
        )
        consequences = (
            "Sustained high congestion increases commuter delays, fuel wastage, and roadside NO₂/PM2.5 emissions, "
            "while raising emergency response times along arterial corridors."
        )
        raw = [
            {
                "title": "Adaptive AI Traffic Signal Timing",
                "description": "Extend green-phase splits dynamically on congested arterial approaches during AM/PM peaks.",
                "impact": "High" if ci >= 60 else "Medium",
                "feasibility": "High",
                "cost_efficiency": "High",
                "timeline": "1–3 months",
                "rationale": "Maximizes existing intersection throughput without costly road widening.",
            },
            {
                "title": "High-Frequency Bus Rapid Transit & Shuttle Expansion",
                "description": "Increase peak-hour public transit frequency and feeder shuttles to shift 10–15% of private car trips.",
                "impact": "High",
                "feasibility": "Medium",
                "cost_efficiency": "Medium",
                "timeline": "6–12 months",
                "rationale": "Directly lowers effective vehicle volume (V), shifting the corridor down the steep BPR curve.",
            },
            {
                "title": "Peak-Hour Dynamic Congestion Pricing / Freight Windows",
                "description": "Restrict heavy freight deliveries to off-peak night hours and introduce peak corridor pricing.",
                "impact": "Medium",
                "feasibility": "Medium",
                "cost_efficiency": "High",
                "timeline": "3–6 months",
                "rationale": "Smooths the peak-hour multiplier and reduces stop-go heavy diesel traffic.",
            },
            {
                "title": "Corridor Incident Clearance & Smart Re-routing Signs",
                "description": "Deploy variable message signs and rapid tow teams to prevent minor stalls from causing gridlock.",
                "impact": "Medium",
                "feasibility": "High",
                "cost_efficiency": "High",
                "timeline": "1–4 months",
                "rationale": "Preserves effective road capacity during high-utilization hours.",
            },
        ]

    elif sector == "water":
        wsi = s_res.get("water_stress_index", 0)
        shortage = s_res.get("shortage_severity_pct", 0)
        summary = (
            f"The hydrological simulation projects a Water Stress Index (WSI) of {wsi:.2f} ({sev}) "
            f"with an estimated demand shortage of {shortage:.1f}% and {s_res.get('rationing_days', 0):.0f} days of reserve buffer."
        )
        consequences = (
            "If reservoir inflows stay depressed, municipal pressure drops and intermittent rationing will affect "
            "vulnerable outer zones while increasing groundwater extraction energy costs."
        )
        raw = [
            {
                "title": "Active Non-Revenue Water (NRW) Leak Repair Program",
                "description": f"Prioritize acoustic leak detection in high-loss mains to recover part of the {s_res.get('leakage_loss_ml', 0):.1f} ML/day currently lost.",
                "impact": "High",
                "feasibility": "Medium",
                "cost_efficiency": "High",
                "timeline": "3–9 months",
                "rationale": "Every 5% reduction in leakage immediately lowers gross withdrawal demand without new supply.",
            },
            {
                "title": "Mandatory Urban Rainwater Harvesting & Recharge Wells",
                "description": "Capture rooftop and storm runoff across institutional and residential complexes to boost aquifer recharge.",
                "impact": "High" if wsi >= 0.5 else "Medium",
                "feasibility": "High",
                "cost_efficiency": "Medium",
                "timeline": "6–12 months",
                "rationale": "Improves effective catchment runoff capture during seasonal rainfall events.",
            },
            {
                "title": "Tiered Smart-Meter Pricing & Industrial Greywater Reuse",
                "description": "Supply treated wastewater for cooling towers, landscaping, and industrial washing.",
                "impact": "High",
                "feasibility": "Medium",
                "cost_efficiency": "Medium",
                "timeline": "6–18 months",
                "rationale": "Cuts per-capita potable water demand by 15–25% during dry months.",
            },
            {
                "title": "Pressure Zone Management & Early Rationing Alerts",
                "description": "Balance night-time pressure valves to curb burst frequency and notify wards ahead of shortages.",
                "impact": "Medium",
                "feasibility": "High",
                "cost_efficiency": "High",
                "timeline": "1–3 months",
                "rationale": "Extends reservoir depletion horizon while safeguarding essential domestic supply.",
            },
        ]

    elif sector == "waste":
        ori = s_res.get("overflow_risk_index", 0)
        ces = s_res.get("collection_efficiency_score", 0)
        summary = (
            f"Simulated waste operations yield a Collection Efficiency Score of {ces:.1f}% and an Overflow Risk Index "
            f"of {ori:.2f} ({sev}), with {s_res.get('daily_uncollected_tonnes', 0):.1f} tonnes/day remaining uncollected."
        )
        consequences = (
            "Uncollected organic waste creates localized sanitation hazards, leachate runoff, and stormwater blockages, "
            "while low recycling accelerates landfill saturation."
        )
        raw = [
            {
                "title": "IoT Smart-Bin Fill Monitoring & Dynamic Route Optimization",
                "description": "Schedule pickup trucks based on real-time bin fullness rather than static routes to raise collection efficiency.",
                "impact": "High",
                "feasibility": "High",
                "cost_efficiency": "High",
                "timeline": "2–6 months",
                "rationale": "Prevents street bin overflows and cuts collection fuel use by up to 20–30%.",
            },
            {
                "title": "Source-Separated Organics Composting & Bio-Methanation",
                "description": "Divert wet organic waste from landfills to decentralized ward-level composting and biogas plants.",
                "impact": "High",
                "feasibility": "Medium",
                "cost_efficiency": "Medium",
                "timeline": "6–12 months",
                "rationale": "Extends remaining landfill life significantly and lowers methane emissions.",
            },
            {
                "title": "Expand Material Recovery Facilities (MRFs) & Door-to-Door Segregation",
                "description": "Increase recycling diversion above 40% via ward-level dry waste sorting incentives.",
                "impact": "High" if ori >= 0.55 else "Medium",
                "feasibility": "Medium",
                "cost_efficiency": "Medium",
                "timeline": "4–10 months",
                "rationale": "Reduces net daily landfill tonnage directly.",
            },
            {
                "title": "Increase Pickup Frequency in High-Density Commercial Wards",
                "description": "Move critical hotspots to daily (7x/week) collection with compactors.",
                "impact": "Medium",
                "feasibility": "High",
                "cost_efficiency": "Medium",
                "timeline": "1–2 months",
                "rationale": "Immediately eliminates visible street-level waste accumulation.",
            },
        ]

    elif sector == "air_quality":
        aqi = s_res.get("estimated_aqi", 0)
        cat = s_res.get("aqi_category", "Moderate")
        summary = (
            f"The air quality model estimates an AQI of {aqi:.0f} ({cat}) with PM2.5 around {s_res.get('pm25', 0):.1f} µg/m³, "
            f"placing approximately {s_res.get('affected_population', 0):,} residents in elevated exposure zones."
        )
        consequences = (
            "Prolonged exposure above AQI 150 raises respiratory and cardiovascular risk for children and elderly residents, "
            "especially under low wind dispersion conditions."
        )
        raw = [
            {
                "title": "Low-Emission Zones & Diesel Fleet Electrification",
                "description": "Phase out older diesel commercial vehicles and transition municipal buses to electric fleets.",
                "impact": "High",
                "feasibility": "Medium",
                "cost_efficiency": "Medium",
                "timeline": "6–18 months",
                "rationale": "Cutting diesel share sharply reduces both PM2.5 and NO₂ vehicle emission scores.",
            },
            {
                "title": "Industrial Stack Scrubbers & Continuous Emission Cap",
                "description": "Enforce real-time particulate filtration and temporary output caps during stagnant wind alerts.",
                "impact": "High" if aqi >= 150 else "Medium",
                "feasibility": "Medium",
                "cost_efficiency": "High",
                "timeline": "3–9 months",
                "rationale": "Lowers baseline industrial point-source contribution across the airshed.",
            },
            {
                "title": "Urban Green Buffers & Roadside Miyawaki Canopy Corridors",
                "description": "Expand dense native tree belts along major arterial roads and industrial buffers.",
                "impact": "Medium",
                "feasibility": "High",
                "cost_efficiency": "High",
                "timeline": "6–24 months",
                "rationale": "Increases particulate deposition and mitigates urban heat island effects.",
            },
            {
                "title": "Mechanized Road Sweeping & Construction Dust Suppression",
                "description": "Mandate water misting and covered haulage at construction sites during dry wind periods.",
                "impact": "Medium",
                "feasibility": "High",
                "cost_efficiency": "High",
                "timeline": "1–3 months",
                "rationale": "Quickly reduces coarse PM10 re-suspension near residential neighborhoods.",
            },
        ]

    else:  # energy
        ren = s_res.get("renewable_energy_pct", 0)
        util = s_res.get("peak_load_utilization_pct", 0)
        summary = (
            f"The energy grid simulation shows {util:.1f}% peak capacity utilization ({sev}) with {ren:.1f}% renewable supply "
            f"and {s_res.get('carbon_tonnes_day', 0):.1f} tCO₂/day in fossil generation emissions."
        )
        consequences = (
            "Peak utilization above 90% risks voltage brownouts during heatwaves, while heavy fossil reliance increases "
            "fuel import costs and urban air pollution."
        )
        raw = [
            {
                "title": "Utility-Scale Rooftop Solar + Battery Energy Storage (BESS)",
                "description": "Deploy municipal rooftop solar paired with evening peak-shaving battery banks.",
                "impact": "High",
                "feasibility": "Medium",
                "cost_efficiency": "Medium",
                "timeline": "6–15 months",
                "rationale": "Raises renewable share while directly flattening evening peak load stress.",
            },
            {
                "title": "Smart-Grid Demand Response & Time-of-Use Tariffs",
                "description": "Incentivize commercial HVAC pre-cooling and off-peak EV charging to cut peak load factor.",
                "impact": "High" if util >= 80 else "Medium",
                "feasibility": "High",
                "cost_efficiency": "High",
                "timeline": "2–6 months",
                "rationale": "Reduces peak grid utilization without building new generation plants.",
            },
            {
                "title": "Municipal LED Retrofit & Building Energy Efficiency Code",
                "description": "Upgrade street lighting and public buildings with smart occupancy controls and high-SEER cooling.",
                "impact": "Medium",
                "feasibility": "High",
                "cost_efficiency": "High",
                "timeline": "3–9 months",
                "rationale": "Delivers permanent baseline MWh savings and lowers per-capita consumption.",
            },
            {
                "title": "Substation Transformer Upgrade & Feeder Loss Reduction",
                "description": "Target overloaded feeders to trim transmission and distribution losses below 6%.",
                "impact": "Medium",
                "feasibility": "Medium",
                "cost_efficiency": "Medium",
                "timeline": "6–12 months",
                "rationale": "Recovers wasted generation capacity and improves grid reliability.",
            },
        ]

    ranked = score_and_rank_recommendations(raw, sev)
    for r in ranked:
        r["source"] = "Rule-Based Engine"

    return {
        "summary": summary,
        "consequences": consequences,
        "recommendations": ranked,
        "source": "Rule-Based Engine",
    }


def generate_ai_recommendations(
    sector: str,
    b_params: Dict[str, Any],
    s_params: Dict[str, Any],
    b_res: Dict[str, Any],
    s_res: Dict[str, Any],
    deltas: Dict[str, Any],
) -> Dict[str, Any]:
    """Try LLM API first if configured; otherwise return rich rule-based recommendations."""
    provider, api_key = _get_active_llm_credentials()
    if api_key:
        prompt = f"""
Analyze this UrbanTwin AI smart-city scenario simulation (conceptual model, synthetic data).
Sector: {Config.SECTORS[sector]['label']}
Baseline Parameters: {json.dumps(b_params)}
Simulated Parameters: {json.dumps(s_params)}
Baseline Results: {json.dumps({k: v for k, v in b_res.items() if not isinstance(v, list)})}
Simulated Results: {json.dumps({k: v for k, v in s_res.items() if not isinstance(v, list)})}
Deltas: {json.dumps(deltas)}

Return ONLY valid JSON with keys:
{{
  "summary": "2-3 sentence plain-language interpretation of the simulated results.",
  "consequences": "2-3 sentences explaining risks and cross-sector urban consequences.",
  "recommendations": [
    {{
      "title": "short action title",
      "description": "clear plain-language description",
      "impact": "High|Medium|Low",
      "feasibility": "High|Medium|Low",
      "cost_efficiency": "High|Medium|Low",
      "timeline": "e.g., 3-6 months",
      "rationale": "why this recommendation is useful based on the numbers"
    }}
  ]
}}
Provide exactly 4 recommendations.
"""
        llm_data = _call_llm(prompt)
        if llm_data and isinstance(llm_data.get("recommendations"), list) and llm_data["recommendations"]:
            ranked = score_and_rank_recommendations(llm_data["recommendations"], s_res.get("severity", "Normal"))
            src = llm_data.get("source", provider.upper())
            for r in ranked:
                r["source"] = src
            return {
                "summary": llm_data.get("summary", ""),
                "consequences": llm_data.get("consequences", ""),
                "recommendations": ranked,
                "source": src,
            }

    return _rule_based_recommendations(sector, b_res, s_res, deltas)


def render_recommendation_cards(recs: List[Dict[str, Any]]) -> None:
    for r in recs:
        imp = str(r.get("impact", "Medium")).lower()
        cls = "high" if imp == "high" else ("medium" if imp == "medium" else "low")
        st.markdown(
            f"""
            <div class="ut-rec-card {cls}">
                <div class="ut-rec-header">
                    <span class="ut-rec-title">#{r.get('rank', 1)} · {r.get('title', '')}</span>
                    <span>
                        {severity_pill(f"Impact: {r.get('impact', 'Medium')}")}
                        {severity_pill(f"Feasibility: {r.get('feasibility', 'Medium')}")}
                        <span class="ut-pill ut-pill-info">Score: {float(r.get('composite_score', 2.0)):.2f}/3.00</span>
                        <span class="ut-pill ut-pill-info">{r.get('timeline', '')}</span>
                    </span>
                </div>
                <div style="font-size:0.92rem;color:#1E3A5F;margin-bottom:4px;">{r.get('description', '')}</div>
                <div style="font-size:0.83rem;color:#475569;"><b>Why it helps:</b> {r.get('rationale', '')}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_recommendations_module() -> None:
    render_hero(
        "🤖 AI Recommendation Engine",
        "Multi-criteria ranked policy actions powered by LLM reasoning with intelligent rule-based fallback.",
        "Composite Score = 0.40·Impact + 0.25·Feasibility + 0.20·Urgency + 0.15·Cost",
    )
    render_disclaimer()

    provider, api_key = _get_active_llm_credentials()
    col_status1, col_status2 = st.columns([2, 1])
    with col_status1:
        if api_key:
            st.success(f"LLM Engine Active: **{provider.upper()}** configured via environment/session key.")
        else:
            st.info("LLM API key not configured — running in **Deterministic Rule-Based Fallback Mode** (zero-downtime decision support).")
    with col_status2:
        st.caption("Configure an optional Gemini or OpenAI key in the sidebar under **AI Settings**.")

    sims = get_simulations(limit=30)
    if sims:
        st.subheader("Analyze Recommendations for Any Saved Simulation")
        options = {f"#{s['simulation_id']} · {s['scenario_name']} ({Config.SECTORS[s['sector']]['label']} · {s['severity']})": s for s in sims}
        selected_label = st.selectbox("Select Saved Simulation", list(options.keys()))
        sim = options[selected_label]

        c1, c2, c3 = st.columns(3)
        c1.metric("Sector", Config.SECTORS[sim["sector"]]["label"])
        c2.metric("Scenario Severity", sim["severity"])
        c3.metric("Sector Health Score", f"{sim['city_health_score']:.1f} / 100")

        if sim.get("ai_summary"):
            st.markdown(f"<div class='ut-card'><div class='ut-card-title'>Executive Assessment</div>{sim['ai_summary']}</div>", unsafe_allow_html=True)

        if st.button("Re-Generate Fresh Recommendations", type="primary"):
            out = generate_ai_recommendations(
                sim["sector"],
                sim["baseline_params"],
                sim["simulated_params"],
                sim["baseline_results"],
                sim["simulated_results"],
                sim["deltas"],
            )
            st.caption(f"Source: {out['source']}")
            render_recommendation_cards(out["recommendations"])
        else:
            recs = get_recent_recommendations(limit=50)
            sim_recs = [r for r in recs if r.get("simulation_id") == sim["simulation_id"]]
            if not sim_recs:
                out = generate_ai_recommendations(
                    sim["sector"],
                    sim["baseline_params"],
                    sim["simulated_params"],
                    sim["baseline_results"],
                    sim["simulated_results"],
                    sim["deltas"],
                )
                sim_recs = out["recommendations"]
            render_recommendation_cards(sim_recs)
    else:
        st.info("No saved simulations yet. Showing baseline recommendations across all 5 city sectors, or run a simulation in **AI Scenario Simulator**.")
        from utils.calculations import get_default_params, run_sector_simulation
        sector_choice = st.selectbox(
            "Explore Sector Recommendations",
            list(Config.SECTORS.keys()),
            format_func=lambda k: f"{Config.SECTORS[k]['icon']} {Config.SECTORS[k]['label']}",
        )
        p = get_default_params(sector_choice)
        res = run_sector_simulation(sector_choice, p)
        out = generate_ai_recommendations(sector_choice, p, p, res, res, {})
        st.markdown(f"<div class='ut-card'><div class='ut-card-title'>Baseline Assessment</div>{out['summary']}</div>", unsafe_allow_html=True)
        render_recommendation_cards(out["recommendations"])
