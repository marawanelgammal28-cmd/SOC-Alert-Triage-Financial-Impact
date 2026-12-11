"""Alert import, filtering, analyst decisions and per-alert audit history."""
from __future__ import annotations

import json
from datetime import date
from typing import Any

import pandas as pd
import streamlit as st

from config import ALERT_STATUSES, CLASSIFICATIONS, SEVERITIES
from modules.database import (
    create_case,
    get_case,
    get_case_alerts,
    get_cases,
    get_alert,
    get_alert_history,
    get_alert_notes,
    get_alerts,
    insert_alerts,
    update_alert,
    update_case,
    get_setting,
)
from modules.event_viewer import (
    WINDOWS_EVENT_LOGS,
    fetch_windows_event_viewer_alerts,
    is_windows_host,
    load_synthetic_alerts,
)
from modules.ui import page_header, section_heading
from modules.utils import display_timestamp, filter_alert_dataframe, parse_triage_alert_upload


def _safe_text(value: Any) -> str:
    if value is None:
        return "—"
    text = str(value).strip()
    return text if text else "—"


def _recommended_response(alert: dict[str, Any]) -> list[str]:
    """Return transparent, general response suggestions from saved alert fields."""
    classification = str(alert.get("classification") or "Needs Review")
    severity = str(alert.get("severity") or "Medium")
    event_text = " ".join(str(alert.get(key) or "") for key in ("event_type", "title", "description", "category")).lower()

    if classification == "False Positive":
        return [
            "Confirm the benign explanation with supporting evidence before closing the alert.",
            "Record the reason for the false-positive decision and any detection tuning required.",
        ]

    suggestions = [
        "Preserve the original event record and related evidence before making changes.",
        "Validate the source, destination, affected host and user against authoritative logs.",
    ]
    if any(term in event_text for term in ("login", "auth", "password", "brute", "account", "privilege")):
        suggestions.append("Review authentication and identity-provider activity; verify the account owner and recent privilege changes.")
    if any(term in event_text for term in ("malware", "ransom", "endpoint", "file", "process")):
        suggestions.append("Inspect endpoint telemetry and consider isolating the affected host under the organization's response procedure.")
    if any(term in event_text for term in ("network", "connection", "traffic", "dns", "port", "firewall")):
        suggestions.append("Correlate network, DNS and firewall records; block indicators only after validating the scope and business impact.")
    if severity in {"Critical", "High"}:
        suggestions.append("Escalate to the incident lead promptly and assess containment needs for affected systems and users.")
    if classification == "Needs Review":
        suggestions.append("Keep the alert under investigation until the evidence supports a True Positive or False Positive classification.")
    return suggestions


