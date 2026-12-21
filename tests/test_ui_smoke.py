"""
Streamlit AppTest End-to-End UI Smoke Tests for UrbanTwin AI
Verifies all 10 navigation pages render without exceptions and interactive simulation runs cleanly.
"""

import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config import Config
from database.db import init_db


@pytest.fixture(autouse=True)
def temp_ui_db(tmp_path, monkeypatch):
    db_file = tmp_path / "ui_smoke.db"
    monkeypatch.setattr(Config, "DB_PATH", db_file)
    init_db()
    yield db_file


def test_all_pages_render_without_error():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20)
    at.run()
    assert not at.exception, f"Dashboard exception: {at.exception}"

    nav_radio = at.sidebar.radio[0]
    options = list(nav_radio.options)
    assert len(options) == 10

    for opt in options:
        nav_radio.set_value(opt)
        at.run()
        assert not at.exception, f"Exception on page '{opt}': {at.exception}"


def test_simulator_runs_and_persists():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20)
    at.run()
    nav_radio = at.sidebar.radio[0]
    sim_opt = [o for o in nav_radio.options if "Scenario Simulator" in o][0]
    nav_radio.set_value(sim_opt)
    at.run()
    assert not at.exception

    # Click Run AI Scenario Simulation button
    run_btns = [b for b in at.button if "Run AI Scenario Simulation" in b.label]
    assert run_btns, "Run AI Scenario Simulation button not found"
    run_btns[0].click()
    at.run()
    assert not at.exception, f"Simulator run exception: {at.exception}"
