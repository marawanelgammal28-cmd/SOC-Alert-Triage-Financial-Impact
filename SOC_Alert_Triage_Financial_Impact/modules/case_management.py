"""SOC incident case management UI."""
from __future__ import annotations

import streamlit as st

from config import CASE_PRIORITIES, CASE_STATUSES
from modules.database import (
    add_case_note,
    create_case,
    get_alerts,
    get_case,
    get_case_alerts,
    get_case_notes,
    get_case_timeline,
    get_cases,
    get_setting,
    set_case_status,
    update_case,
)
from modules.ui import page_header, section_heading
from modules.financial_impact import render_case_financial_assessment
from modules.utils import display_timestamp


def _analyst_name(default: str = "SOC Analyst") -> str:
    value = st.session_state.get("triage_analyst") or default
    return str(value).strip() or "SOC Analyst"


def _case_table(case_df):
    section_heading("Case Register", f"{len(case_df):,} incident case(s)")
    visible = [
        "case_id", "title", "owner", "priority", "status",
        "linked_alert_count", "created_at", "updated_at",
    ]
    st.dataframe(
        case_df[visible],
        use_container_width=True,
        hide_index=True,
        column_config={
            "case_id": st.column_config.TextColumn("Case ID", width="small"),
            "title": st.column_config.TextColumn("Incident", width="large"),
            "owner": st.column_config.TextColumn("Owner"),
            "priority": st.column_config.TextColumn("Priority"),
            "status": st.column_config.TextColumn("Status"),
            "linked_alert_count": st.column_config.NumberColumn("Linked alerts", format="%d"),
            "created_at": st.column_config.TextColumn("Created"),
            "updated_at": st.column_config.TextColumn("Last updated"),
        },
    )


def _render_create_case(alert_ids: list[str], case_df) -> None:
    with st.expander("＋ Create a new incident case", expanded=case_df.empty):
        with st.form("create_case_form", clear_on_submit=True):
            title = st.text_input("Case title", placeholder="e.g. Suspected account compromise")
            description = st.text_area(
                "Case description",
                placeholder="Describe the incident, suspected scope and initial observations…",
                height=100,
            )
            columns = st.columns(3)
            with columns[0]:
                owner = st.text_input(
                    "Case owner",
                    value=get_setting("default_case_owner", "SOC Analyst") or "SOC Analyst",
                )
            with columns[1]:
                priority = st.selectbox("Priority", CASE_PRIORITIES, index=2)
            with columns[2]:
                status = st.selectbox("Initial status", CASE_STATUSES)
            next_review_action = st.text_area(
                "Next review action",
                placeholder="e.g. Validate endpoint isolation and review identity-provider logs by the next checkpoint…",
                height=70,
            )
            response_cols = st.columns(2)
            with response_cols[0]:
                containment_actions = st.text_area(
                    "Containment actions",
                    placeholder="Document actions taken to limit the incident's spread…",
                    height=85,
                )
            with response_cols[1]:
                remediation_actions = st.text_area(
                    "Remediation actions",
                    placeholder="Document restoration, removal and recovery actions…",
                    height=85,
                )
            selected_alerts = st.multiselect(
                "Associate alerts",
                options=alert_ids,
                help="Select one or more alerts. An alert can also be linked to another related case.",
            )
            analyst = st.text_input("Created by / analyst", value=_analyst_name(owner if owner else "SOC Analyst"))
            submitted = st.form_submit_button(
                "Create incident case",
                type="primary",
                use_container_width=True,
            )
        if submitted:
            if not title.strip() or not owner.strip():
                st.error("Case title and case owner are required.")
            else:
                try:
                    new_id = create_case(
                        title=title,
                        description=description,
                        owner=owner,
                        status=status,
                        alert_ids=selected_alerts,
                        priority=priority,
                        analyst=analyst,
                        next_review_action=next_review_action,
                        containment_actions=containment_actions,
                        remediation_actions=remediation_actions,
                    )
                    st.success(f"Created {new_id}. Case details and alert links are saved in SQLite.")
                    st.rerun()
                except (ValueError, RuntimeError) as exc:
                    st.error(f"The case could not be created: {exc}")
                except Exception as exc:
                    st.error(f"Unexpected error while creating the case: {exc}")


