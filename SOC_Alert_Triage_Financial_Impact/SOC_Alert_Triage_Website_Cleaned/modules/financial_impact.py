"""Case-linked financial impact assessment and downtime scenario analysis."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from config import DEFAULT_COST_PER_RECORD
from modules.database import (
    get_case,
    get_cases,
    get_case_exposure_status,
    get_financial_assessment,
    get_setting,
    save_financial_assessment,
)
from modules.ui import page_header, section_heading
from modules.utils import money, scenario_breakdown


SCENARIO_HOURS = (2, 8, 24)


def _analyst_default() -> str:
    return str(st.session_state.get("triage_analyst") or "SOC Analyst").strip() or "SOC Analyst"


def render_case_financial_assessment(case_id: str, key_prefix: str = "case_financial") -> None:
    """Render the complete assessment for one incident case.

    The configurable cost-per-record assumption is read from application settings;
    it is intentionally not editable on this case-level form.
    """
    case = get_case(case_id)
    if not case:
        st.error("The selected incident case could not be found.")
        return

    saved = get_financial_assessment(case_id) or {}
    exposure_status = get_case_exposure_status(case_id)
    currency = get_setting("currency", "USD") or "USD"
    try:
        shared_cost_per_record = float(get_setting("cost_per_record", str(DEFAULT_COST_PER_RECORD)) or DEFAULT_COST_PER_RECORD)
    except (TypeError, ValueError):
        shared_cost_per_record = DEFAULT_COST_PER_RECORD

    section_heading(
        f"Financial Assessment · {case_id}",
        f"{case['title']} · Shared cost per record: {money(shared_cost_per_record, currency)}",
    )
    st.metric("Exposure Status", exposure_status)
    if exposure_status == "Unassessed":
        st.warning("Set Exposure Status to Confirmed or No Evidence on the linked alert(s) before creating a financial assessment.")
        return

    with st.form(f"{key_prefix}_form_{case_id}"):
        st.markdown("**Business and operational impact inputs**")
        left, middle, right = st.columns(3)
        with left:
            employees = st.number_input(
                "Affected employees", min_value=0, max_value=10_000_000,
                value=int(saved.get("employees", 0) or 0), step=1,
                key=f"{key_prefix}_employees_{case_id}",
            )
            employee_hourly_cost = st.number_input(
                f"Average employee cost per hour ({currency})", min_value=0.0,
                value=float(saved.get("employee_hourly_cost", 0) or 0), step=5.0,
                key=f"{key_prefix}_employee_rate_{case_id}",
            )
        with middle:
            downtime_hours = st.number_input(
                "Estimated downtime hours", min_value=0.0, max_value=8760.0,
                value=float(saved.get("downtime_hours", 0) or 0), step=0.5,
                key=f"{key_prefix}_downtime_{case_id}",
            )
            service_cost_per_hour = st.number_input(
                f"Service / business cost per hour ({currency})", min_value=0.0,
                value=float(saved.get("service_cost_per_hour", 0) or 0), step=50.0,
                key=f"{key_prefix}_service_rate_{case_id}",
            )
        with right:
            incident_response_cost = st.number_input(
                f"Estimated incident response cost ({currency})", min_value=0.0,
                value=float(saved.get("incident_response_cost", 0) or 0), step=100.0,
                key=f"{key_prefix}_incident_response_{case_id}",
            )
            recovery_cost = st.number_input(
                f"Estimated recovery cost ({currency})", min_value=0.0,
                value=float(saved.get("recovery_cost", 0) or 0), step=100.0,
                key=f"{key_prefix}_recovery_{case_id}",
            )
            affected_records = st.number_input(
                "Exposure Records",
                min_value=1 if exposure_status == "Confirmed" else 0,
                max_value=1_000_000_000,
                value=(max(1, int(saved.get("affected_records", 0) or 0)) if exposure_status == "Confirmed" else 0),
                step=100,
                disabled=exposure_status == "No Evidence",
                key=f"{key_prefix}_records_{case_id}",
            )

        current_scenario = int(saved.get("report_scenario_hours", 8) or 8)
        if current_scenario not in SCENARIO_HOURS:
            current_scenario = 8
        report_scenario_hours = st.selectbox(
            "Downtime scenario to feature in the incident report",
            options=list(SCENARIO_HOURS),
            index=SCENARIO_HOURS.index(current_scenario),
            format_func=lambda hours: f"{hours}-hour scenario",
            key=f"{key_prefix}_report_scenario_{case_id}",
        )
        analyst = st.text_input(
            "Assessed by / analyst", value=_analyst_default(),
            key=f"{key_prefix}_analyst_{case_id}",
        )
        submitted = st.form_submit_button(
            "Save financial assessment", type="primary", use_container_width=True,
        )

    current_values = {
        "employees": int(employees),
        "employee_hourly_cost": float(employee_hourly_cost),
        "downtime_hours": float(downtime_hours),
        "service_cost_per_hour": float(service_cost_per_hour),
        "incident_response_cost": float(incident_response_cost),
        "recovery_cost": float(recovery_cost),
        "affected_records": int(affected_records) if exposure_status == "Confirmed" else 0,
        "cost_per_record": shared_cost_per_record,
        "report_scenario_hours": int(report_scenario_hours),
    }

    if submitted:
        try:
            if not analyst.strip():
                raise ValueError("Analyst name is required.")
            if exposure_status == "Confirmed" and int(affected_records) <= 0:
                raise ValueError("Exposure Records must be greater than 0 when Exposure Status is Confirmed.")
            save_financial_assessment(case_id, current_values, analyst=analyst)
            st.success("Financial assessment saved to SQLite and linked to this incident case.")
            st.rerun()
        except (ValueError, TypeError) as exc:
            st.error(str(exc))
        except Exception as exc:
            st.error(f"Could not save the financial assessment: {exc}")

    # Always calculate from the current form values; after saving these are reloaded
    # from SQLite on the next rerun and are therefore persistent across restarts.
    breakdown = scenario_breakdown(current_values, current_values["downtime_hours"])
    st.markdown("**Current estimated impact**")
    components = [
        ("Workforce cost", breakdown["workforce_cost"]),
        ("Service cost", breakdown["service_cost"]),
        ("Incident response cost", breakdown["incident_response_cost"]),
        ("Recovery cost", breakdown["recovery_cost"]),
        ("Data exposure cost", breakdown["data_exposure_cost"]),
        ("Total estimated impact", breakdown["total_impact"]),
    ]
    kpis = st.columns(len(components))
    for column, (label, amount) in zip(kpis, components):
        with column:
            column.metric(label, money(amount, currency))

    st.markdown("**Calculation breakdown**")
    st.write(
        f"1. Workforce cost = {int(employees):,} employees × {money(employee_hourly_cost, currency)} per hour "
        f"× {float(downtime_hours):,.2f} hours = **{money(breakdown['workforce_cost'], currency)}**"
    )
    st.write(
        f"2. Service cost = {money(service_cost_per_hour, currency)} per hour × {float(downtime_hours):,.2f} hours "
        f"= **{money(breakdown['service_cost'], currency)}**"
    )
    st.write(
        f"3. Incident response cost = estimated investigation, specialist response and notification costs = "
        f"**{money(breakdown['incident_response_cost'], currency)}**"
    )
    st.write(f"4. Recovery cost = estimated recovery and restoration cost = **{money(breakdown['recovery_cost'], currency)}**")
    st.write(
        f"5. Data exposure cost = {int(affected_records):,} records × shared setting "
        f"{money(shared_cost_per_record, currency)} per record = **{money(breakdown['data_exposure_cost'], currency)}**"
    )
    st.write(
        "6. Total estimated impact = workforce + service + incident response + recovery + data exposure "
        f"= **{money(breakdown['total_impact'], currency)}**"
    )

    chart_frame = pd.DataFrame(
        [{"Cost component": name, "Estimated cost": amount} for name, amount in components[:-1]]
    )
    chart = px.bar(
        chart_frame,
        x="Cost component",
        y="Estimated cost",
        text_auto=".2s",
        title="Estimated financial impact by cost component",
        color="Cost component",
        color_discrete_sequence=["#28c9df", "#477de8", "#a06cf0", "#ec72b6"],
    )
    light_mode = bool(st.session_state.get("light_mode_toggle", False))
    chart_text_color = "#263445" if light_mode else "#e8edff"
    chart.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font_color=chart_text_color,
        title_font_color=chart_text_color,
        showlegend=False,
        margin=dict(l=10, r=10, t=55, b=10),
        yaxis_title=f"Estimated amount ({currency})",
        xaxis_title="",
    )
    chart.update_traces(textposition="outside", cliponaxis=False)
    st.plotly_chart(chart, use_container_width=True, config={"displayModeBar": False})

    scenario_rows = []
    scenario_inputs = {**current_values, "cost_per_record": shared_cost_per_record}
    for hours in SCENARIO_HOURS:
        result = scenario_breakdown(scenario_inputs, hours)
        scenario_rows.append({
            "Downtime scenario": f"{hours} hours",
            "Workforce cost": result["workforce_cost"],
            "Service cost": result["service_cost"],
            "Incident response cost": result["incident_response_cost"],
            "Recovery cost": result["recovery_cost"],
            "Data exposure cost": result["data_exposure_cost"],
            "Total financial impact": result["total_impact"],
        })
    section_heading(
        "Downtime Scenario Comparison",
    )
    st.dataframe(
        pd.DataFrame(scenario_rows),
        use_container_width=True,
        hide_index=True,
        column_config={
            "Workforce cost": st.column_config.NumberColumn(format=f"{currency} %,.2f"),
            "Service cost": st.column_config.NumberColumn(format=f"{currency} %,.2f"),
            "Incident response cost": st.column_config.NumberColumn(format=f"{currency} %,.2f"),
            "Recovery cost": st.column_config.NumberColumn(format=f"{currency} %,.2f"),
            "Data exposure cost": st.column_config.NumberColumn(format=f"{currency} %,.2f"),
            "Total financial impact": st.column_config.NumberColumn(format=f"{currency} %,.2f"),
        },
    )
    highlighted = scenario_breakdown(scenario_inputs, int(report_scenario_hours))
    st.info(
        f"Selected for the incident report: **{report_scenario_hours}-hour scenario** — "
        f"estimated total impact **{money(highlighted['total_impact'], currency)}**."
    )

    if saved:
        st.caption(f"Last saved to SQLite: {saved.get('updated_at', 'timestamp unavailable')} · Case: {case_id}")
    else:
        st.caption("This assessment has not been saved yet. Save it to retain the values and include them in the case report.")


def render_financial_impact() -> None:
    page_header(
        "Financial Impact",
        "Estimate business and data exposure costs within an incident case",
    )
    cases = get_cases()
    if cases.empty:
        st.info("Create an incident case before recording a financial assessment.")
        return
    case_ids = cases["case_id"].astype(str).tolist()
    selected = st.selectbox("Incident case", case_ids, key="financial_page_case_id")
    render_case_financial_assessment(selected, key_prefix="financial_page")
