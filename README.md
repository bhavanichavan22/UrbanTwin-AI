# UrbanTwin AI – Smart City Scenario Simulator

An AI-powered smart city simulation and decision-support web application built with **Streamlit**, **Python**, **Plotly**, **Scikit-learn**, **Pandas**, **NumPy**, **ReportLab**, and **SQLite**.

UrbanTwin AI helps city administrators, urban planners, researchers, and students model interconnected urban challenges across five sectors, run What-If scenarios, forecast synthetic telemetry trends, receive prioritized AI recommendations, and export formatted PDF and CSV reports.

## Urban Sectors Covered

1. **Traffic Management** – Bureau of Public Roads (BPR) volume-delay model, signal timing, public transit mode share, peak-hour vs normal comparisons, and 24-hour congestion profiles.
2. **Water Resource Management** – Hydrological Water Stress Index (WSI), Non-Revenue Water (NRW) leakage, rainfall replenishment, rationing horizon, and multi-day reservoir storage trajectories.
3. **Waste Management** – Daily waste generation, collection efficiency, recycling diversion, smart-bin zone utilization, Overflow Risk Index (ORI), and landfill lifespan projections.
4. **Air Quality Monitoring** – Composite CPCB/WHO AQI estimation, PM2.5, PM10, CO₂, and NO₂ indicators, wind dispersion, urban green cover absorption, and population health risk.
5. **Energy Management** – Electricity demand vs grid capacity, renewable energy mix, peak load stress, carbon emissions (`tCO₂/day`), and 24-hour supply-demand profiles.

## Core Modules

- `modules/dashboard.py` — Unified Smart City Command Dashboard with City Health Score, 5-sector radar, active alerts, and Scikit-learn RandomForest 14-day forecasting.
- `modules/simulator.py` — AI Scenario Simulator (What-If Engine) with preset shocks (`+30% vehicle density`, `-40% rainfall`, `+25% waste`, `+20% renewables`, `+35% industrial pollution`), sensitivity sweeps, and SQLite persistence.
- `modules/recommendations.py` — Multi-criteria AI Recommendation Engine (`Impact`, `Feasibility`, `Urgency`, `Cost Efficiency`) supporting Google Gemini / OpenAI APIs with an automatic Rule-Based Fallback Engine.
- `modules/reports.py` — Simulation history, multi-scenario side-by-side comparison, sector-wise analytics, ReportLab PDF generation, and CSV export.
- `modules/alerts.py` — Threshold-based alerting across all 5 sectors plus Scikit-learn `IsolationForest` anomaly scanning.

## Installation & Execution

1. **Navigate to the project directory**:
   ```powershell
   cd "C:\Users\Bhavani C\.gemini\antigravity\scratch\UrbanTwin_AI_Streamlit"
   ```

2. **Install dependencies** (if not already installed):
   ```powershell
   pip install -r requirements.txt
   ```

3. **Optional LLM Configuration**:
   Copy `.env.example` to `.env` and add a `GEMINI_API_KEY` or `OPENAI_API_KEY`.
   *(If omitted, UrbanTwin AI automatically uses its built-in deterministic Rule-Based AI Fallback Engine.)*

4. **Run the Streamlit application**:
   ```powershell
   streamlit run app.py
   ```

5. **Run automated tests**:
   ```powershell
   pytest tests/ -v
   ```

## Scope & Data Disclaimer

All simulations use conceptual mathematical models and synthetic city telemetry (`data/sample_data.csv`) for educational and scenario-planning exploration. Outputs represent indicative simulated estimates rather than live IoT sensor measurements.
