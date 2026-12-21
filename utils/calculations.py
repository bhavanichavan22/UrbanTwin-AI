"""
UrbanTwin AI – Core Mathematical Simulation & ML Analytics Engine
Implements conceptual domain models from UrbanTwin AI Report (Chapter 7)
plus Energy Management, Sensitivity Sweeps, Cross-Domain Ripple Analysis,
and Scikit-learn Forecasting / Anomaly Detection.
"""

import math
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score

from config import Config


# ---------------------------------------------------------------------------
# Parameter Defaults & Validation
# ---------------------------------------------------------------------------

def get_default_params(sector: str) -> Dict[str, Any]:
    schema = Config.PARAMETER_SCHEMAS.get(sector, {})
    return {k: v[0] for k, v in schema.items()}


def validate_params(sector: str, params: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Validate parameter values against configured min/max bounds."""
    schema = Config.PARAMETER_SCHEMAS.get(sector)
    if not schema:
        return False, [f"Unknown sector: {sector}"]
    errors: List[str] = []
    for key, (default, min_v, max_v, _, unit, label, _) in schema.items():
        val = params.get(key, default)
        try:
            num = float(val)
        except (TypeError, ValueError):
            errors.append(f"{label} must be numeric.")
            continue
        if num < min_v or num > max_v:
            errors.append(f"{label} ({num} {unit}) must be between {min_v} and {max_v} {unit}.")
    return len(errors) == 0, errors


# ---------------------------------------------------------------------------
# 1. Traffic Management Simulation (BPR Function - Report Sec 7.2)
# ---------------------------------------------------------------------------

def simulate_traffic(params: Dict[str, Any]) -> Dict[str, Any]:
    ALPHA = 0.15
    BETA = 4.0
    BASE_EMISSION = 25.0
    LAMBDA = 1.5

    num_vehicles = float(params.get("num_vehicles", 1500))
    road_capacity = max(float(params.get("road_capacity", 2000)), 1.0)
    t0 = float(params.get("free_flow_time", 10.0))
    s = float(params.get("signal_timing", 60.0))
    peak_mult = float(params.get("peak_hour_multiplier", 1.3))
    num_segments = int(params.get("num_segments", 5))
    pt_pct = float(params.get("public_transit_pct", 20.0))

    # Transit shift reduces private vehicle load relative to 20% baseline
    transit_modifier = max(0.45, 1.0 - max(pt_pct - 20.0, -20.0) * 0.005)
    v_eff = num_vehicles * peak_mult * transit_modifier

    # Signal green-time ratio: benchmark 60s -> 1.0 scaling around base cycle
    # Report formula uses C_eff = C * (s / (s + r)) with r=60s reference red phase
    r = 60.0
    signal_ratio = s / (s + r)
    # Normalize relative to 50% green split so default 60s preserves benchmark C
    c_eff = max(road_capacity * (signal_ratio / 0.5), 100.0)

    vc_ratio = v_eff / c_eff
    t_segment = t0 * (1.0 + ALPHA * (vc_ratio ** BETA))
    total_travel_time = t_segment * num_segments
    free_flow_total = t0 * num_segments
    total_delay = max(0.0, total_travel_time - free_flow_total)
    congestion_index = min(vc_ratio * 100.0, 100.0)
    avg_speed = max(5.0, 60.0 * (free_flow_total / max(total_travel_time, 0.01)))
    emission_factor = min(BASE_EMISSION * (1.0 + LAMBDA * max(vc_ratio - 0.5, 0.0)), 100.0)

    # 24-hour diurnal load factors (AM peak ~8-9, PM peak ~17-19)
    hourly_factors = [
        0.25, 0.18, 0.15, 0.16, 0.24, 0.45,
        0.72, 0.94, 1.08, 0.92, 0.78, 0.75,
        0.80, 0.79, 0.76, 0.84, 0.98, 1.12,
        1.05, 0.86, 0.68, 0.52, 0.40, 0.30,
    ]
    hourly_congestion = [round(min((num_vehicles * transit_modifier * f / c_eff) * 100.0, 100.0), 1) for f in hourly_factors]
    hourly_travel_time = [
        round(t0 * (1.0 + ALPHA * ((num_vehicles * transit_modifier * f / c_eff) ** BETA)) * num_segments, 2)
        for f in hourly_factors
    ]

    if congestion_index >= 85.0:
        severity = "Critical"
    elif congestion_index >= 60.0:
        severity = "Warning"
    else:
        severity = "Normal"

    health_score = max(0.0, min(100.0, 100.0 - congestion_index * 0.85))

    return {
        "vc_ratio": round(vc_ratio, 3),
        "congestion_index": round(congestion_index, 1),
        "avg_travel_time_min": round(total_travel_time, 2),
        "free_flow_time_min": round(free_flow_total, 2),
        "total_delay_min": round(total_delay, 2),
        "avg_speed_kmh": round(avg_speed, 1),
        "emission_factor": round(emission_factor, 1),
        "effective_capacity_vph": round(c_eff, 0),
        "effective_volume_vph": round(v_eff, 0),
        "hourly_congestion": hourly_congestion,
        "hourly_travel_time": hourly_travel_time,
        "severity": severity,
        "sector_health_score": round(health_score, 1),
    }


# ---------------------------------------------------------------------------
# 2. Water Resource Management Simulation (WSI - Report Sec 7.3)
# ---------------------------------------------------------------------------

def simulate_water(params: Dict[str, Any]) -> Dict[str, Any]:
    p = float(params.get("population", 500000))
    dc = float(params.get("daily_demand_per_capita", 150.0))
    r_ml = float(params.get("reservoir_capacity", 120.0))
    r0_pct = float(params.get("reservoir_level_pct", 55.0))
    rf = float(params.get("annual_rainfall_mm", 750.0))
    area = float(params.get("catchment_area_km2", 35.0))
    rho = float(params.get("runoff_coefficient", 0.45))
    nrw = min(float(params.get("non_revenue_water_pct", 22.0)), 95.0)
    t_days = int(params.get("simulation_days", 90))

    r_litres = r_ml * 1_000_000.0
    r0_litres = r_litres * (r0_pct / 100.0)

    d_total = (p * dc) / max(1.0 - nrw / 100.0, 0.05)
    leakage_loss_l = d_total - (p * dc)
    r_daily = (rf * area * 1_000_000.0 * rho) / 365.0

    reservoir_contrib = r0_litres / max(t_days, 1)
    available_supply = reservoir_contrib + r_daily

    wsi = d_total / max(available_supply, 1.0)
    shortage_pct = max(((d_total - available_supply) / max(d_total, 1.0)) * 100.0, 0.0)

    if d_total > r_daily:
        rationing_days = r0_litres / max(d_total - r_daily, 1.0)
    else:
        rationing_days = float(t_days)

    vulnerable_zone_pct = min(shortage_pct * 1.5, 100.0)

    reservoir_series = []
    current_level = r0_litres
    for _ in range(t_days):
        current_level = min(r_litres, max(0.0, current_level + r_daily - min(d_total, current_level + r_daily)))
        reservoir_series.append(round((current_level / max(r_litres, 1.0)) * 100.0, 1))

    end_level_pct = reservoir_series[-1] if reservoir_series else r0_pct

    if wsi >= 0.75 or end_level_pct < 20.0:
        severity = "Critical"
    elif wsi >= 0.50 or end_level_pct < 35.0:
        severity = "Warning"
    else:
        severity = "Normal"

    water_availability_pct = max(0.0, min(100.0, 100.0 - shortage_pct))
    health_score = max(0.0, min(100.0, 100.0 - min(wsi, 1.5) * 45.0 - shortage_pct * 0.4))

    return {
        "water_stress_index": round(wsi, 3),
        "shortage_severity_pct": round(shortage_pct, 1),
        "water_availability_pct": round(water_availability_pct, 1),
        "rationing_days": round(min(rationing_days, 999.0), 1),
        "vulnerable_zone_pct": round(vulnerable_zone_pct, 1),
        "daily_demand_ml": round(d_total / 1_000_000.0, 2),
        "daily_supply_ml": round(available_supply / 1_000_000.0, 2),
        "daily_rainfall_inflow_ml": round(r_daily / 1_000_000.0, 2),
        "leakage_loss_ml": round(leakage_loss_l / 1_000_000.0, 2),
        "end_reservoir_level_pct": round(end_level_pct, 1),
        "reservoir_level_series": reservoir_series,
        "severity": severity,
        "sector_health_score": round(health_score, 1),
    }


# ---------------------------------------------------------------------------
# 3. Waste Management Simulation (ORI & CES - Report Sec 7.4)
# ---------------------------------------------------------------------------

def simulate_waste(params: Dict[str, Any]) -> Dict[str, Any]:
    p = float(params.get("population", 300000))
    wg = float(params.get("waste_generation_rate", 0.75))
    freq = float(params.get("collection_frequency", 5))
    eta = float(params.get("collection_efficiency_pct", 85.0))
    l_cap = max(float(params.get("landfill_capacity_tonnes", 25000.0)), 1.0)
    l0_pct = float(params.get("landfill_utilisation_pct", 58.0))
    r_pct = float(params.get("recycling_rate_pct", 28.0))
    bin_util = float(params.get("bin_capacity_utilization_pct", 62.0))
    t_days = int(params.get("simulation_days", 90))

    w_daily = (p * wg) / 1000.0
    w_collected = w_daily * (freq / 7.0) * (eta / 100.0)
    w_recycled = w_collected * (r_pct / 100.0)
    w_landfill = w_collected - w_recycled
    w_uncollected = max(0.0, w_daily - w_collected)

    l_current = l_cap * (l0_pct / 100.0)
    l_remaining = max(0.0, l_cap - l_current)
    ld = (l_remaining / w_landfill) if w_landfill > 0 else 9999.0

    ori = max(0.0, min(1.0, 1.0 - (ld / max(t_days, 1))))
    ces = (w_collected / max(w_daily, 0.001)) * 100.0
    projected_bin_util = min(100.0, bin_util * (100.0 / max(ces, 30.0)) * 0.85)

    landfill_series = []
    public_accum_series = []
    cur_l = l_current
    total_uncollected = 0.0
    for _ in range(t_days):
        cur_l = min(l_cap, cur_l + w_landfill)
        landfill_series.append(round((cur_l / l_cap) * 100.0, 1))
        total_uncollected += w_uncollected
        public_accum_series.append(round(total_uncollected, 1))

    if ori >= 0.75 or ces < 60.0:
        severity = "Critical"
    elif ori >= 0.55 or ces < 80.0:
        severity = "Warning"
    else:
        severity = "Normal"

    health_score = max(0.0, min(100.0, ces * 0.55 + (1.0 - ori) * 30.0 + r_pct * 0.25))

    return {
        "daily_generation_tonnes": round(w_daily, 2),
        "daily_collected_tonnes": round(w_collected, 2),
        "daily_recycled_tonnes": round(w_recycled, 2),
        "daily_to_landfill_tonnes": round(w_landfill, 2),
        "daily_uncollected_tonnes": round(w_uncollected, 2),
        "overflow_risk_index": round(ori, 3),
        "collection_efficiency_score": round(ces, 1),
        "recycling_rate_pct": round(r_pct, 1),
        "landfill_days_remaining": round(min(ld, 9999.0), 1),
        "projected_bin_utilization_pct": round(projected_bin_util, 1),
        "landfill_fill_series": landfill_series,
        "public_accumulation_series": public_accum_series,
        "severity": severity,
        "sector_health_score": round(health_score, 1),
    }


# ---------------------------------------------------------------------------
# 4. Air Quality Monitoring Simulation (CPCB/WHO AQI - Report Sec 7.5)
# ---------------------------------------------------------------------------

def classify_aqi_category(aqi: float) -> str:
    if aqi <= 50:
        return "Good"
    if aqi <= 100:
        return "Satisfactory"
    if aqi <= 200:
        return "Moderate"
    if aqi <= 300:
        return "Poor"
    if aqi <= 400:
        return "Very Poor"
    return "Severe"


def simulate_air_quality(params: Dict[str, Any]) -> Dict[str, Any]:
    EV = 0.0005
    EI = 2.5
    RHO_MAX = 50000.0

    v = float(params.get("vehicle_count", 180000))
    ie = float(params.get("industrial_emission_factor", 42.0))
    w = float(params.get("wind_speed_kmh", 12.0))
    rho_p = float(params.get("population_density", 6500.0))
    fd = float(params.get("diesel_fraction_pct", 30.0))
    gci = float(params.get("green_cover_index", 24.0))
    az = max(float(params.get("zone_area_km2", 45.0)), 1.0)

    pop = rho_p * az
    ves = (v * (1.0 + 0.5 * fd / 100.0) / az) * EV * 55.0
    iec = ie * EI
    wdf = 1.0 / (1.0 + 0.05 * w)
    gca = max(0.35, 1.0 - 0.2 * math.log(1.0 + gci / 20.0))

    aqi = min((ves + iec) * wdf * gca, 500.0)
    category = classify_aqi_category(aqi)
    hri = min((aqi / 500.0) * (rho_p / RHO_MAX), 1.0)
    affected_pop = pop * min((aqi - 100.0) / 400.0, 1.0) if aqi > 100.0 else 0.0

    # Derived pollutant indicators (conceptual scaling from AQI & diesel fraction)
    pm25 = round(max(6.0, aqi * 0.42 * (1.0 + 0.15 * fd / 100.0)), 1)
    pm10 = round(max(14.0, pm25 * 1.68), 1)
    no2 = round(max(10.0, (ves * 0.9 + iec * 0.35) * wdf), 1)
    co2_ppm = round(400.0 + aqi * 0.32, 1)

    hourly_emission_load = [
        0.35, 0.28, 0.25, 0.26, 0.34, 0.52,
        0.78, 1.02, 1.15, 0.98, 0.85, 0.80,
        0.82, 0.80, 0.79, 0.86, 1.00, 1.18,
        1.14, 0.96, 0.78, 0.62, 0.48, 0.40,
    ]
    hourly_aqi = []
    for hl in hourly_emission_load:
        h_ves = (v * hl * (1.0 + 0.5 * fd / 100.0) / az) * EV * 55.0
        hourly_aqi.append(round(min((h_ves + iec) * wdf * gca, 500.0), 1))

    if aqi > 200.0:
        severity = "Critical"
    elif aqi > 100.0:
        severity = "Warning"
    else:
        severity = "Normal"

    health_score = max(0.0, min(100.0, 100.0 - (aqi / 350.0) * 100.0))

    return {
        "estimated_aqi": round(aqi, 1),
        "aqi_category": category,
        "pm25": pm25,
        "pm10": pm10,
        "no2": no2,
        "co2_ppm": co2_ppm,
        "health_risk_index": round(hri, 3),
        "affected_population": int(round(affected_pop)),
        "vehicle_emission_score": round(ves, 2),
        "industrial_contribution": round(iec, 2),
        "wind_dispersion_factor": round(wdf, 3),
        "green_cover_absorption": round(gca, 3),
        "hourly_aqi_profile": hourly_aqi,
        "severity": severity,
        "sector_health_score": round(health_score, 1),
    }


# ---------------------------------------------------------------------------
# 5. Energy Management Simulation
# ---------------------------------------------------------------------------

def simulate_energy(params: Dict[str, Any]) -> Dict[str, Any]:
    pop = max(float(params.get("population", 500000)), 1.0)
    base_demand = float(params.get("electricity_demand_mwh", 2400.0))
    ren_pct = float(params.get("renewable_energy_pct", 26.0))
    grid_cap = max(float(params.get("grid_capacity_mwh", 2800.0)), 1.0)
    peak_factor = float(params.get("peak_demand_factor", 1.25))
    loss_pct = float(params.get("grid_loss_pct", 9.0))
    eff_pct = float(params.get("efficiency_measures_pct", 20.0))

    # Efficiency reduces effective demand relative to a 20% baseline program
    eff_modifier = max(0.60, 1.0 - max(eff_pct - 20.0, -20.0) * 0.004)
    effective_demand = base_demand * eff_modifier
    gross_required = effective_demand / max(1.0 - loss_pct / 100.0, 0.5)

    renewable_mwh = effective_demand * (ren_pct / 100.0)
    fossil_mwh = max(0.0, effective_demand - renewable_mwh)
    fossil_share_pct = 100.0 - ren_pct

    peak_demand_mwh = gross_required * peak_factor
    peak_load_util_pct = (peak_demand_mwh / grid_cap) * 100.0
    shortage_mwh = max(0.0, gross_required - grid_cap)
    shortage_pct = (shortage_mwh / max(gross_required, 1.0)) * 100.0
    reserve_margin_pct = ((grid_cap - gross_required) / grid_cap) * 100.0

    per_capita_kwh = (effective_demand * 1000.0) / pop
    carbon_tonnes_day = fossil_mwh * 0.82  # tCO2/MWh for thermal mix

    # 24-hour demand vs solar/wind renewable generation curve (MW)
    avg_mw = gross_required / 24.0
    hourly_demand_factors = [
        0.72, 0.66, 0.63, 0.62, 0.66, 0.76,
        0.92, 1.06, 1.16, 1.18, 1.15, 1.12,
        1.10, 1.12, 1.14, 1.16, 1.22, peak_factor,
        peak_factor * 0.98, 1.18, 1.08, 0.96, 0.85, 0.78,
    ]
    hourly_ren_factors = [
        0.35, 0.32, 0.30, 0.30, 0.32, 0.42,
        0.65, 0.95, 1.25, 1.48, 1.65, 1.75,
        1.78, 1.72, 1.58, 1.38, 1.10, 0.75,
        0.52, 0.42, 0.38, 0.36, 0.35, 0.35,
    ]
    ren_avg_mw = renewable_mwh / 24.0
    hourly_demand_mw = [round(avg_mw * f, 1) for f in hourly_demand_factors]
    hourly_renewable_mw = [round(ren_avg_mw * f, 1) for f in hourly_ren_factors]

    if shortage_pct > 5.0 or peak_load_util_pct >= 95.0:
        severity = "Critical"
    elif peak_load_util_pct >= 80.0 or ren_pct < 20.0:
        severity = "Warning"
    else:
        severity = "Normal"

    health_score = max(
        0.0,
        min(
            100.0,
            (100.0 - max(0.0, peak_load_util_pct - 55.0) * 1.1) * 0.55
            + ren_pct * 0.45
            - shortage_pct * 1.5,
        ),
    )

    return {
        "effective_demand_mwh": round(effective_demand, 1),
        "gross_required_mwh": round(gross_required, 1),
        "grid_capacity_mwh": round(grid_cap, 1),
        "renewable_energy_pct": round(ren_pct, 1),
        "renewable_mwh": round(renewable_mwh, 1),
        "fossil_mwh": round(fossil_mwh, 1),
        "fossil_share_pct": round(fossil_share_pct, 1),
        "peak_load_utilization_pct": round(peak_load_util_pct, 1),
        "reserve_margin_pct": round(reserve_margin_pct, 1),
        "shortage_pct": round(shortage_pct, 1),
        "per_capita_kwh": round(per_capita_kwh, 2),
        "carbon_tonnes_day": round(carbon_tonnes_day, 1),
        "hourly_demand_mw": hourly_demand_mw,
        "hourly_renewable_mw": hourly_renewable_mw,
        "severity": severity,
        "sector_health_score": round(health_score, 1),
    }


SIMULATORS = {
    "traffic": simulate_traffic,
    "water": simulate_water,
    "waste": simulate_waste,
    "air_quality": simulate_air_quality,
    "energy": simulate_energy,
}


def run_sector_simulation(sector: str, params: Dict[str, Any]) -> Dict[str, Any]:
    if sector not in SIMULATORS:
        raise ValueError(f"Unsupported simulation sector: {sector}")
    ok, errs = validate_params(sector, params)
    if not ok:
        raise ValueError(" | ".join(errs))
    return SIMULATORS[sector](params)


def compute_city_health_snapshot(sector_params: Dict[str, Dict[str, Any]] | None = None) -> Dict[str, Any]:
    """Run all 5 sectors to produce an integrated City Health Score and sector KPIs."""
    sector_params = sector_params or {}
    outputs = {}
    scores = []
    for sec in Config.SECTORS:
        p = sector_params.get(sec) or get_default_params(sec)
        res = run_sector_simulation(sec, p)
        outputs[sec] = res
        scores.append(res["sector_health_score"])
    overall = round(float(np.mean(scores)), 1) if scores else 0.0
    return {
        "city_health_score": overall,
        "urban_stress_index": round(100.0 - overall, 1),
        "sectors": outputs,
    }


def run_what_if_scenario(
    sector: str,
    baseline_params: Dict[str, Any],
    simulated_params: Dict[str, Any],
) -> Dict[str, Any]:
    """Run baseline vs simulated configuration, computing numeric deltas and cross-domain ripple effects."""
    baseline_res = run_sector_simulation(sector, baseline_params)
    simulated_res = run_sector_simulation(sector, simulated_params)

    deltas: Dict[str, Dict[str, float]] = {}
    for k, b_val in baseline_res.items():
        s_val = simulated_res.get(k)
        if isinstance(b_val, (int, float)) and isinstance(s_val, (int, float)):
            diff = round(s_val - b_val, 3)
            pct = round((diff / b_val) * 100.0, 2) if abs(b_val) > 1e-9 else 0.0
            deltas[k] = {"baseline": b_val, "simulated": s_val, "diff": diff, "pct_change": pct}

    # Cross-domain ripple summary
    ripples = _estimate_cross_domain_ripples(sector, baseline_params, simulated_params, baseline_res, simulated_res)

    return {
        "sector": sector,
        "baseline_params": baseline_params,
        "simulated_params": simulated_params,
        "baseline_results": baseline_res,
        "simulated_results": simulated_res,
        "deltas": deltas,
        "ripples": ripples,
        "severity": simulated_res["severity"],
        "city_health_score": simulated_res["sector_health_score"],
    }


def _estimate_cross_domain_ripples(
    sector: str,
    b_params: Dict[str, Any],
    s_params: Dict[str, Any],
    b_res: Dict[str, Any],
    s_res: Dict[str, Any],
) -> List[str]:
    """Describe interconnected multi-sector consequences of the simulated change."""
    ripples: List[str] = []
    if sector == "traffic":
        em_diff = s_res["emission_factor"] - b_res["emission_factor"]
        if em_diff > 5:
            ripples.append(f"Air Quality Ripple: +{em_diff:.1f} emission factor increase elevates urban PM2.5 and NO₂ concentrations.")
            ripples.append("Energy Ripple: Prolonged idling and stop-go congestion increase transport fuel/EV charging demand.")
        elif em_diff < -5:
            ripples.append(f"Air Quality Ripple: {em_diff:.1f} drop in vehicle emissions improves roadside AQI and reduces respiratory exposure.")
    elif sector == "water":
        if s_res["water_stress_index"] >= 0.75:
            ripples.append("Energy Ripple: Low reservoir levels may trigger higher groundwater pumping energy demand.")
            ripples.append("Public Health Ripple: Rationing raises sanitation stress and reduces urban green-cover irrigation.")
        elif s_res["shortage_severity_pct"] < b_res["shortage_severity_pct"]:
            ripples.append("Ecosystem Ripple: Improved water balance supports urban green cover cooling and dust suppression.")
    elif sector == "waste":
        if s_res["daily_uncollected_tonnes"] > b_res["daily_uncollected_tonnes"]:
            ripples.append("Air & Water Ripple: Uncollected waste increases methane emissions, odor, and stormwater drain blockages.")
        if s_res["recycling_rate_pct"] > b_res["recycling_rate_pct"]:
            ripples.append("Energy Ripple: Higher material recovery reduces virgin manufacturing energy demand.")
    elif sector == "air_quality":
        if s_res["estimated_aqi"] > 150:
            ripples.append("Mobility & Health Ripple: Elevated AQI increases healthcare load and may require odd-even or transit restrictions.")
        elif s_res["estimated_aqi"] < b_res["estimated_aqi"]:
            ripples.append("Livability Ripple: Cleaner air lowers population health risk index and supports outdoor active mobility.")
    elif sector == "energy":
        co2_diff = s_res["carbon_tonnes_day"] - b_res["carbon_tonnes_day"]
        if co2_diff < -20:
            ripples.append(f"Air Quality Ripple: -{abs(co2_diff):.1f} tCO₂/day reduction from thermal plants lowers urban particulate & SOx load.")
        elif s_res["shortage_pct"] > 0:
            ripples.append("Water & Traffic Ripple: Grid deficits risk traffic signal outages and municipal water pumping disruptions.")
    return ripples


def run_sensitivity_sweep(
    sector: str,
    base_params: Dict[str, Any],
    target_param: str,
    min_val: float,
    max_val: float,
    output_metric: str,
    steps: int = 15,
) -> pd.DataFrame:
    """Vary a single input parameter across [min_val, max_val] and record output response."""
    values = np.linspace(min_val, max_val, steps)
    rows = []
    for val in values:
        p = dict(base_params)
        p[target_param] = float(val) if not isinstance(Config.PARAMETER_SCHEMAS[sector][target_param][0], int) else int(round(val))
        res = SIMULATORS[sector](p)
        rows.append({
            "param_value": round(float(val), 2),
            "metric_value": res.get(output_metric, 0.0),
            "sector_health_score": res.get("sector_health_score", 0.0),
            "severity": res.get("severity", "Normal"),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Scikit-Learn Predictive Forecasting & Anomaly Detection
# ---------------------------------------------------------------------------

def forecast_telemetry_metric(df: pd.DataFrame, target_col: str, horizon_days: int = 14) -> Dict[str, Any]:
    """
    Train a Scikit-learn RandomForestRegressor on synthetic telemetry lag/calendar
    features to forecast the next `horizon_days` and report holdout validation MAE/R².
    """
    work = df.copy()
    work["date_dt"] = pd.to_datetime(work["date"])
    work = work.sort_values("date_dt").reset_index(drop=True)
    work["day_idx"] = np.arange(len(work))
    work["dow"] = work["date_dt"].dt.dayofweek
    work["lag_1"] = work[target_col].shift(1)
    work["lag_7"] = work[target_col].shift(7)
    work["roll_7"] = work[target_col].rolling(7).mean()
    work = work.dropna().reset_index(drop=True)

    feature_cols = ["day_idx", "dow", "lag_1", "lag_7", "roll_7"]
    X = work[feature_cols].values
    y = work[target_col].values

    split = max(int(len(work) * 0.8), 10)
    X_train, X_test = X[:split], X[split:]
    y_train, y_test = y[:split], y[split:]

    model = RandomForestRegressor(n_estimators=120, random_state=42, max_depth=8)
    model.fit(X_train, y_train)
    preds_test = model.predict(X_test)
    mae = float(mean_absolute_error(y_test, preds_test))
    r2 = float(r2_score(y_test, preds_test)) if len(y_test) > 2 else 0.0

    # Refit on full history and roll forward `horizon_days`
    model.fit(X, y)
    history_vals = list(work[target_col].values)
    last_date = work["date_dt"].iloc[-1]
    last_idx = int(work["day_idx"].iloc[-1])

    forecast_rows = []
    for step in range(1, horizon_days + 1):
        f_date = last_date + pd.Timedelta(days=step)
        lag1 = history_vals[-1]
        lag7 = history_vals[-7] if len(history_vals) >= 7 else history_vals[0]
        roll7 = float(np.mean(history_vals[-7:]))
        x_row = np.array([[last_idx + step, f_date.dayofweek, lag1, lag7, roll7]])
        pred = float(model.predict(x_row)[0])
        history_vals.append(pred)
        forecast_rows.append({"date": f_date.strftime("%Y-%m-%d"), "forecast": round(pred, 2)})

    return {
        "history": work[["date", target_col]].tail(45).rename(columns={target_col: "actual"}),
        "forecast": pd.DataFrame(forecast_rows),
        "mae": round(mae, 2),
        "r2": round(r2, 3),
    }


def detect_telemetry_anomalies(df: pd.DataFrame) -> pd.DataFrame:
    """Use Scikit-learn IsolationForest to flag anomalous synthetic city telemetry days."""
    cols = ["congestion_index", "reservoir_level_pct", "waste_collection_eff_pct", "aqi", "energy_demand_mwh"]
    sub = df[cols].dropna()
    iso = IsolationForest(contamination=0.05, random_state=42)
    flags = iso.fit_predict(sub)
    out = df.loc[sub.index].copy()
    out["anomaly"] = flags == -1
    return out[out["anomaly"]].sort_values("date", ascending=False)