def _render_alert_case_actions(selected: dict[str, Any]) -> None:
    """Let an analyst create an incident from an alert or link it to an existing case."""
    alert_id = str(selected["alert_id"])
    analyst = (st.session_state.get("triage_analyst") or "SOC Analyst").strip() or "SOC Analyst"
    case_df = get_cases()

    section_heading("Incident Case Actions", "Create a case from this alert or associate it with an existing incident")
    with st.expander("＋ Create a new incident from this alert", expanded=False):
        default_title = str(selected.get("event_type") or selected.get("title") or f"Security incident from {alert_id}").strip()
        if len(default_title) > 120:
            default_title = default_title[:117] + "..."
        default_description = (
            f"Incident created from alert {alert_id}.\n"
            f"Event: {selected.get('event_type') or selected.get('title') or 'Not specified'}\n"
            f"Host: {selected.get('host') or selected.get('hostname') or 'Not specified'}\n"
            f"Source IP: {selected.get('source_ip') or 'Not specified'}\n"
            f"Description: {selected.get('description') or 'Not specified'}"
        )
        priorities = ["Critical", "High", "Medium", "Low"]
        initial_priority = selected.get("severity") if selected.get("severity") in priorities else "Medium"
        with st.form(f"create_case_from_alert_{alert_id}"):
            case_title = st.text_input("Incident title", value=default_title)
            case_description = st.text_area("Incident description", value=default_description, height=110)
            case_owner = st.text_input("Incident owner", value=get_setting("default_case_owner", analyst) or analyst)
            case_priority = st.selectbox("Incident priority", priorities, index=priorities.index(initial_priority))
            next_action = st.text_area(
                "Next review action",
                value="Validate the alert evidence, determine scope and record containment requirements.",
                height=70,
            )
            create_submitted = st.form_submit_button("Create incident and link this alert", type="primary", use_container_width=True)
        if create_submitted:
            if not case_title.strip() or not case_owner.strip():
                st.error("Incident title and owner are required.")
            else:
                try:
                    new_case_id = create_case(
                        title=case_title,
                        description=case_description,
                        owner=case_owner,
                        status="Open",
                        alert_ids=[alert_id],
                        priority=case_priority,
                        analyst=analyst,
                        next_review_action=next_action,
                    )
                    st.session_state["active_case_id"] = new_case_id
                    st.success(f"Created {new_case_id} and linked {alert_id}.")
                    st.session_state["active_page"] = "Incident Management"
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not create the incident: {exc}")

    with st.expander("＋ Add this alert to an existing incident", expanded=False):
        linkable_cases = case_df[case_df["status"] != "Closed"].copy() if not case_df.empty else case_df
        if linkable_cases.empty:
            st.info("There are no open incident cases available. Create a new incident or reopen a closed case first.")
        else:
            case_ids = linkable_cases["case_id"].astype(str).tolist()
            case_titles = dict(zip(linkable_cases["case_id"].astype(str), linkable_cases["title"].astype(str)))
            target_case_id = st.selectbox(
                "Existing incident",
                case_ids,
                format_func=lambda value: f"{value} · {case_titles.get(value, '')}",
                key=f"link_alert_case_{alert_id}",
            )
            target_case = get_case(target_case_id)
            linked_df = get_case_alerts(target_case_id)
            existing_ids = linked_df["alert_id"].astype(str).tolist() if not linked_df.empty else []
            if alert_id in existing_ids:
                st.info(f"{alert_id} is already linked to {target_case_id}.")
            else:
                st.caption(f"Selected incident: {target_case.get('title') if target_case else target_case_id}")
                if st.button("Link alert to selected incident", type="primary", key=f"confirm_link_{alert_id}", use_container_width=True):
                    try:
                        if not target_case:
                            raise ValueError("The selected incident no longer exists.")
                        update_case(
                            case_id=target_case_id,
                            title=target_case["title"],
                            description=target_case.get("description") or "",
                            owner=target_case["owner"],
                            status=target_case["status"],
                            alert_ids=existing_ids + [alert_id],
                            priority=target_case.get("priority") or "Medium",
                            analyst=analyst,
                        )
                        st.success(f"Linked {alert_id} to {target_case_id}.")
                        st.session_state["active_case_id"] = target_case_id
                        st.session_state["active_page"] = "Incident Management"
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Could not link the alert: {exc}")



