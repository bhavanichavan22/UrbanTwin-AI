"""
UrbanTwin AI – Smart City Scenario Simulator
Main Streamlit Application Entry Point
"""

import streamlit as st

st.set_page_config(
    page_title="UrbanTwin AI – Smart City Scenario Simulator",
    page_icon="🏙️",
    layout="wide",
    initial_sidebar_state="expanded",
)

from config import Config
from database.db import authenticate_user, get_alerts, init_db, register_user
from modules.air_quality import render_air_quality_module
from modules.alerts import render_alerts_module
from modules.dashboard import render_dashboard_module
from modules.energy import render_energy_module
from modules.recommendations import render_recommendations_module
from modules.reports import render_reports_module
from modules.simulator import render_simulator_module
from modules.traffic import render_traffic_module
from modules.waste import render_waste_module
from modules.water import render_water_module
from utils.calculations import compute_city_health_snapshot
from utils.helpers import load_custom_css

# Initialize SQLite database & load custom CSS
init_db()
load_custom_css()


def _render_sidebar() -> str:
    with st.sidebar:
        st.markdown(
            """
            <div style="padding:10px 6px 14px 6px;border-bottom:1px solid rgba(255,255,255,0.18);margin-bottom:12px;">
                <div style="font-size:1.35rem;font-weight:800;letter-spacing:-0.02em;color:#FFFFFF;">🏙️ UrbanTwin AI</div>
                <div style="font-size:0.78rem;color:#BAE6FD;">Smart City Scenario Simulator</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Live summary pill in sidebar
        snap = compute_city_health_snapshot()
        active_alerts = get_alerts(include_acknowledged=False)
        st.markdown(
            f"""
            <div style="background:rgba(255,255,255,0.10);border:1px solid rgba(255,255,255,0.20);border-radius:12px;padding:10px 12px;margin-bottom:14px;">
                <div style="font-size:0.75rem;color:#BAE6FD;text-transform:uppercase;letter-spacing:0.04em;">City Health Score</div>
                <div style="font-size:1.35rem;font-weight:800;color:#FFFFFF;">{snap['city_health_score']:.1f} / 100</div>
                <div style="font-size:0.78rem;color:#FDE68A;margin-top:2px;">Active Alerts: <b>{len(active_alerts)}</b></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        pages = {
            "🏙️ Smart City Dashboard": "dashboard",
            "🧪 AI Scenario Simulator": "simulator",
            "🚦 Traffic Management": "traffic",
            "💧 Water Resources": "water",
            "♻️ Waste Management": "waste",
            "🌫️ Air Quality Monitoring": "air_quality",
            "⚡ Energy Management": "energy",
            "🤖 AI Recommendations": "recommendations",
            "📑 Reports & Analytics": "reports",
            f"🚨 Alerts ({len(active_alerts)})": "alerts",
        }

        choice = st.radio("Navigation", list(pages.keys()), label_visibility="collapsed")

        st.markdown("---")
        with st.expander("🤖 AI Engine Settings", expanded=False):
            provider = st.selectbox("LLM Provider", ["gemini", "openai"], index=0 if Config.LLM_PROVIDER == "gemini" else 1)
            st.session_state["llm_provider"] = provider
            if provider == "gemini":
                gkey = st.text_input("Gemini API Key (Optional)", type="password", value=st.session_state.get("gemini_api_key", ""))
                st.session_state["gemini_api_key"] = gkey
            else:
                okey = st.text_input("OpenAI API Key (Optional)", type="password", value=st.session_state.get("openai_api_key", ""))
                st.session_state["openai_api_key"] = okey
            st.caption("Leave blank to use the built-in Rule-Based AI Fallback Engine.")

        with st.expander("👤 Planner Account", expanded=False):
            user = st.session_state.get("current_user")
            if user:
                st.success(f"Signed in: {user['name']} ({user['role']})")
                if st.button("Sign Out", use_container_width=True):
                    st.session_state.pop("current_user", None)
                    st.rerun()
            else:
                tab_l, tab_r = st.tabs(["Login", "Register"])
                with tab_l:
                    lemail = st.text_input("Email", value="planner@urbantwin.ai", key="login_email")
                    lpass = st.text_input("Password", type="password", value="Planner@2026", key="login_pass")
                    if st.button("Sign In", use_container_width=True):
                        auth = authenticate_user(lemail, lpass)
                        if auth:
                            st.session_state["current_user"] = auth
                            st.rerun()
                        else:
                            st.error("Invalid credentials.")
                with tab_r:
                    rname = st.text_input("Full Name", key="reg_name")
                    remail = st.text_input("Email", key="reg_email")
                    rpass = st.text_input("Password (6+ chars)", type="password", key="reg_pass")
                    if st.button("Create Account", use_container_width=True):
                        try:
                            new_u = register_user(rname, remail, rpass)
                            st.session_state["current_user"] = new_u
                            st.success("Account created!")
                            st.rerun()
                        except ValueError as err:
                            st.error(str(err))

        st.markdown(
            f"<div style='font-size:0.74rem;color:rgba(255,255,255,0.72);margin-top:14px;'>"
            f"{Config.APP_NAME} v{Config.APP_VERSION}<br>"
            f"{Config.AUTHOR} · {Config.USN}</div>",
            unsafe_allow_html=True,
        )
        return pages[choice]


selected_page = _render_sidebar()

PAGE_HANDLERS = {
    "dashboard": render_dashboard_module,
    "simulator": render_simulator_module,
    "traffic": render_traffic_module,
    "water": render_water_module,
    "waste": render_waste_module,
    "air_quality": render_air_quality_module,
    "energy": render_energy_module,
    "recommendations": render_recommendations_module,
    "reports": render_reports_module,
    "alerts": render_alerts_module,
}

PAGE_HANDLERS[selected_page]()