def _render_case_overview(case: dict, linked_df) -> None:
    section_heading(f"{case['case_id']} · {case['title']}", f"{case['status']} · {case.get('priority', 'Medium')} priority")
    metric_columns = st.columns(4)
    metric_columns[0].metric("Case owner", case["owner"])
    metric_columns[1].metric("Priority", case.get("priority", "Medium"))
    metric_columns[2].metric("Linked alerts", len(linked_df))
    metric_columns[3].metric("Created", display_timestamp(case.get("created_at")))
    st.write(case.get("description") or "No case description has been added.")
    st.markdown("**Next review action**")
    st.write(case.get("next_review_action") or "Not specified")
    action_cols = st.columns(2)
    with action_cols[0]:
        st.markdown("**Containment actions**")
        st.write(case.get("containment_actions") or "No containment actions recorded.")
    with action_cols[1]:
        st.markdown("**Remediation actions**")
        st.write(case.get("remediation_actions") or "No remediation actions recorded.")
    status_col, action_col = st.columns([3, 1])
    with status_col:
        st.caption(f"Last updated: {display_timestamp(case.get('updated_at'))}")
    with action_col:
        if case["status"] == "Closed":
            if st.button("↻ Reopen case", type="primary", use_container_width=True, key=f"reopen_{case['case_id']}"):
                try:
                    set_case_status(case["case_id"], "Open", _analyst_name(case["owner"]))
                    st.success("Case reopened.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
        else:
            if st.button("✓ Close case", use_container_width=True, key=f"close_{case['case_id']}"):
                try:
                    set_case_status(case["case_id"], "Closed", _analyst_name(case["owner"]))
                    st.success("Case closed.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))


def _render_linked_alerts(case_id: str, linked_df) -> None:
    section_heading("Linked Security Alerts", f"{len(linked_df)} associated alert(s)")
    if linked_df.empty:
        st.info("No alerts are currently linked to this case. Use Edit Case to associate alerts.")
        return
    columns = [
        "alert_id", "timestamp", "source", "event_type", "host", "username",
        "severity", "classification", "status", "source_ip", "description",
    ]
    available = [column for column in columns if column in linked_df.columns]
    st.dataframe(
        linked_df[available],
        use_container_width=True,
        hide_index=True,
        column_config={
            "alert_id": "Alert ID",
            "timestamp": "Detected (UTC)",
            "source": "Source",
            "event_type": "Event",
            "severity": "Severity",
            "classification": "Classification",
            "status": "Investigation status",
            "host": "Host",
            "username": "Username",
            "source_ip": "Source IP",
            "description": "Description",
        },
    )


def _render_edit_case(case: dict, alert_ids: list[str], linked_df) -> None:
    current_linked = linked_df["alert_id"].astype(str).tolist() if not linked_df.empty else []
    current_priority = case.get("priority") or "Medium"
    if current_priority not in CASE_PRIORITIES:
        current_priority = "Medium"
    current_status = case.get("status") if case.get("status") in CASE_STATUSES else "Open"
    with st.expander("✎ Edit case details and alert associations"):
        with st.form(f"edit_case_form_{case['case_id']}"):
            edit_title = st.text_input("Case title", value=case["title"])
            edit_description = st.text_area("Case description", value=case.get("description") or "", height=100)
            columns = st.columns(3)
            with columns[0]:
                edit_owner = st.text_input("Case owner", value=case["owner"])
            with columns[1]:
                edit_priority = st.selectbox("Priority", CASE_PRIORITIES, index=CASE_PRIORITIES.index(current_priority))
            with columns[2]:
                edit_status = st.selectbox("Case status", CASE_STATUSES, index=CASE_STATUSES.index(current_status))
            edit_next_review_action = st.text_area(
                "Next review action",
                value=case.get("next_review_action") or "",
                height=70,
                help="This action is displayed in the case workspace and included in the PDF report.",
            )
            response_cols = st.columns(2)
            with response_cols[0]:
                edit_containment_actions = st.text_area(
                    "Containment actions",
                    value=case.get("containment_actions") or "",
                    height=85,
                )
            with response_cols[1]:
                edit_remediation_actions = st.text_area(
                    "Remediation actions",
                    value=case.get("remediation_actions") or "",
                    height=85,
                )
            edit_alerts = st.multiselect(
                "Linked alerts",
                options=alert_ids,
                default=[value for value in current_linked if value in alert_ids],
                help="This case may share alerts with other cases. Removing an alert here only unlinks it from this case.",
            )
            analyst = st.text_input("Updated by / analyst", value=_analyst_name(case["owner"]), key=f"edit_analyst_{case['case_id']}")
            save_case = st.form_submit_button("Save case changes", type="primary", use_container_width=True)
        if save_case:
            if not edit_title.strip() or not edit_owner.strip():
                st.error("Case title and case owner are required.")
            else:
                try:
                    update_case(
                        case_id=case["case_id"],
                        title=edit_title,
                        description=edit_description,
                        owner=edit_owner,
                        status=edit_status,
                        alert_ids=edit_alerts,
                        priority=edit_priority,
                        analyst=analyst,
                        next_review_action=edit_next_review_action,
                        containment_actions=edit_containment_actions,
                        remediation_actions=edit_remediation_actions,
                    )
                    st.success(f"Updated {case['case_id']}. Changes and link history are saved.")
                    st.rerun()
                except (ValueError, RuntimeError) as exc:
                    st.error(f"Could not update the case: {exc}")
                except Exception as exc:
                    st.error(f"Unexpected error while updating the case: {exc}")


def _render_notes(case: dict) -> None:
    section_heading("Investigation Notes", "Each note is saved with the analyst and UTC timestamp")
    with st.form(f"add_case_note_form_{case['case_id']}", clear_on_submit=True):
        note_author = st.text_input("Analyst", value=_analyst_name(case["owner"]))
        note_text = st.text_area(
            "Investigation note",
            placeholder="Record evidence reviewed, analysis, containment actions or next steps…",
            height=100,
        )
        submitted = st.form_submit_button("＋ Add investigation note", type="primary")
    if submitted:
        try:
            add_case_note(case["case_id"], note_text, note_author)
            st.success("Investigation note saved to SQLite and added to the case timeline.")
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))

    notes = get_case_notes(case["case_id"])
    if notes:
        for note in notes:
            with st.container(border=True):
                st.markdown(f"**{note['author']}** · {display_timestamp(note.get('created_at'))}")
                st.write(note["note"])
    else:
        st.caption("No investigation notes have been recorded for this case.")