def _render_source_ingestion_panel() -> None:
    with st.expander("＋ Load alert sources", expanded=False):
        source_mode = st.radio(
            "Alert source mode",
            ["Synthetic data only", "Windows Event Viewer logs only", "Both sources"],
            horizontal=True,
            key="alert_source_mode",
        )
        use_synthetic = source_mode in {"Synthetic data only", "Both sources"}
        use_event_viewer = source_mode in {"Windows Event Viewer logs only", "Both sources"}

        selected_logs: list[str] = []
        hours = 24
        max_events = 100
        if use_event_viewer:
            if not is_windows_host():
                st.info(
                    "Direct Event Viewer access works when Streamlit is running on the Windows computer "
                    "whose logs you want to read. A cloud-hosted app cannot access Event Viewer on your PC. "
                    "Synthetic ingestion remains available in every environment."
                )
            log_col, hours_col, max_col = st.columns([1.5, 1, 1])
            with log_col:
                selected_logs = st.multiselect(
                    "Windows event logs",
                    options=list(WINDOWS_EVENT_LOGS),
                    default=["Security", "System", "Application"],
                    key="windows_event_log_names",
                )
            with hours_col:
                hours = int(st.number_input(
                    "Look-back window (hours)", min_value=1, max_value=720, value=24, step=1,
                    key="windows_event_lookback_hours",
                ))
            with max_col:
                max_events = int(st.number_input(
                    "Maximum events per log", min_value=1, max_value=1000, value=100, step=25,
                    key="windows_event_max_per_log",
                ))

        if st.button(
            "Load selected alert sources",
            type="primary",
            use_container_width=True,
            key="load_selected_alert_sources",
            disabled=use_event_viewer and not selected_logs,
        ):
            records: list[dict[str, Any]] = []
            source_counts: list[str] = []
            source_errors: list[str] = []
            if use_synthetic:
                try:
                    synthetic_records = load_synthetic_alerts()
                    records.extend(synthetic_records)
                    source_counts.append(f"{len(synthetic_records)} synthetic record(s)")
                except Exception as exc:
                    source_errors.append(f"Synthetic dataset: {exc}")

            if use_event_viewer:
                try:
                    event_records, event_warnings = fetch_windows_event_viewer_alerts(
                        log_names=selected_logs,
                        hours=hours,
                        max_events_per_log=max_events,
                    )
                    records.extend(event_records)
                    source_counts.append(f"{len(event_records)} Event Viewer record(s)")
                    source_errors.extend(event_warnings)
                except Exception as exc:
                    source_errors.append(str(exc))

            if records:
                try:
                    analyst = st.session_state.get("triage_analyst", "SOC Analyst")
                    inserted, skipped = insert_alerts(
                        records,
                        analyst=analyst,
                        source_filename="Synthetic dataset and/or Windows Event Viewer",
                    )
                    st.success(
                        f"Loaded {inserted} new alert(s). "
                        f"Sources queried: {', '.join(source_counts)}. Skipped {skipped} duplicate or invalid ID(s)."
                    )
                    if inserted == 0:
                        st.info("All retrieved records were already present in the alert register.")
                except Exception as exc:
                    st.error(f"The selected source records could not be saved: {exc}")
            elif not source_errors:
                st.info("No new alert records were returned by the selected sources.")

            if source_errors:
                st.warning(f"{len(source_errors)} source warning(s) occurred.")
                for issue in source_errors[:5]:
                    st.error(issue)


def _render_import_panel() -> None:
    with st.expander("＋ Import alerts from CSV or JSON", expanded=False):
        st.markdown(
            "Upload a structured alert export. The importer validates the schema, "
            "normalizes timestamps to UTC, preserves the original record and skips duplicate IDs."
        )
        uploaded = st.file_uploader(
            "Choose a CSV or JSON alert file",
            type=["csv", "json"],
            key="triage_alert_import_file",
            help="The file must contain: alert_id, timestamp, source, username, host, source_ip, event_type, description and severity_hint.",
        )
        if uploaded is None:
            st.caption("Required fields: alert_id, timestamp, source, username, host, source_ip, event_type, description, severity_hint.")
            return

        with st.spinner("Validating uploaded alert data…"):
            valid_records, validation_errors = parse_triage_alert_upload(uploaded)

        if valid_records:
            st.success(f"Schema validation passed for {len(valid_records)} alert record(s).")
            preview_columns = [
                "alert_id", "timestamp", "source", "username", "host",
                "source_ip", "event_type", "severity_hint",
            ]
            st.dataframe(
                pd.DataFrame(valid_records)[preview_columns].head(10),
                use_container_width=True,
                hide_index=True,
            )
            if len(valid_records) > 10:
                st.caption(f"Preview shows 10 of {len(valid_records)} valid records.")
        if validation_errors:
            st.warning(f"The importer found {len(validation_errors)} validation issue(s). Valid rows can still be imported.")
            with st.expander("View validation details", expanded=True):
                for error in validation_errors:
                    st.error(error)

        if not valid_records:
            st.error("No valid alert records are available to import. Correct the file and upload it again.")
            return

        analyst = st.session_state.get("triage_analyst", "SOC Analyst")
        if st.button("Import validated alerts", type="primary", use_container_width=True, key="confirm_triage_import"):
            try:
                inserted, skipped = insert_alerts(valid_records, analyst=analyst, source_filename=uploaded.name)
                if inserted:
                    st.success(f"Imported {inserted} alert(s) into SQLite.")
                if skipped:
                    st.info(f"Skipped {skipped} duplicate or invalid alert ID(s).")
                if not inserted and skipped:
                    st.warning("No new alerts were imported because all submitted IDs already exist.")
                st.rerun()
            except Exception as exc:
                st.error(f"The import could not be saved: {exc}")


