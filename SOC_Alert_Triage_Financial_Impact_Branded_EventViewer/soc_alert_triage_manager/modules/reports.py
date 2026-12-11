"""Data-driven PDF incident reports and the Streamlit report download page."""
from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
from xml.sax.saxutils import escape
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from config import APP_NAME, APP_SUBTITLE
from modules.database import (
    get_case,
    get_case_alerts,
    get_case_notes,
    get_case_timeline,
    get_cases,
    get_financial_assessment,
    get_setting,
)
from modules.utils import display_timestamp, money, scenario_breakdown


# Page palette is intentionally restrained and print-friendly.
NAVY = colors.HexColor("#101C35")
DARK_BLUE = colors.HexColor("#1D3152")
CYAN = colors.HexColor("#087F98")
PALE_BLUE = colors.HexColor("#EAF3F7")
PALE_GREY = colors.HexColor("#F4F6F9")
GRID = colors.HexColor("#D5DEE8")
TEXT = colors.HexColor("#26334A")
MUTED = colors.HexColor("#68758B")
WHITE = colors.white
SCENARIO_HOURS = (2, 8, 24)


def _safe_text(value: Any, blank: str = "—") -> str:
    if value is None:
        return blank
    # Pandas can surface SQL NULLs as NaN/NA in DataFrame rows.
    if isinstance(value, float) and value != value:
        return blank
    if type(value).__name__ in {"NAType", "NaTType"}:
        return blank
    text = str(value).strip()
    return text if text else blank


def _paragraph(value: Any, style: ParagraphStyle, blank: str = "—") -> Paragraph:
    """Create escaped Paragraph text so imported data cannot inject report markup."""
    text = escape(_safe_text(value, blank=blank)).replace("\r\n", "\n").replace("\n", "<br/>")
    return Paragraph(text, style)


def _report_timestamp(value: Any) -> str:
    """Render valid timestamps in UTC and clearly identify missing/invalid ones."""
    if value is None or not str(value).strip():
        return "Timestamp unavailable"
    raw = str(value).strip()
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    except (TypeError, ValueError, OverflowError):
        return f"Invalid timestamp: {raw}"


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "SOCReportTitle", parent=base["Title"], fontName="Helvetica-Bold", fontSize=21,
            leading=25, alignment=TA_LEFT, textColor=NAVY, spaceAfter=4,
        ),
        "subtitle": ParagraphStyle(
            "SOCReportSubtitle", parent=base["Normal"], fontName="Helvetica", fontSize=8.5,
            leading=11, textColor=MUTED, spaceAfter=2,
        ),
        "case_title": ParagraphStyle(
            "SOCReportCaseTitle", parent=base["Heading1"], fontName="Helvetica-Bold",
            fontSize=16, leading=19, textColor=NAVY, spaceBefore=8, spaceAfter=8,
        ),
        "section": ParagraphStyle(
            "SOCReportSection", parent=base["Heading2"], fontName="Helvetica-Bold",
            fontSize=11.5, leading=14, textColor=CYAN, spaceBefore=13, spaceAfter=6,
            keepWithNext=True,
        ),
        "subsection": ParagraphStyle(
            "SOCReportSubsection", parent=base["Heading3"], fontName="Helvetica-Bold",
            fontSize=9.5, leading=12, textColor=DARK_BLUE, spaceBefore=8, spaceAfter=5,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "SOCReportBody", parent=base["BodyText"], fontName="Helvetica", fontSize=8.2,
            leading=11.2, textColor=TEXT, spaceAfter=3,
        ),
        "small": ParagraphStyle(
            "SOCReportSmall", parent=base["BodyText"], fontName="Helvetica", fontSize=7.1,
            leading=9.2, textColor=TEXT,
        ),
        "table_header": ParagraphStyle(
            "SOCReportTableHeader", parent=base["BodyText"], fontName="Helvetica-Bold",
            fontSize=6.7, leading=8, textColor=WHITE,
        ),
        "table_cell": ParagraphStyle(
            "SOCReportTableCell", parent=base["BodyText"], fontName="Helvetica",
            fontSize=6.5, leading=8.2, textColor=TEXT,
        ),
        "table_cell_small": ParagraphStyle(
            "SOCReportTableCellSmall", parent=base["BodyText"], fontName="Helvetica",
            fontSize=6.1, leading=7.5, textColor=TEXT,
        ),
        "muted": ParagraphStyle(
            "SOCReportMuted", parent=base["BodyText"], fontName="Helvetica-Oblique",
            fontSize=7.3, leading=9.3, textColor=MUTED,
        ),
    }


