from __future__ import annotations

import streamlit as st

from config import DEFAULT_COST_PER_RECORD
from modules.database import get_settings, save_settings
from modules.ui import page_header, section_heading


def render_settings() -> None:
    page_header("Settings", "Configure persistent financial assumptions and application defaults")
    saved = get_settings()
    section_heading("Application Configuration", "Settings are stored in SQLite and survive application restarts")
    currencies = ["USD", "EGP", "EUR", "GBP"]
    current_currency = saved.get("currency", "USD")
    if current_currency not in currencies:
        currencies.append(current_currency)
    with st.form("application_settings_form"):
        organization = st.text_input("Organization / lab name", value=saved.get("organization_name", "University SOC Lab"))
        default_owner = st.text_input("Default case owner", value=saved.get("default_case_owner", "SOC Analyst"))
        currency = st.selectbox("Display currency", currencies, index=currencies.index(current_currency))
        cost_per_record = st.number_input("Shared cost per affected record", min_value=0.0,
                                          value=float(saved.get("cost_per_record", DEFAULT_COST_PER_RECORD)), step=5.0,
                                          help="One shared assumption used by every incident. Saving a change recalculates all saved case assessments.")
        save = st.form_submit_button("Save application settings", type="primary", use_container_width=True)
    if save:
        if not organization.strip() or not default_owner.strip():
            st.error("Organization name and default case owner are required.")
        else:
            try:
                save_settings({"organization_name": organization.strip(), "default_case_owner": default_owner.strip(),
                               "currency": currency, "cost_per_record": cost_per_record})
                st.success("Settings saved. They will remain available after restarting the application.")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not save application settings: {exc}")

    section_heading("Current Saved Values", "Read from the persistent SQLite settings table")
    refreshed = get_settings()
    a, b, c = st.columns(3)
    a.metric("Organization", refreshed.get("organization_name", "University SOC Lab"))
    b.metric("Currency", refreshed.get("currency", "USD"))
    c.metric("Shared cost / record", f"{refreshed.get('cost_per_record', DEFAULT_COST_PER_RECORD)} {refreshed.get('currency', 'USD')}")
    st.caption("Alert ingestion can use the bundled synthetic dataset, local Windows Event Viewer logs, or both sources when running on Windows.")