def _filter_alerts(alerts: pd.DataFrame) -> pd.DataFrame:
    section_heading("Alert Queue", f"{len(alerts):,} alerts stored")

    search_col, date_col = st.columns([1.6, 1.2])
    with search_col:
        query = st.text_input(
            "Search alerts",
            placeholder="Search ID, event, description, IP or source…",
            key="triage_alert_search",
        )
    timestamps = pd.to_datetime(alerts.get("timestamp", pd.Series(dtype=str)), utc=True, errors="coerce")
    valid_dates = timestamps.dropna().dt.date
    today = date.today()
    min_date = valid_dates.min() if not valid_dates.empty else today
    max_date = valid_dates.max() if not valid_dates.empty else today
    with date_col:
        date_range = st.date_input(
            "Date range",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
            key="triage_date_range",
        )

    filter_cols = st.columns(5)
    with filter_cols[0]:
        severity_values = st.multiselect("Severity", SEVERITIES, key="triage_severity_filter")
    with filter_cols[1]:
        host_options = sorted(value for value in alerts.get("host", pd.Series(dtype=str)).fillna("").astype(str).unique() if value)
        host_values = st.multiselect("Host", host_options, key="triage_host_filter")
    with filter_cols[2]:
        username_options = sorted(value for value in alerts.get("username", pd.Series(dtype=str)).fillna("").astype(str).unique() if value)
        username_values = st.multiselect("Username", username_options, key="triage_username_filter")
    with filter_cols[3]:
        classification_value = st.selectbox("Classification", ["All"] + CLASSIFICATIONS, key="triage_classification_filter")
    with filter_cols[4]:
        status_value = st.selectbox("Investigation status", ["All"] + ALERT_STATUSES, key="triage_status_filter")

    return filter_alert_dataframe(
        alerts,
        search=query,
        date_range=date_range if isinstance(date_range, (tuple, list)) and len(date_range) == 2 else None,
        severities=severity_values,
        hosts=host_values,
        usernames=username_values,
        classification=classification_value,
        status=status_value,
    )


