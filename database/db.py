"""
UrbanTwin AI – SQLite Database Layer
Handles schema creation, validation, seeding synthetic city telemetry,
user accounts (bcrypt-hashed), simulation history, alerts, recommendations, and reports.
"""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Dict, List, Optional

import bcrypt
import pandas as pd

from config import Config


@contextmanager
def get_connection():
    """Yield a validated SQLite connection with foreign keys enabled."""
    Config.ensure_dirs()
    conn = sqlite3.connect(str(Config.DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create all tables, indexes, default user, and seed sample telemetry & baseline alerts."""
    with get_connection() as conn:
        cur = conn.cursor()

        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                name TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'planner',
                created_at TEXT NOT NULL,
                last_login TEXT
            );
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS city_metrics (
                metric_id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT UNIQUE NOT NULL,
                data_type TEXT NOT NULL DEFAULT 'Synthetic Telemetry',
                traffic_volume_vph INTEGER,
                road_capacity_vph INTEGER,
                congestion_index REAL,
                avg_speed_kmh REAL,
                rainfall_mm REAL,
                reservoir_level_pct REAL,
                water_demand_mld REAL,
                water_supply_mld REAL,
                waste_generated_tpd REAL,
                waste_collection_eff_pct REAL,
                recycling_rate_pct REAL,
                aqi INTEGER,
                pm25_ugm3 REAL,
                pm10_ugm3 REAL,
                co2_ppm REAL,
                wind_speed_kmh REAL,
                energy_demand_mwh REAL,
                renewable_energy_pct REAL,
                peak_load_mw REAL
            );
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS simulations (
                simulation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                scenario_name TEXT NOT NULL,
                sector TEXT NOT NULL,
                description TEXT DEFAULT '',
                baseline_params_json TEXT NOT NULL,
                simulated_params_json TEXT NOT NULL,
                baseline_results_json TEXT NOT NULL,
                simulated_results_json TEXT NOT NULL,
                deltas_json TEXT NOT NULL,
                severity TEXT NOT NULL,
                city_health_score REAL NOT NULL,
                ai_summary TEXT DEFAULT '',
                consequences TEXT DEFAULT '',
                is_synthetic INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL
            );
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS recommendations (
                rec_id INTEGER PRIMARY KEY AUTOINCREMENT,
                simulation_id INTEGER,
                sector TEXT NOT NULL,
                rank INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                impact TEXT NOT NULL,
                feasibility TEXT NOT NULL,
                urgency TEXT NOT NULL,
                cost_efficiency TEXT NOT NULL,
                composite_score REAL NOT NULL,
                timeline TEXT NOT NULL,
                rationale TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'Rule-Based Engine',
                created_at TEXT NOT NULL,
                FOREIGN KEY (simulation_id) REFERENCES simulations(simulation_id) ON DELETE CASCADE
            );
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS alerts (
                alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
                simulation_id INTEGER,
                sector TEXT NOT NULL,
                severity TEXT NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                metric_name TEXT NOT NULL,
                metric_value REAL NOT NULL,
                threshold REAL NOT NULL,
                is_acknowledged INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (simulation_id) REFERENCES simulations(simulation_id) ON DELETE SET NULL
            );
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS reports (
                report_id INTEGER PRIMARY KEY AUTOINCREMENT,
                simulation_id INTEGER,
                report_type TEXT NOT NULL,
                file_name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (simulation_id) REFERENCES simulations(simulation_id) ON DELETE SET NULL
            );
        """)

        cur.execute("CREATE INDEX IF NOT EXISTS idx_sim_sector ON simulations(sector);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_sim_created ON simulations(created_at);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_alerts_sev ON alerts(severity, is_acknowledged);")

        # Default demo accounts (only created if users table is empty)
        user_count = cur.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if user_count == 0:
            now = datetime.now().isoformat(timespec="seconds")
            for email, pw, name, role in [
                ("admin@urbantwin.ai", "Admin@2026", "City Administrator", "admin"),
                ("planner@urbantwin.ai", "Planner@2026", "Urban Planner", "planner"),
            ]:
                pw_hash = bcrypt.hashpw(pw.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
                cur.execute(
                    "INSERT INTO users (email, password_hash, name, role, created_at) VALUES (?, ?, ?, ?, ?)",
                    (email, pw_hash, name, role, now),
                )

        # Seed city_metrics from sample_data.csv if empty
        metric_count = cur.execute("SELECT COUNT(*) FROM city_metrics").fetchone()[0]
        if metric_count == 0 and Config.SAMPLE_DATA_PATH.exists():
            df = pd.read_csv(Config.SAMPLE_DATA_PATH)
            df.to_sql("city_metrics", conn, if_exists="append", index=False)

        # Seed initial baseline alerts if alerts table is empty
        alert_count = cur.execute("SELECT COUNT(*) FROM alerts").fetchone()[0]
        if alert_count == 0:
            now = datetime.now().isoformat(timespec="seconds")
            seed_alerts = [
                ("traffic", "WARNING", "Peak Corridor Congestion Rising",
                 "Synthetic telemetry shows arterial congestion reaching 78.4% during evening peak hours.",
                 "congestion_index", 78.4, 60.0, now),
                ("water", "WARNING", "Seasonal Reservoir Drawdown",
                 "Reservoir reserve is below optimal buffer (41.2%) under below-average rainfall projections.",
                 "reservoir_level_pct", 41.2, 45.0, now),
                ("air_quality", "WARNING", "Elevated Urban Particulate Load",
                 "Simulated AQI reached 142 (Moderate) driven by diesel fleet fraction and low wind speed.",
                 "estimated_aqi", 142.0, 100.0, now),
                ("waste", "INFO", "Smart-Bin Route Optimization Opportunity",
                 "Commercial zone smart bins average 71% utilization; dynamic routing can improve collection efficiency.",
                 "bin_capacity_utilization_pct", 71.0, 70.0, now),
                ("energy", "INFO", "Renewable Integration Target Tracking",
                 "Current renewable mix stands at 26.0%; peak grid load approaches 82% of rated capacity.",
                 "peak_load_utilization_pct", 82.0, 80.0, now),
            ]
            cur.executemany(
                """INSERT INTO alerts
                   (sector, severity, title, message, metric_name, metric_value, threshold, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                seed_alerts,
            )


# ---------------------------------------------------------------------------
# User Authentication Helpers
# ---------------------------------------------------------------------------

def authenticate_user(email: str, password: str) -> Optional[Dict[str, Any]]:
    email_clean = (email or "").strip().lower()
    if not email_clean or not password:
        return None
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email_clean,)).fetchone()
        if not row:
            return None
        if bcrypt.checkpw(password.encode("utf-8"), row["password_hash"].encode("utf-8")):
            now = datetime.now().isoformat(timespec="seconds")
            conn.execute("UPDATE users SET last_login = ? WHERE user_id = ?", (now, row["user_id"]))
            return dict(row)
    return None


def register_user(name: str, email: str, password: str, role: str = "planner") -> Dict[str, Any]:
    name_clean = (name or "").strip()
    email_clean = (email or "").strip().lower()
    if not name_clean or not email_clean or len(password or "") < 6:
        raise ValueError("Name, valid email, and password (min 6 chars) are required.")
    pw_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    now = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        existing = conn.execute("SELECT user_id FROM users WHERE email = ?", (email_clean,)).fetchone()
        if existing:
            raise ValueError("Email address is already registered.")
        cur = conn.execute(
            "INSERT INTO users (email, password_hash, name, role, created_at) VALUES (?, ?, ?, ?, ?)",
            (email_clean, pw_hash, name_clean, role, now),
        )
        return {"user_id": cur.lastrowid, "email": email_clean, "name": name_clean, "role": role}


# ---------------------------------------------------------------------------
# Telemetry & Simulation Persistence
# ---------------------------------------------------------------------------

def load_city_metrics_df() -> pd.DataFrame:
    with get_connection() as conn:
        df = pd.read_sql_query("SELECT * FROM city_metrics ORDER BY date ASC", conn)
    return df


def save_simulation(
    scenario_name: str,
    sector: str,
    baseline_params: Dict[str, Any],
    simulated_params: Dict[str, Any],
    baseline_results: Dict[str, Any],
    simulated_results: Dict[str, Any],
    deltas: Dict[str, Any],
    severity: str,
    city_health_score: float,
    ai_summary: str = "",
    consequences: str = "",
    description: str = "",
    user_id: Optional[int] = None,
) -> int:
    if not scenario_name.strip():
        scenario_name = f"{Config.SECTORS.get(sector, {}).get('label', sector)} Scenario"
    now = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        cur = conn.execute(
            """INSERT INTO simulations (
                user_id, scenario_name, sector, description,
                baseline_params_json, simulated_params_json,
                baseline_results_json, simulated_results_json,
                deltas_json, severity, city_health_score,
                ai_summary, consequences, is_synthetic, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)""",
            (
                user_id,
                scenario_name.strip(),
                sector,
                description.strip(),
                json.dumps(baseline_params),
                json.dumps(simulated_params),
                json.dumps(baseline_results),
                json.dumps(simulated_results),
                json.dumps(deltas),
                severity,
                float(city_health_score),
                ai_summary,
                consequences,
                now,
            ),
        )
        return cur.lastrowid


def save_recommendations(simulation_id: Optional[int], sector: str, recs: List[Dict[str, Any]]) -> None:
    if not recs:
        return
    now = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        for rec in recs:
            conn.execute(
                """INSERT INTO recommendations (
                    simulation_id, sector, rank, title, description,
                    impact, feasibility, urgency, cost_efficiency,
                    composite_score, timeline, rationale, source, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    simulation_id,
                    sector,
                    int(rec.get("rank", 1)),
                    str(rec.get("title", "")),
                    str(rec.get("description", "")),
                    str(rec.get("impact", "Medium")),
                    str(rec.get("feasibility", "Medium")),
                    str(rec.get("urgency", "Medium")),
                    str(rec.get("cost_efficiency", "Medium")),
                    float(rec.get("composite_score", 2.0)),
                    str(rec.get("timeline", "3–6 months")),
                    str(rec.get("rationale", "")),
                    str(rec.get("source", "Rule-Based Engine")),
                    now,
                ),
            )


def get_simulations(sector: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        if sector and sector != "all":
            rows = conn.execute(
                "SELECT * FROM simulations WHERE sector = ? ORDER BY simulation_id DESC LIMIT ?",
                (sector, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM simulations ORDER BY simulation_id DESC LIMIT ?",
                (limit,),
            ).fetchall()
    results = []
    for r in rows:
        d = dict(r)
        for col, target in [
            ("baseline_params_json", "baseline_params"),
            ("simulated_params_json", "simulated_params"),
            ("baseline_results_json", "baseline_results"),
            ("simulated_results_json", "simulated_results"),
            ("deltas_json", "deltas"),
        ]:
            try:
                d[target] = json.loads(d[col])
            except Exception:
                d[target] = {}
        results.append(d)
    return results


def get_simulation_by_id(simulation_id: int) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM simulations WHERE simulation_id = ?", (simulation_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        for col, target in [
            ("baseline_params_json", "baseline_params"),
            ("simulated_params_json", "simulated_params"),
            ("baseline_results_json", "baseline_results"),
            ("simulated_results_json", "simulated_results"),
            ("deltas_json", "deltas"),
        ]:
            try:
                d[target] = json.loads(d[col])
            except Exception:
                d[target] = {}
        rec_rows = conn.execute(
            "SELECT * FROM recommendations WHERE simulation_id = ? ORDER BY rank ASC",
            (simulation_id,),
        ).fetchall()
        d["recommendations"] = [dict(rr) for rr in rec_rows]
        return d


def delete_simulation(simulation_id: int) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM simulations WHERE simulation_id = ?", (simulation_id,))


# ---------------------------------------------------------------------------
# Alerts Persistence
# ---------------------------------------------------------------------------

def create_alert(
    sector: str,
    severity: str,
    title: str,
    message: str,
    metric_name: str,
    metric_value: float,
    threshold: float,
    simulation_id: Optional[int] = None,
) -> int:
    now = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        cur = conn.execute(
            """INSERT INTO alerts
               (simulation_id, sector, severity, title, message, metric_name, metric_value, threshold, is_acknowledged, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?)""",
            (simulation_id, sector, severity, title, message, metric_name, float(metric_value), float(threshold), now),
        )
        return cur.lastrowid


def get_alerts(include_acknowledged: bool = True, sector: Optional[str] = None, severity: Optional[str] = None) -> List[Dict[str, Any]]:
    query = "SELECT * FROM alerts WHERE 1=1"
    params: List[Any] = []
    if not include_acknowledged:
        query += " AND is_acknowledged = 0"
    if sector and sector != "all":
        query += " AND sector = ?"
        params.append(sector)
    if severity and severity != "all":
        query += " AND severity = ?"
        params.append(severity)
    query += " ORDER BY is_acknowledged ASC, alert_id DESC"
    with get_connection() as conn:
        rows = conn.execute(query, tuple(params)).fetchall()
    return [dict(r) for r in rows]


def acknowledge_alert(alert_id: int, acknowledged: bool = True) -> None:
    with get_connection() as conn:
        conn.execute("UPDATE alerts SET is_acknowledged = ? WHERE alert_id = ?", (1 if acknowledged else 0, alert_id))


def log_report(simulation_id: Optional[int], report_type: str, file_name: str) -> None:
    now = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO reports (simulation_id, report_type, file_name, created_at) VALUES (?, ?, ?, ?)",
            (simulation_id, report_type, file_name, now),
        )


def get_recent_recommendations(limit: int = 20) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM recommendations ORDER BY rec_id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]
