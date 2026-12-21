"""
Automated Unit, Integration, and UI Smoke Tests for UrbanTwin AI
"""

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config import Config
from database.db import (
    acknowledge_alert,
    authenticate_user,
    create_alert,
    delete_simulation,
    get_alerts,
    get_simulation_by_id,
    get_simulations,
    init_db,
    load_city_metrics_df,
    register_user,
    save_recommendations,
    save_simulation,
)
from modules.alerts import evaluate_and_record_alerts
from modules.recommendations import generate_ai_recommendations, score_and_rank_recommendations
from utils.calculations import (
    compute_city_health_snapshot,
    detect_telemetry_anomalies,
    forecast_telemetry_metric,
    get_default_params,
    run_sector_simulation,
    run_sensitivity_sweep,
    run_what_if_scenario,
    validate_params,
)
from utils.helpers import generate_simulation_pdf_bytes, simulation_to_csv_bytes


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    db_file = tmp_path / "test_urbantwin.db"
    monkeypatch.setattr(Config, "DB_PATH", db_file)
    init_db()
    yield db_file


def test_all_sectors_simulate_and_validate():
    for sector in Config.SECTORS:
        params = get_default_params(sector)
        ok, errs = validate_params(sector, params)
        assert ok, f"Default validation failed for {sector}: {errs}"
        res = run_sector_simulation(sector, params)
        assert "severity" in res
        assert 0.0 <= res["sector_health_score"] <= 100.0


def test_traffic_bpr_monotonicity():
    low = get_default_params("traffic")
    low["num_vehicles"] = 500
    high = get_default_params("traffic")
    high["num_vehicles"] = 3000
    r_low = run_sector_simulation("traffic", low)
    r_high = run_sector_simulation("traffic", high)
    assert r_high["congestion_index"] > r_low["congestion_index"]
    assert r_high["avg_travel_time_min"] > r_low["avg_travel_time_min"]


def test_water_drought_increases_stress():
    base = get_default_params("water")
    drought = dict(base)
    drought["annual_rainfall_mm"] = base["annual_rainfall_mm"] * 0.4
    drought["reservoir_level_pct"] = 25.0
    r_base = run_sector_simulation("water", base)
    r_drought = run_sector_simulation("water", drought)
    assert r_drought["water_stress_index"] > r_base["water_stress_index"]


def test_waste_and_air_quality_and_energy():
    w_params = get_default_params("waste")
    w_params["collection_frequency"] = 7
    w_params["collection_efficiency_pct"] = 100.0
    w_res = run_sector_simulation("waste", w_params)
    assert w_res["collection_efficiency_score"] == 100.0

    a_low_wind = get_default_params("air_quality")
    a_low_wind["wind_speed_kmh"] = 2.0
    a_high_wind = get_default_params("air_quality")
    a_high_wind["wind_speed_kmh"] = 40.0
    assert run_sector_simulation("air_quality", a_low_wind)["estimated_aqi"] > run_sector_simulation("air_quality", a_high_wind)["estimated_aqi"]

    e_params = get_default_params("energy")
    e_high_ren = dict(e_params)
    e_high_ren["renewable_energy_pct"] = 60.0
    assert run_sector_simulation("energy", e_high_ren)["carbon_tonnes_day"] < run_sector_simulation("energy", e_params)["carbon_tonnes_day"]


def test_validation_rejects_out_of_range():
    bad = get_default_params("traffic")
    bad["num_vehicles"] = 10
    ok, errs = validate_params("traffic", bad)
    assert not ok
    assert len(errs) >= 1


def test_what_if_sensitivity_and_snapshot():
    snap = compute_city_health_snapshot()
    assert 0.0 <= snap["city_health_score"] <= 100.0
    assert len(snap["sectors"]) == 5

    b = get_default_params("traffic")
    s = dict(b)
    s["num_vehicles"] = int(b["num_vehicles"] * 1.3)
    out = run_what_if_scenario("traffic", b, s)
    assert out["deltas"]["congestion_index"]["diff"] > 0

    sweep = run_sensitivity_sweep("traffic", b, "num_vehicles", 500, 5000, "congestion_index", steps=8)
    assert len(sweep) == 8
    assert sweep["metric_value"].iloc[-1] >= sweep["metric_value"].iloc[0]


def test_ml_forecast_and_anomalies():
    df = load_city_metrics_df()
    assert len(df) == 180
    fc = forecast_telemetry_metric(df, "aqi", horizon_days=7)
    assert len(fc["forecast"]) == 7
    assert fc["mae"] >= 0
    anomalies = detect_telemetry_anomalies(df)
    assert len(anomalies) >= 1


def test_recommendation_scoring_and_fallback():
    b = get_default_params("water")
    s = dict(b)
    s["annual_rainfall_mm"] = 200.0
    out = run_what_if_scenario("water", b, s)
    ai_out = generate_ai_recommendations("water", b, s, out["baseline_results"], out["simulated_results"], out["deltas"])
    recs = ai_out["recommendations"]
    assert len(recs) >= 3
    scores = [r["composite_score"] for r in recs]
    assert scores == sorted(scores, reverse=True)


def test_db_auth_simulation_alerts_and_exports():
    user = authenticate_user("admin@urbantwin.ai", "Admin@2026")
    assert user is not None and user["role"] == "admin"

    new_u = register_user("Test Planner", "test@urbantwin.ai", "Secret@123")
    assert new_u["email"] == "test@urbantwin.ai"

    b = get_default_params("air_quality")
    s = dict(b)
    s["industrial_emission_factor"] = 90.0
    s["wind_speed_kmh"] = 2.0
    out = run_what_if_scenario("air_quality", b, s)
    ai_out = generate_ai_recommendations("air_quality", b, s, out["baseline_results"], out["simulated_results"], out["deltas"])

    sim_id = save_simulation(
        scenario_name="High Pollution Stress",
        sector="air_quality",
        baseline_params=b,
        simulated_params=s,
        baseline_results=out["baseline_results"],
        simulated_results=out["simulated_results"],
        deltas=out["deltas"],
        severity=out["severity"],
        city_health_score=out["city_health_score"],
        ai_summary=ai_out["summary"],
        consequences=ai_out["consequences"],
        user_id=new_u["user_id"],
    )
    save_recommendations(sim_id, "air_quality", ai_out["recommendations"])
    alerts = evaluate_and_record_alerts("air_quality", out["simulated_results"], simulation_id=sim_id)
    assert len(alerts) >= 1

    fetched = get_simulation_by_id(sim_id)
    assert fetched is not None
    assert len(fetched["recommendations"]) >= 3

    pdf_bytes = generate_simulation_pdf_bytes(fetched, fetched["recommendations"])
    assert pdf_bytes.startswith(b"%PDF")
    csv_bytes = simulation_to_csv_bytes(fetched)
    assert b"estimated_aqi" in csv_bytes

    all_alerts = get_alerts(include_acknowledged=False)
    assert len(all_alerts) >= 1
    acknowledge_alert(all_alerts[0]["alert_id"], True)

    delete_simulation(sim_id)
    assert len([x for x in get_simulations() if x["simulation_id"] == sim_id]) == 0
