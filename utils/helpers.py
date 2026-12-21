"""
UrbanTwin AI – Shared UI Components, Styling Loader, and Export Helpers
"""

import io
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
import streamlit as st
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config import Config


def load_custom_css() -> None:
    css_path = Path(__file__).resolve().parent.parent / "assets" / "styles" / "main.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def render_hero(title: str, subtitle: str, badge_text: str = "Synthetic Telemetry & Conceptual Models") -> None:
    st.markdown(
        f"""
        <div class="ut-hero">
            <div>
                <div class="ut-hero-title">{title}</div>
                <div class="ut-hero-sub">{subtitle}</div>
            </div>
            <div class="ut-badge-synthetic">{badge_text}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def severity_pill(severity: str) -> str:
    sev = (severity or "Normal").strip()
    low = sev.lower()
    if low in {"critical", "severe", "very poor", "poor", "high carbon"}:
        cls = "ut-pill-crit"
    elif low in {"warning", "moderate", "high", "transitioning"}:
        cls = "ut-pill-warn"
    elif low in {"normal", "good", "satisfactory", "low", "green"}:
        cls = "ut-pill-good"
    else:
        cls = "ut-pill-info"
    return f'<span class="ut-pill {cls}">{sev}</span>'


def render_kpi_card(label: str, value: str, subtext: str = "", severity: str = "") -> None:
    pill_html = severity_pill(severity) if severity else ""
    st.markdown(
        f"""
        <div class="ut-kpi-card">
            <div class="ut-kpi-top">
                <span class="ut-kpi-label">{label}</span>
                {pill_html}
            </div>
            <div class="ut-kpi-value">{value}</div>
            <div class="ut-kpi-sub">{subtext}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_disclaimer(text: str | None = None) -> None:
    msg = text or (
        "<b>Scope Notice:</b> Metrics shown in simulations and baseline telemetry use conceptual "
        "mathematical models and synthetic datasets for urban planning exploration—not live city IoT sensor feeds."
    )
    st.markdown(f'<div class="ut-disclaimer">{msg}</div>', unsafe_allow_html=True)


def render_sector_inputs(sector: str, prefix: str = "sim", overrides: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """Render validated numeric sliders/inputs for a given sector."""
    schema = Config.PARAMETER_SCHEMAS[sector]
    overrides = overrides or {}
    values: Dict[str, Any] = {}
    cols = st.columns(2)
    for idx, (key, (default, min_v, max_v, step, unit, label, help_text)) in enumerate(schema.items()):
        init_val = overrides.get(key, default)
        with cols[idx % 2]:
            if isinstance(default, int) and isinstance(step, int):
                values[key] = st.slider(
                    f"{label} ({unit})",
                    min_value=int(min_v),
                    max_value=int(max_v),
                    value=int(max(min_v, min(max_v, init_val))),
                    step=int(step),
                    help=help_text,
                    key=f"{prefix}_{sector}_{key}",
                )
            else:
                values[key] = st.slider(
                    f"{label} ({unit})",
                    min_value=float(min_v),
                    max_value=float(max_v),
                    value=float(max(min_v, min(max_v, init_val))),
                    step=float(step),
                    help=help_text,
                    key=f"{prefix}_{sector}_{key}",
                )
    return values


def simulation_to_csv_bytes(sim: Dict[str, Any]) -> bytes:
    """Convert a simulation dictionary to downloadable CSV bytes."""
    rows = []
    b_res = sim.get("baseline_results", {})
    s_res = sim.get("simulated_results", {})
    deltas = sim.get("deltas", {})
    for metric, d in deltas.items():
        rows.append({
            "Scenario": sim.get("scenario_name", ""),
            "Sector": sim.get("sector", ""),
            "Metric": metric,
            "Baseline": d.get("baseline", b_res.get(metric, "")),
            "Simulated": d.get("simulated", s_res.get(metric, "")),
            "Difference": d.get("diff", ""),
            "Change_Pct": d.get("pct_change", ""),
            "Data_Type": "Simulated Estimate (Conceptual Model)",
        })
    df = pd.DataFrame(rows)
    return df.to_csv(index=False).encode("utf-8")


def generate_simulation_pdf_bytes(sim: Dict[str, Any], recommendations: List[Dict[str, Any]]) -> bytes:
    """Generate a formatted ReportLab PDF report in memory and return bytes."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "UTTitle", parent=styles["Title"], textColor=colors.HexColor("#0F4C81"), fontSize=20, spaceAfter=8
    )
    h2_style = ParagraphStyle(
        "UTH2", parent=styles["Heading2"], textColor=colors.HexColor("#0D9488"), fontSize=13, spaceBefore=12, spaceAfter=6
    )
    normal = styles["Normal"]

    story = []
    story.append(Paragraph("UrbanTwin AI – Smart City Simulation Report", title_style))
    story.append(
        Paragraph(
            f"<b>Scenario:</b> {sim.get('scenario_name', 'Scenario')} &nbsp;|&nbsp; "
            f"<b>Sector:</b> {Config.SECTORS.get(sim.get('sector', ''), {}).get('label', sim.get('sector', ''))} &nbsp;|&nbsp; "
            f"<b>Severity:</b> {sim.get('severity', 'Normal')}",
            normal,
        )
    )
    story.append(
        Paragraph(
            f"<b>Generated:</b> {datetime.now().strftime('%Y-%m-%d %H:%M')} &nbsp;|&nbsp; "
            f"<b>Sector Health Score:</b> {sim.get('city_health_score', 0):.1f} / 100 &nbsp;|&nbsp; "
            f"<b>Model Basis:</b> Conceptual Mathematical Model (Synthetic Data)",
            normal,
        )
    )
    story.append(Spacer(1, 10))

    if sim.get("ai_summary"):
        story.append(Paragraph("Executive AI Summary", h2_style))
        story.append(Paragraph(str(sim["ai_summary"]).replace("\n", "<br/>"), normal))

    if sim.get("consequences"):
        story.append(Paragraph("Projected Consequences & Cross-Domain Effects", h2_style))
        story.append(Paragraph(str(sim["consequences"]).replace("\n", "<br/>"), normal))

    story.append(Paragraph("Baseline vs. Simulated Quantitative Results", h2_style))
    table_data = [["Metric", "Baseline", "Simulated", "Delta", "Change (%)"]]
    for metric, d in sim.get("deltas", {}).items():
        table_data.append([
            metric.replace("_", " ").title(),
            str(d.get("baseline", "")),
            str(d.get("simulated", "")),
            f"{d.get('diff', 0):+}",
            f"{d.get('pct_change', 0):+.1f}%",
        ])
    t = Table(table_data, colWidths=[165, 80, 80, 75, 80])
    t.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F4C81")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F8FB")]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("PADDING", (0, 0), (-1, -1), 6),
        ])
    )
    story.append(t)

    if recommendations:
        story.append(Paragraph("Prioritized AI Recommendations", h2_style))
        rec_rows = [["Rank", "Recommendation", "Impact", "Feasibility", "Score", "Timeline"]]
        for r in recommendations:
            rec_rows.append([
                f"#{r.get('rank', '')}",
                Paragraph(f"<b>{r.get('title', '')}</b><br/>{r.get('description', '')}", normal),
                str(r.get("impact", "")),
                str(r.get("feasibility", "")),
                f"{float(r.get('composite_score', 0)):.2f}",
                str(r.get("timeline", "")),
            ])
        rt = Table(rec_rows, colWidths=[35, 225, 55, 65, 45, 65])
        rt.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0D9488")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F8FB")]),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ])
        )
        story.append(rt)

    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "<i>Disclaimer: Generated by UrbanTwin AI (MCA Project by Bhavani Nanasaheb Chavan, USN: SCA25MCA010). "
            "Outputs represent conceptual simulated estimates for planning exploration, not real-time city measurements.</i>",
            normal,
        )
    )

    doc.build(story)
    return buffer.getvalue()