def _table(
    rows: list[list[Any]],
    col_widths: list[float],
    *,
    repeat_rows: int = 1,
    font_size: float = 7.5,
    highlight_last: bool = False,
) -> Table:
    table = Table(rows, colWidths=col_widths, repeatRows=repeat_rows, hAlign="LEFT")
    commands: list[tuple[Any, ...]] = [
        ("BACKGROUND", (0, 0), (-1, 0), DARK_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), font_size),
        ("GRID", (0, 0), (-1, -1), 0.35, GRID),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, PALE_GREY]),
    ]
    if highlight_last and len(rows) > 1:
        commands.extend([
            ("BACKGROUND", (0, -1), (-1, -1), PALE_BLUE),
            ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
            ("LINEABOVE", (0, -1), (-1, -1), 0.8, CYAN),
        ])
    table.setStyle(TableStyle(commands))
    return table


def _page_footer(page_canvas: canvas.Canvas, doc: SimpleDocTemplate) -> None:
    page_canvas.saveState()
    page_width, _ = doc.pagesize
    page_canvas.setStrokeColor(GRID)
    page_canvas.setLineWidth(0.5)
    page_canvas.line(doc.leftMargin, 11 * mm, page_width - doc.rightMargin, 11 * mm)
    page_canvas.setFont("Helvetica", 7)
    page_canvas.setFillColor(MUTED)
    page_canvas.drawString(doc.leftMargin, 7 * mm, APP_NAME)
    page_canvas.drawRightString(page_width - doc.rightMargin, 7 * mm, f"Page {doc.page}")
    page_canvas.restoreState()


def _case_summary_table(case: dict[str, Any], alert_count: int, styles: dict[str, ParagraphStyle]) -> Table:
    closed_at = case.get("closed_at")
    rows = [
        ["Incident case ID", _paragraph(case.get("case_id"), styles["body"]), "Status", _paragraph(case.get("status"), styles["body"])],
        ["Case owner", _paragraph(case.get("owner"), styles["body"]), "Priority", _paragraph(case.get("priority"), styles["body"])],
        ["Created", _paragraph(_report_timestamp(case.get("created_at")), styles["body"]), "Linked alerts", _paragraph(alert_count, styles["body"])],
        ["Last updated", _paragraph(_report_timestamp(case.get("updated_at")), styles["body"]), "Closed at", _paragraph(_report_timestamp(closed_at) if closed_at else "Not closed", styles["body"])],
    ]
    table = Table(rows, colWidths=[30 * mm, 82 * mm, 25 * mm, 82 * mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), PALE_BLUE),
        ("BACKGROUND", (2, 0), (2, -1), PALE_BLUE),
        ("TEXTCOLOR", (0, 0), (0, -1), CYAN),
        ("TEXTCOLOR", (2, 0), (2, -1), CYAN),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.4, GRID),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return table


def _build_alert_table(alerts, styles: dict[str, ParagraphStyle]) -> Table | None:
    if alerts.empty:
        return None

    headers = ["Alert ID", "Timestamp", "Source", "Host", "Username", "Source IP", "Destination IP", "Event type", "Description", "Severity", "Classification", "Status"]
    rows: list[list[Any]] = [[_paragraph(label, styles["table_header"]) for label in headers]]
    for _, alert in alerts.iterrows():
        host = alert.get("host") or alert.get("hostname") or ""
        source = alert.get("source") or ""
        timestamp = _report_timestamp(alert.get("timestamp"))
        rows.append([
            _paragraph(alert.get("alert_id"), styles["table_cell_small"]),
            _paragraph(timestamp, styles["table_cell_small"]),
            _paragraph(source, styles["table_cell_small"]),
            _paragraph(host, styles["table_cell_small"]),
            _paragraph(alert.get("username"), styles["table_cell_small"]),
            _paragraph(alert.get("source_ip"), styles["table_cell_small"]),
            _paragraph(alert.get("destination_ip"), styles["table_cell_small"]),
            _paragraph(alert.get("event_type") or alert.get("title"), styles["table_cell_small"]),
            _paragraph(alert.get("description"), styles["table_cell_small"]),
            _paragraph(alert.get("severity"), styles["table_cell_small"]),
            _paragraph(alert.get("classification"), styles["table_cell_small"]),
            _paragraph(alert.get("status"), styles["table_cell_small"]),
        ])

    # Landscape A4 content width is approximately 269 mm. The table columns total 252 mm.
    widths = [
        20 * mm, 22 * mm, 17 * mm, 20 * mm, 18 * mm, 18 * mm,
        20 * mm, 22 * mm, 34 * mm, 15 * mm, 22 * mm, 24 * mm,
    ]
    return _table(rows, widths, repeat_rows=1, font_size=6.2)