def _render_alert_details(alert_id: str) -> None:
    selected = get_alert(alert_id)
    if not selected:
        st.error("The selected alert could not be found. Refresh the queue and try again.")
        return

    st.markdown("---")
    section_heading(f"Alert Details · {selected['alert_id']}", _safe_text(selected.get("event_type") or selected.get("category")))

    with st.container(border=True):
        top_left, top_middle, top_right = st.columns([1.15, 1.15, 1])
        with top_left:
            st.markdown("**Event information**")
            st.write(f"**Event:** {_safe_text(selected.get('event_type') or selected.get('title'))}")
            st.write(f"**Description:** {_safe_text(selected.get('description'))}")
            st.write(f"**Source system:** {_safe_text(selected.get('source'))}")
        with top_middle:
            st.markdown("**Identity and asset**")
            st.write(f"**Username:** {_safe_text(selected.get('username'))}")
            st.write(f"**Host:** {_safe_text(selected.get('host') or selected.get('hostname'))}")
            st.write(f"**Hostname:** {_safe_text(selected.get('hostname') or selected.get('host'))}")
            st.write(f"**Source IP:** `{_safe_text(selected.get('source_ip'))}`")
            st.write(f"**Destination IP:** `{_safe_text(selected.get('destination_ip'))}`")
        with top_right:
            st.markdown("**Triage state**")
            st.write(f"**Severity:** {_safe_text(selected.get('severity'))}")
            st.write(f"**Imported severity hint:** {_safe_text(selected.get('severity_hint'))}")
            st.write(f"**Classification:** {_safe_text(selected.get('classification'))}")
            st.write(f"**Status:** {_safe_text(selected.get('status'))}")
            st.write(f"**Detected:** {display_timestamp(selected.get('timestamp'))}")

        st.caption(
            f"Imported from: {_safe_text(selected.get('original_filename'))} · "
            f"Last updated: {display_timestamp(selected.get('updated_at'))}"
        )

    st.markdown("#### Analyst investigation")
    current_severity = selected.get("severity") if selected.get("severity") in SEVERITIES else "Medium"
    current_classification = selected.get("classification") if selected.get("classification") in CLASSIFICATIONS else "Needs Review"
    current_status = selected.get("status") if selected.get("status") in ALERT_STATUSES else "New"

    with st.form(f"alert_update_form_{alert_id}"):
        controls = st.columns(3)
        with controls[0]:
            severity = st.selectbox("Severity", SEVERITIES, index=SEVERITIES.index(current_severity))
        with controls[1]:
            classification = st.selectbox("Classification", CLASSIFICATIONS, index=CLASSIFICATIONS.index(current_classification))
        with controls[2]:
            status = st.selectbox("Investigation status", ALERT_STATUSES, index=ALERT_STATUSES.index(current_status))

        assigned_to = st.text_input("Assigned analyst / owner", value=selected.get("assigned_to") or "")
        note = st.text_area(
            "Add investigation note",
            placeholder="Record evidence reviewed, findings, containment actions or next steps…",
            height=110,
        )
        submitted = st.form_submit_button("Save triage decision", type="primary", use_container_width=True)

    if submitted:
        analyst = (st.session_state.get("triage_analyst") or "SOC Analyst").strip() or "SOC Analyst"
        try:
            saved = update_alert(
                alert_id,
                {"severity": severity, "classification": classification, "status": status, "assigned_to": assigned_to},
                analyst=analyst,
                note=note,
            )
            if saved:
                st.success("Triage decision and any note have been saved to SQLite with an analyst audit record.")
                st.rerun()
            st.error("The alert no longer exists. Refresh the alert queue and try again.")
        except (ValueError, RuntimeError) as exc:
            st.error(f"Could not save the investigation update: {exc}")

    notes = get_alert_notes(alert_id)
    history = get_alert_history(alert_id)
    notes_col, history_col = st.columns(2)
    with notes_col:
        with st.expander(f"Investigation notes · {len(notes)}", expanded=bool(notes)):
            if not notes:
                st.caption("No analyst notes have been recorded for this alert.")
            for entry in notes:
                st.markdown(f"**{entry['analyst']}** · {display_timestamp(entry['created_at'])}")
                st.write(entry["note"])
                st.markdown("---")
    with history_col:
        with st.expander(f"Decision history · {len(history)}", expanded=bool(history)):
            if not history:
                st.caption("No decision history is available.")
            for entry in history:
                field = entry["field_name"].replace("_", " ").title()
                if field == "Record":
                    detail = entry["new_value"]
                elif field == "Note":
                    detail = "Investigation note added"
                else:
                    detail = f"{entry['old_value'] or '—'} → {entry['new_value'] or '—'}"
                st.markdown(f"**{entry['action']} · {field}**")
                st.caption(f"{entry['analyst']} · {display_timestamp(entry['created_at'])}")
                st.write(detail)
                st.markdown("---")

    section_heading("Recommended Response", "General suggestions based on alert fields; analyst validation is required")
    for suggestion in _recommended_response(selected):
        st.markdown(f"- {suggestion}")

    original_data = selected.get("original_data_json")
    if original_data:
        with st.expander("Original imported record", expanded=False):
            try:
                st.json(json.loads(original_data))
            except (TypeError, json.JSONDecodeError):
                st.code(str(original_data), language="json")

    _render_alert_case_actions(selected)