def _render_timeline(case_id: str) -> None:
    timeline = get_case_timeline(case_id)
    section_heading("Incident Timeline", f"{len(timeline)} chronological event(s)")
    if not timeline:
        st.info("No timeline activity is available for this case yet.")
        return

    for event in timeline:
        with st.container(border=True):
            time_col, event_col = st.columns([1.25, 4])
            with time_col:
                if event.get("timestamp_missing"):
                    st.warning("Timestamp unavailable")
                else:
                    st.caption(display_timestamp(event.get("created_at")))
                if event.get("alert_id"):
                    st.caption(event["alert_id"])
            with event_col:
                st.markdown(f"**{event['event_type']}**")
                st.write(event["description"])
                st.caption(f"Recorded by {event.get('actor') or 'System'} · Source: {event.get('source', 'case')}")


def render_case_management(page_title: str = "Incident Case Management") -> None:
    page_header(
        page_title,
        "Group related alerts, manage ownership and track investigations through a permanent audit timeline",
    )
    case_df = get_cases()
    alert_df = get_alerts()
    alert_ids = alert_df["alert_id"].astype(str).tolist() if not alert_df.empty else []

    _render_create_case(alert_ids, case_df)
    case_df = get_cases()
    if case_df.empty:
        st.info("No incident cases exist yet. Create a case to begin an investigation.")
        return

    _case_table(case_df)
    case_ids = case_df["case_id"].astype(str).tolist()
    current_selection = st.session_state.get("active_case_id")
    if current_selection not in case_ids:
        st.session_state["active_case_id"] = case_ids[0]
    selected_case_id = st.selectbox("Open incident case", case_ids, key="active_case_id")
    case = get_case(selected_case_id)
    if not case:
        st.error("The selected case could not be found. Refresh the application and try again.")
        return

    linked_df = get_case_alerts(selected_case_id)
    st.markdown("---")
    _render_case_overview(case, linked_df)
    _render_linked_alerts(selected_case_id, linked_df)
    _render_edit_case(case, alert_ids, linked_df)
    _render_notes(case)
    st.markdown("---")
    with st.expander("Financial Impact Assessment", expanded=False):
        render_case_financial_assessment(selected_case_id, key_prefix="case_page_financial")
    st.markdown("---")
    _render_timeline(selected_case_id)