def _financial_story(assessment: dict[str, Any], currency: str, styles: dict[str, ParagraphStyle]) -> list[Any]:
    employees = int(assessment.get("employees") or 0)
    employee_hourly_cost = float(assessment.get("employee_hourly_cost") or 0)
    downtime_hours = float(assessment.get("downtime_hours") or 0)
    service_cost_per_hour = float(assessment.get("service_cost_per_hour") or 0)
    incident_response_cost = float(assessment.get("incident_response_cost") or 0)
    recovery_cost = float(assessment.get("recovery_cost") or 0)
    affected_records = int(assessment.get("affected_records") or 0)
    cost_per_record = float(assessment.get("cost_per_record") or 0)
    inputs = {
        "employees": employees,
        "employee_hourly_cost": employee_hourly_cost,
        "service_cost_per_hour": service_cost_per_hour,
        "incident_response_cost": incident_response_cost,
        "recovery_cost": recovery_cost,
        "affected_records": affected_records,
        "cost_per_record": cost_per_record,
    }

    selected_hours = int(assessment.get("report_scenario_hours") or 8)
    if selected_hours not in SCENARIO_HOURS:
        selected_hours = 8
    selected_result = scenario_breakdown(inputs, selected_hours)
    current_result = scenario_breakdown(inputs, downtime_hours)

    body_style = styles["table_cell"]
    header = [_paragraph("Assessment input", styles["table_header"]), _paragraph("Saved value", styles["table_header"])]
    input_rows = [header]
    inputs_to_show = [
        ("Affected employees", f"{employees:,}"),
        ("Average employee cost per hour", money(employee_hourly_cost, currency)),
        ("Estimated downtime", f"{downtime_hours:,.2f} hours"),
        ("Service / business cost per hour", money(service_cost_per_hour, currency)),
        ("Estimated incident response cost", money(incident_response_cost, currency)),
        ("Estimated recovery cost", money(recovery_cost, currency)),
        ("Potentially affected records", f"{affected_records:,}"),
        ("Shared cost per affected record", money(cost_per_record, currency)),
    ]
    input_rows.extend([[_paragraph(label, body_style), _paragraph(value, body_style)] for label, value in inputs_to_show])

    breakdown_rows = [[
        _paragraph("Cost component", styles["table_header"]),
        _paragraph("Calculation", styles["table_header"]),
        _paragraph("Estimated amount", styles["table_header"]),
    ]]
    breakdown_rows.extend([
        [
            _paragraph("Workforce cost", body_style),
            _paragraph(f"{employees:,} employees × {money(employee_hourly_cost, currency)} / hour × {downtime_hours:,.2f} hours", body_style),
            _paragraph(money(current_result["workforce_cost"], currency), body_style),
        ],
        [
            _paragraph("Service cost", body_style),
            _paragraph(f"{money(service_cost_per_hour, currency)} / hour × {downtime_hours:,.2f} hours", body_style),
            _paragraph(money(current_result["service_cost"], currency), body_style),
        ],
        [
            _paragraph("Incident response cost", body_style),
            _paragraph("Estimated investigation, specialist response, legal or notification costs", body_style),
            _paragraph(money(incident_response_cost, currency), body_style),
        ],
        [
            _paragraph("Recovery cost", body_style),
            _paragraph("Estimated recovery cost supplied for this incident", body_style),
            _paragraph(money(recovery_cost, currency), body_style),
        ],
        [
            _paragraph("Data exposure cost", body_style),
            _paragraph(f"{affected_records:,} records × {money(cost_per_record, currency)} per record", body_style),
            _paragraph(money(current_result["data_exposure_cost"], currency), body_style),
        ],
        [
            _paragraph("Total estimated impact", body_style),
            _paragraph("Workforce + service + incident response + recovery + data exposure", body_style),
            _paragraph(money(current_result["total_impact"], currency), body_style),
        ],
    ])

    scenario_rows = [[
        _paragraph("Downtime", styles["table_header"]),
        _paragraph("Workforce cost", styles["table_header"]),
        _paragraph("Service cost", styles["table_header"]),
        _paragraph("Incident response", styles["table_header"]),
        _paragraph("Recovery cost", styles["table_header"]),
        _paragraph("Data exposure cost", styles["table_header"]),
        _paragraph("Total estimated impact", styles["table_header"]),
    ]]
    scenario_results: dict[int, dict[str, float]] = {}
    for hours in SCENARIO_HOURS:
        result = scenario_breakdown(inputs, hours)
        scenario_results[hours] = result
        scenario_rows.append([
            _paragraph(f"{hours} hours", body_style),
            _paragraph(money(result["workforce_cost"], currency), body_style),
            _paragraph(money(result["service_cost"], currency), body_style),
            _paragraph(money(result["incident_response_cost"], currency), body_style),
            _paragraph(money(result["recovery_cost"], currency), body_style),
            _paragraph(money(result["data_exposure_cost"], currency), body_style),
            _paragraph(money(result["total_impact"], currency), body_style),
        ])

    story: list[Any] = [
        Paragraph("Financial Impact Assessment", styles["section"]),
        _paragraph(
            "Financial values are estimates based on synthetic or analyst-supplied information, not actual or verified financial losses.",
            styles["muted"],
        ),
        Spacer(1, 3 * mm),
        Paragraph("Saved assessment inputs", styles["subsection"]),
        _table(input_rows, [112 * mm, 133 * mm]),
        Spacer(1, 3 * mm),
        Paragraph("Calculation breakdown", styles["subsection"]),
        _table(breakdown_rows, [44 * mm, 145 * mm, 56 * mm], highlight_last=True),
        Spacer(1, 3 * mm),
        Paragraph("Downtime scenario comparison", styles["subsection"]),
        _table(scenario_rows, [24 * mm, 36 * mm, 35 * mm, 39 * mm, 35 * mm, 35 * mm, 41 * mm]),
        Spacer(1, 3 * mm),
        _paragraph(
            f"Selected report scenario: {selected_hours}-hour downtime. Estimated impact under this scenario: "
            f"{money(selected_result['total_impact'], currency)}. The currently saved assessment uses "
            f"{downtime_hours:,.2f} downtime hours and has an estimated total of {money(current_result['total_impact'], currency)}.",
            styles["body"],
        ),
    ]
    return story