def _render_analyst_identity() -> None:
    identity_col, context_col = st.columns([1, 2])
    with identity_col:
        st.text_input(
            "Analyst name",
            key="triage_analyst",
            value=st.session_state.get("triage_analyst", "SOC Analyst"),
            help="This identity is attached to triage decisions, notes and incident actions.",
        )


def _prepare_alert_table(alerts: pd.DataFrame) -> pd.DataFrame:
    alerts = alerts.copy()
    for column in (
        "source", "username", "host", "hostname", "event_type", "title", "description",
        "source_ip", "destination_ip", "severity_hint", "original_data_json", "original_filename",
    ):
        if column not in alerts.columns:
            alerts[column] = ""
    return alerts


def render_alert_management() -> None:
    """Render the complete alert register; investigation happens on its own page."""
    page_header("Alert Management", "Review all imported alerts and open a selected alert for investigation")
    _render_analyst_identity()
    _render_source_ingestion_panel()
    _render_import_panel()
    alerts = get_alerts()
    if alerts.empty:
        st.info("No alerts are stored yet. Import a CSV or JSON file to begin.")
        return

    alerts = _prepare_alert_table(alerts)
    filtered = _filter_alerts(alerts)
    visible_columns = [
        "alert_id", "title", "description", "source_ip", "destination_ip", "hostname",
        "timestamp", "severity", "classification", "status",
    ]
    table_data = filtered[visible_columns].copy()
    table_data["timestamp"] = pd.to_datetime(table_data["timestamp"], utc=True, errors="coerce").dt.tz_convert(None)
    st.dataframe(
        table_data,
        use_container_width=True,
        hide_index=True,
        height=380,
        column_config={
            "alert_id": st.column_config.TextColumn("Alert ID", width="small"),
            "title": st.column_config.TextColumn("Alert name", width="medium"),
            "description": st.column_config.TextColumn("Description", width="large"),
            "source_ip": "Source IP",
            "destination_ip": "Destination IP",
            "hostname": "Hostname",
            "timestamp": st.column_config.DatetimeColumn("Detected (UTC)", format="YYYY-MM-DD HH:mm"),
            "severity": "Severity",
            "classification": "Classification",
            "status": "Investigation status",
        },
    )
    st.caption(f"Showing {len(filtered):,} of {len(alerts):,} alert(s). All timestamps are displayed in UTC.")
    if filtered.empty:
        st.info("No alerts match the current search and filters.")
        return

    select_col, metric_col = st.columns([2, 1])
    with select_col:
        selected_id = st.selectbox(
            "Select an alert to investigate",
            filtered["alert_id"].astype(str).tolist(),
            key="alert_management_selected_id",
        )
    with metric_col:
        st.metric("Matching alerts", f"{len(filtered):,}")
    if st.button("Open selected alert for investigation", type="primary", use_container_width=True):
        st.session_state["investigating_alert_id"] = selected_id
        st.session_state["active_page"] = "Alert Investigation"
        st.rerun()


def render_alert_investigation() -> None:
    """Render a focused workspace for the selected alert and incident hand-off."""
    page_header("Alert Investigation", "Inspect evidence, record findings and create or update an incident")
    _render_analyst_identity()
    alerts = get_alerts()
    if alerts.empty:
        st.info("There are no alerts to investigate. Import alerts from Alert Management first.")
        return

    alerts = _prepare_alert_table(alerts)
    alert_ids = alerts["alert_id"].astype(str).tolist()
    stored_selection = st.session_state.get("investigating_alert_id")
    default_index = alert_ids.index(stored_selection) if stored_selection in alert_ids else 0
    selected_id = st.selectbox(
        "Alert under investigation",
        alert_ids,
        index=default_index,
        key="investigation_selected_alert_id",
    )
    st.session_state["investigating_alert_id"] = selected_id
    _render_alert_details(selected_id)


def render_alert_triage(page_title: str = "Alert Management") -> None:
    """Compatibility entry point for the two separate alert workflow pages."""
    if page_title.strip().lower() == "alert investigation":
        render_alert_investigation()
    else:
        render_alert_management()
