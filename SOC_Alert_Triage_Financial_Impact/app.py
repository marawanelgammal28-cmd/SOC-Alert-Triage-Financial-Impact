from __future__ import annotations

import streamlit as st

from config import APP_NAME, BRAND_ICON_PATH
from modules.database import init_db
from modules.ui import apply_theme

st.set_page_config(page_title=APP_NAME, page_icon="🛡️", layout="wide", initial_sidebar_state="expanded")
init_db()

PAGE_ROUTES = {
    "Dashboard": "Dashboard",
    "Alert Management": "Alert Management",
    "Alert Investigation": "Alert Investigation",
    "Incident Management": "Cases",
    "Financial Impact": "Financial Impact",
    "Incident Reports": "Reports",
    "Threat & Incident Analytics": "Threat Analytics",
    "Settings": "Settings",
}


def _set_page(page_name: str) -> None:
    st.session_state["active_page"] = page_name


def _nav_button(label: str, page_name: str, active_page: str, icon: str = "") -> None:
    active = active_page == page_name
    prefix = "▌" if active else (icon or "·")
    st.button(
        f"{prefix}   {label}",
        key=f"sidebar_nav_{page_name.lower().replace(' ', '_')}",
        type="primary" if active else "secondary",
        use_container_width=True,
        on_click=_set_page,
        args=(page_name,),
    )


if "active_page" not in st.session_state:
    st.session_state["active_page"] = "Dashboard"

with st.sidebar:
    brand_icon_col, brand_text_col = st.columns([0.9, 2.5], vertical_alignment="center", gap="small")
    with brand_icon_col:
        st.image(str(BRAND_ICON_PATH), width=48)
    with brand_text_col:
        st.markdown(
            "<div class='sidebar-brand-title'>SOC ALERT TRIAGE</div>"
            "<div class='sidebar-brand-sub'>FINANCIAL IMPACT</div>",
            unsafe_allow_html=True,
        )
    st.markdown("<div class='sidebar-brand-rule'></div>", unsafe_allow_html=True)

    active_page = st.session_state["active_page"]
    _nav_button("Dashboard", "Dashboard", active_page, "▦")
    _nav_button("Alert Management", "Alert Management", active_page, "♧")
    _nav_button("Alert Investigation", "Alert Investigation", active_page, "⌕")
    _nav_button("Incident Management", "Incident Management", active_page, "▤")
    _nav_button("Financial Impact", "Financial Impact", active_page, "▧")
    _nav_button("Incident Reports", "Incident Reports", active_page, "▤")
    _nav_button("Threat & Incident Analytics", "Threat & Incident Analytics", active_page, "▥")
    _nav_button("Settings", "Settings", active_page, "⚙")
    st.markdown("<div class='sidebar-brand-rule'></div>", unsafe_allow_html=True)
    st.toggle("Light mode", key="light_mode_toggle")

apply_theme("light" if st.session_state.get("light_mode_toggle", False) else "dark")

route = PAGE_ROUTES.get(st.session_state["active_page"], "Dashboard")
if route == "Dashboard":
    from modules.dashboard import render_dashboard
    render_dashboard()
elif route in {"Alert Management", "Alert Investigation"}:
    from modules.alert_triage import render_alert_management, render_alert_investigation
    if route == "Alert Management":
        render_alert_management()
    else:
        render_alert_investigation()
elif route == "Threat Analytics":
    from modules.threat_analytics import render_threat_analytics
    render_threat_analytics()
elif route == "Cases":
    from modules.case_management import render_case_management
    render_case_management("Incident Management")
elif route == "Financial Impact":
    from modules.financial_impact import render_financial_impact
    render_financial_impact()
elif route == "Reports":
    from modules.reports import render_reports
    render_reports()
elif route == "Settings":
    from modules.settings import render_settings
    render_settings()

st.markdown(
    "<div class='reference-app-footer'>SOC Alert Triage &amp; Financial Impact · Local SOC environment</div>",
    unsafe_allow_html=True,
)