def build_case_pdf(case_id: str) -> bytes:
    """Build a PDF from the same current SQLite records used by the case workspace."""
    case = get_case(case_id)
    if not case:
        raise ValueError("Incident case was not found.")

    currency = get_setting("currency", "USD") or "USD"
    alerts = get_case_alerts(case_id)
    notes = get_case_notes(case_id)
    timeline = get_case_timeline(case_id)
    assessment = get_financial_assessment(case_id)
    styles = _styles()

    buffer = BytesIO()
    page_size = landscape(A4)
    doc = SimpleDocTemplate(
        buffer,
        pagesize=page_size,
        rightMargin=14 * mm,
        leftMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=17 * mm,
        title=f"{case_id} - Incident Report",
        author=APP_NAME,
        subject=f"Security incident report for {case_id}",
    )

    generated_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    story: list[Any] = [
        Paragraph("SECURITY INCIDENT REPORT", styles["title"]),
        _paragraph(APP_NAME, styles["subtitle"]),
        _paragraph(APP_SUBTITLE, styles["subtitle"]),
        _paragraph(f"Generated: {display_timestamp(generated_at)}", styles["muted"]),
        Spacer(1, 4 * mm),
        _paragraph(case.get("title"), styles["case_title"]),
        _case_summary_table(case, len(alerts), styles),
        Paragraph("Incident Description", styles["section"]),
        _paragraph(case.get("description"), styles["body"], blank="No incident description has been recorded."),
    ]

    next_review_action = _safe_text(case.get("next_review_action"), blank="Not specified")
    story.extend([
        Paragraph("Next Review Action", styles["section"]),
        _paragraph(next_review_action, styles["body"]),
        Paragraph("Containment Actions", styles["section"]),
        _paragraph(
            case.get("containment_actions"), styles["body"],
            blank="No containment actions have been recorded.",
        ),
        Paragraph("Remediation Actions", styles["section"]),
        _paragraph(
            case.get("remediation_actions"), styles["body"],
            blank="No remediation actions have been recorded.",
        ),
    ])

    story.append(Paragraph("Associated Security Alerts", styles["section"]))
    alert_table = _build_alert_table(alerts, styles)
    if alert_table is not None:
        story.append(alert_table)
    else:
        story.append(_paragraph("No security alerts are currently linked to this incident.", styles["body"]))

    # Do not create empty headings or empty tables for sections with no saved records.
    if notes:
        story.append(Paragraph("Investigation Notes", styles["section"]))
        for note in notes:
            note_prefix = (
                f"{_report_timestamp(note.get('created_at'))} · "
                f"{_safe_text(note.get('author'), blank='Analyst unavailable')}: "
            )
            story.append(_paragraph(note_prefix + _safe_text(note.get("note"), blank="Note unavailable"), styles["small"]))
            story.append(Spacer(1, 1.5 * mm))

    if timeline:
        story.append(Paragraph("Chronological Incident Timeline", styles["section"]))
        timeline_rows = [[
            _paragraph("Timestamp", styles["table_header"]),
            _paragraph("Event", styles["table_header"]),
            _paragraph("Analyst / actor", styles["table_header"]),
            _paragraph("Details", styles["table_header"]),
            _paragraph("Source", styles["table_header"]),
        ]]
        for event in timeline:
            timestamp_label = "Timestamp unavailable" if event.get("timestamp_missing") else _report_timestamp(event.get("created_at"))
            timeline_rows.append([
                _paragraph(timestamp_label, styles["table_cell"]),
                _paragraph(event.get("event_type"), styles["table_cell"]),
                _paragraph(event.get("actor"), styles["table_cell"]),
                _paragraph(event.get("description"), styles["table_cell"]),
                _paragraph(event.get("source"), styles["table_cell"]),
            ])
        story.append(_table(timeline_rows, [48 * mm, 42 * mm, 40 * mm, 125 * mm, 30 * mm]))

    if assessment:
        # Start the financial assessment on a clean page so its heading is not
        # stranded at the bottom of the timeline page.
        story.append(PageBreak())
        story.extend(_financial_story(assessment, currency, styles))
    else:
        story.extend([
            Paragraph("Financial Impact Assessment", styles["section"]),
            _paragraph(
                "No financial assessment has been saved for this incident. No cost breakdown or scenario values are available yet.",
                styles["body"],
            ),
        ])

    doc.build(story, onFirstPage=_page_footer, onLaterPages=_page_footer)
    return buffer.getvalue()


