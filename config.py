"""
UrbanTwin AI – Smart City Scenario Simulator
Central Configuration, Domain Parameter Bounds, Thresholds, and App Metadata.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    APP_NAME = "UrbanTwin AI"
    APP_SUBTITLE = "Smart City Scenario Simulator"
    APP_VERSION = "2.0.0"
    AUTHOR = "Bhavani Nanasaheb Chavan"
    USN = "SCA25MCA010"
    COURSE = "Master of Computer Applications (MCA)"

    # Storage paths
    DATA_DIR = BASE_DIR / "data"
    SAMPLE_DATA_PATH = DATA_DIR / "sample_data.csv"
    DB_PATH = Path(os.getenv("URBANTWIN_DB_PATH", str(DATA_DIR / "urbantwin.db")))
    REPORTS_DIR = DATA_DIR / "reports"

    # LLM configuration (env-based; never hardcoded)
    LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini").lower()
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    # Domain definitions matching Report Chapters 6-7 + Energy Management
    SECTORS = {
        "traffic": {
            "label": "Traffic Management",
            "icon": "🚦",
            "color": "#1E88E5",
            "description": "Bureau of Public Roads (BPR) volume-delay, signal timing, peak-hour load & emissions.",
        },
        "water": {
            "label": "Water Resource Management",
            "icon": "💧",
            "color": "#0D9488",
            "description": "Hydrological Water Stress Index (WSI), reservoir balance, rainfall & NRW leakage.",
        },
        "waste": {
            "label": "Waste Management",
            "icon": "♻️",
            "color": "#10B981",
            "description": "Solid waste generation, collection efficiency, recycling diversion & landfill capacity.",
        },
        "air_quality": {
            "label": "Air Quality Monitoring",
            "icon": "🌫️",
            "color": "#0284C7",
            "description": "Composite CPCB/WHO AQI, PM2.5/PM10/CO2/NO2 estimates, wind dispersion & health risk.",
        },
        "energy": {
            "label": "Energy Management",
            "icon": "⚡",
            "color": "#059669",
            "description": "Grid demand vs capacity, renewable energy mix, peak load stress & carbon footprint.",
        },
    }

    # Parameter schemas: (default, min, max, step, unit, label, help_text)
    PARAMETER_SCHEMAS = {
        "traffic": {
            "num_vehicles": (1500, 100, 10000, 50, "veh/hr", "Vehicle Volume", "Total hourly vehicle volume entering the corridor."),
            "road_capacity": (2000, 500, 10000, 100, "veh/hr", "Road Capacity", "Maximum rated throughput of the road network."),
            "free_flow_time": (10.0, 5.0, 60.0, 1.0, "min", "Free-Flow Travel Time (t₀)", "Baseline travel time per segment under zero congestion."),
            "signal_timing": (60, 20, 180, 5, "sec", "Green Signal Phase (s)", "Green phase duration per signal cycle (effective capacity factor)."),
            "peak_hour_multiplier": (1.3, 1.0, 3.0, 0.05, "×", "Peak-Hour Multiplier", "Demand scaling factor during peak commute hours."),
            "num_segments": (5, 1, 20, 1, "segments", "Road Segments", "Number of homogeneous arterial segments in series."),
            "public_transit_pct": (20.0, 0.0, 80.0, 2.0, "%", "Public Transit Mode Share", "Share of trips served by high-capacity public transit."),
        },
        "water": {
            "population": (500000, 10000, 10000000, 10000, "persons", "Service Population", "Population served by the municipal water zone."),
            "daily_demand_per_capita": (150.0, 50.0, 300.0, 5.0, "L/day", "Per-Capita Demand", "Daily water requirement per resident."),
            "reservoir_capacity": (120.0, 1.0, 10000.0, 10.0, "ML", "Reservoir Capacity", "Total storage capacity in million litres (ML)."),
            "reservoir_level_pct": (55.0, 10.0, 100.0, 1.0, "%", "Current Reservoir Level", "Starting fill percentage of total reservoir storage."),
            "annual_rainfall_mm": (750.0, 0.0, 3000.0, 25.0, "mm/yr", "Annual Rainfall", "Average annual precipitation over the catchment."),
            "catchment_area_km2": (35.0, 1.0, 500.0, 1.0, "km²", "Catchment Area", "Land area draining into the municipal reservoir."),
            "runoff_coefficient": (0.45, 0.1, 0.9, 0.05, "ratio", "Runoff Coefficient (ρ)", "Fraction of rainfall reaching reservoir storage."),
            "non_revenue_water_pct": (22.0, 5.0, 60.0, 1.0, "%", "Non-Revenue Water (Leakage)", "Distribution losses from pipe leaks and unmetered usage."),
            "simulation_days": (90, 30, 365, 15, "days", "Simulation Horizon", "Number of days simulated for reservoir balance."),
        },
        "waste": {
            "population": (300000, 10000, 5000000, 10000, "persons", "Zone Population", "Residents generating municipal solid waste."),
            "waste_generation_rate": (0.75, 0.3, 3.0, 0.05, "kg/day", "Waste Generation Rate", "Daily per-capita solid waste generation."),
            "collection_frequency": (5, 1, 7, 1, "times/wk", "Collection Frequency", "Weekly municipal waste pickup frequency."),
            "collection_efficiency_pct": (85.0, 40.0, 100.0, 1.0, "%", "Collection Efficiency", "Percentage of scheduled waste successfully collected."),
            "landfill_capacity_tonnes": (25000.0, 500.0, 1000000.0, 500.0, "tonnes", "Landfill Capacity", "Total landfill disposal capacity in tonnes."),
            "landfill_utilisation_pct": (58.0, 0.0, 99.0, 1.0, "%", "Current Landfill Fill", "Current percentage of landfill capacity occupied."),
            "recycling_rate_pct": (28.0, 0.0, 80.0, 1.0, "%", "Recycling & Diversion Rate", "Percentage of collected waste diverted from landfill."),
            "bin_capacity_utilization_pct": (62.0, 10.0, 100.0, 2.0, "%", "Avg Smart-Bin Fill Level", "Average current capacity utilization across street bins."),
            "simulation_days": (90, 30, 365, 15, "days", "Simulation Horizon", "Duration of landfill and accumulation projection."),
        },
        "air_quality": {
            "vehicle_count": (180000, 1000, 1000000, 5000, "vehicles", "Active Motor Vehicles", "Total active motor vehicles in the urban airshed."),
            "industrial_emission_factor": (42.0, 0.0, 100.0, 2.0, "index", "Industrial Emission Factor", "Normalized industrial point-source emission intensity (0–100)."),
            "wind_speed_kmh": (12.0, 0.0, 80.0, 1.0, "km/hr", "Average Wind Speed", "Atmospheric dispersion speed (higher wind dilutes pollutants)."),
            "population_density": (6500.0, 100.0, 50000.0, 250.0, "persons/km²", "Population Density", "Used to compute population-weighted health risk index."),
            "diesel_fraction_pct": (30.0, 0.0, 100.0, 2.0, "%", "Diesel Vehicle Share", "Fraction of fleet powered by diesel (elevates PM2.5/NO2)."),
            "green_cover_index": (24.0, 0.0, 100.0, 2.0, "%", "Urban Green Cover", "Tree canopy & vegetated park fraction absorbing particulates."),
            "zone_area_km2": (45.0, 1.0, 500.0, 5.0, "km²", "Monitoring Zone Area", "Geographic area of the simulated urban airshed."),
        },
        "energy": {
            "population": (500000, 10000, 10000000, 10000, "persons", "Service Population", "Urban population connected to the electricity grid."),
            "electricity_demand_mwh": (2400.0, 100.0, 25000.0, 50.0, "MWh/day", "Base Electricity Demand", "Total daily grid demand across residential/commercial/industrial sectors."),
            "renewable_energy_pct": (26.0, 0.0, 100.0, 2.0, "%", "Renewable Energy Share", "Percentage of supply generated from solar, wind, and hydro."),
            "grid_capacity_mwh": (2800.0, 100.0, 30000.0, 50.0, "MWh/day", "Grid Generation Capacity", "Maximum sustainable daily supply capacity."),
            "peak_demand_factor": (1.25, 1.0, 2.0, 0.05, "×", "Peak Load Factor", "Peak-hour demand multiplier relative to average hourly load."),
            "grid_loss_pct": (9.0, 2.0, 30.0, 0.5, "%", "Transmission & Dist. Loss", "Technical and distribution losses across the power grid."),
            "efficiency_measures_pct": (20.0, 0.0, 60.0, 2.0, "%", "Demand-Side Efficiency", "Smart-grid, LED, and building efficiency load reduction program."),
        },
    }

    # Thresholds for alert classification
    THRESHOLDS = {
        "traffic": {"congestion_index": (60.0, 85.0), "vc_ratio": (0.75, 0.95)},
        "water": {"water_stress_index": (0.5, 0.75), "shortage_severity_pct": (10.0, 25.0), "reservoir_level_pct_min": (35.0, 20.0)},
        "waste": {"overflow_risk_index": (0.55, 0.75), "collection_efficiency_min": (80.0, 60.0)},
        "air_quality": {"estimated_aqi": (100.0, 200.0), "pm25": (60.0, 120.0)},
        "energy": {"peak_load_utilization_pct": (80.0, 95.0), "shortage_pct": (2.0, 10.0), "fossil_share_pct": (65.0, 80.0)},
    }

    @classmethod
    def ensure_dirs(cls):
        cls.DATA_DIR.mkdir(parents=True, exist_ok=True)
        cls.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