def render_reports() -> None:
    """Render the Streamlit report page; imports stay local for testable PDF generation."""
    import streamlit as st
    from modules.ui import page_header, section_heading

    page_header("Incident Reports", "Generate print-ready PDF reports from saved incident records")
    cases = get_cases()
    if cases.empty:
        st.info("No incident cases are available to report on.")
        return

    section_heading("Generate Case Report", "The report is compiled from the selected case's current SQLite records")
    case_id = st.selectbox("Select incident case", cases["case_id"].astype(str).tolist(), key="report_case_id")
    case = get_case(case_id)
    if not case:
        st.error("The selected incident case could not be found.")
        return

    alerts = get_case_alerts(case_id)
    notes = get_case_notes(case_id)
    assessment = get_financial_assessment(case_id)
    summary_cols = st.columns(4)
    summary_cols[0].metric("Case status", case.get("status") or "—")
    summary_cols[1].metric("Linked alerts", len(alerts))
    summary_cols[2].metric("Investigation notes", len(notes))
    if assessment:
        currency = get_setting("currency", "USD") or "USD"
        summary_cols[3].metric("Estimated financial impact", money(assessment.get("total_impact", 0), currency))
        selected_hours = int(assessment.get("report_scenario_hours") or 8)
        st.caption(f"The report will highlight the saved {selected_hours}-hour downtime scenario.")
    else:
        summary_cols[3].metric("Financial assessment", "Not recorded")

    st.markdown(f"**{case.get('title') or 'Untitled incident'}** · Owner: {case.get('owner') or '—'}")
    st.caption(f"Next review action: {case.get('next_review_action') or 'Not specified'}")
    try:
        pdf_bytes = build_case_pdf(case_id)
        if not pdf_bytes.startswith(b"%PDF"):
            raise RuntimeError("The generated file did not have a valid PDF signature.")
        st.download_button(
            "Generate and download PDF report",
            data=pdf_bytes,
            file_name=f"{case_id}_incident_report.pdf",
            mime="application/pdf",
            type="primary",
            use_container_width=True,
        )
    except Exception as exc:
        st.error(f"Could not generate the PDF report: {exc}")
