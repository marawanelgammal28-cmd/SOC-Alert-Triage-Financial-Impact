"""End-to-end data-layer QA checks for the 17 requested SOC workflows.

These tests exercise the same parsers, SQLite operations, filter function,
financial calculator, timeline builder and PDF builder that the Streamlit UI uses.
They do not simulate clicks in a real browser.
"""
from __future__ import annotations

import csv
import io
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from pypdf import PdfReader

from modules import database
from modules.utils import (
    filter_alert_dataframe,
    parse_triage_alert_upload,
    scenario_breakdown,
)
from modules.reports import build_case_pdf

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_CSV = PROJECT_ROOT / "data" / "sample_alerts.csv"
SAMPLE_JSON = PROJECT_ROOT / "data" / "sample_alerts.json"


class Upload:
    def __init__(self, name: str, payload: bytes):
        self.name = name
        self._payload = payload

    def getvalue(self) -> bytes:
        return self._payload


class TestRequestedSOCWorkflows(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = database.DB_PATH
        database.DB_PATH = Path(self.temp_dir.name) / "qa-soc.db"
        database.init_db()

    def tearDown(self):
        database.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def csv_payload(self) -> bytes:
        return SAMPLE_CSV.read_bytes()

    def json_payload(self) -> bytes:
        return SAMPLE_JSON.read_bytes()

    def assessment_values(self, **overrides):
        values = {
            "employees": 10,
            "employee_hourly_cost": 25,
            "downtime_hours": 4,
            "service_cost_per_hour": 100,
            "recovery_cost": 500,
            "affected_records": 200,
            "report_scenario_hours": 24,
        }
        values.update(overrides)
        return values

    def create_three_alert_case(self) -> str:
        case_id = database.create_case(
            title="Synthetic multi-alert incident",
            description="Correlated endpoint and identity events for QA verification.",
            owner="QA Incident Owner",
            status="Open",
            alert_ids=["ALT-1001", "ALT-1002", "ALT-1003"],
            priority="High",
            analyst="QA Analyst",
            next_review_action="Review correlated telemetry at the next shift handover.",
        )
        for alert_id in ["ALT-1001", "ALT-1002", "ALT-1003"]:
            database.update_alert(alert_id, {"exposure_status": "Confirmed"}, analyst="QA Analyst")
        return case_id

    def pdf_text(self, payload: bytes) -> tuple[str, int]:
        reader = PdfReader(io.BytesIO(payload))
        return "\n".join(page.extract_text() or "" for page in reader.pages), len(reader.pages)

    # QA-01
    def test_qa01_valid_csv_import(self):
        rows, errors = parse_triage_alert_upload(Upload("sample_alerts.csv", self.csv_payload()))
        self.assertFalse(errors)
        self.assertEqual(len(rows), 20)
        inserted, skipped = database.insert_alerts(rows, analyst="QA CSV Analyst", source_filename="sample_alerts.csv")
        self.assertEqual((inserted, skipped), (20, 0))
        self.assertEqual(database.get_alert("ALT-DEMO-001")["host"], "WS-OPS-045")

    # QA-02
    def test_qa02_valid_json_import(self):
        rows, errors = parse_triage_alert_upload(Upload("sample_alerts.json", self.json_payload()))
        self.assertFalse(errors)
        self.assertEqual(len(rows), 20)
        inserted, skipped = database.insert_alerts(rows, analyst="QA JSON Analyst", source_filename="sample_alerts.json")
        self.assertEqual((inserted, skipped), (20, 0))
        self.assertEqual(database.get_alert("ALT-DEMO-020")["source"], rows[-1]["source"])

    # QA-03
    def test_qa03_missing_required_column_is_rejected(self):
        source_rows = list(csv.DictReader(io.StringIO(self.csv_payload().decode("utf-8"))))
        reduced_fields = [field for field in source_rows[0] if field != "severity_hint"]
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=reduced_fields)
        writer.writeheader()
        writer.writerows({field: row.get(field, "") for field in reduced_fields} for row in source_rows)
        records, errors = parse_triage_alert_upload(Upload("missing_column.csv", output.getvalue().encode()))
        self.assertFalse(records)
        self.assertTrue(any("severity_hint" in error for error in errors))

    # QA-04
    def test_qa04_duplicate_alert_ids_are_skipped(self):
        rows, errors = parse_triage_alert_upload(Upload("sample_alerts.csv", self.csv_payload()))
        self.assertFalse(errors)
        inserted, skipped = database.insert_alerts([rows[0], rows[0]], analyst="QA Duplicate Analyst")
        self.assertEqual((inserted, skipped), (1, 1))
        with database.connection_scope() as conn:
            count = conn.execute("SELECT COUNT(*) FROM alerts WHERE alert_id=?", (rows[0]["alert_id"],)).fetchone()[0]
        self.assertEqual(count, 1)

    # QA-05
    def test_qa05_filter_alerts_by_host(self):
        alerts = database.get_alerts()
        selected_host = "VPN-GW-01"
        filtered = filter_alert_dataframe(alerts, hosts=[selected_host])
        self.assertGreater(len(filtered), 0)
        self.assertEqual(set(filtered["host"].tolist()), {selected_host})

    # QA-06
    def test_qa06_filter_alerts_by_severity(self):
        alerts = database.get_alerts()
        filtered = filter_alert_dataframe(alerts, severities=["Critical"])
        self.assertGreater(len(filtered), 0)
        self.assertEqual(set(filtered["severity"].tolist()), {"Critical"})
        self.assertEqual(len(filtered), int((alerts["severity"] == "Critical").sum()))

    # QA-07
    def test_qa07_change_alert_classification(self):
        result = database.update_alert(
            "ALT-1001", {"classification": "True Positive"}, analyst="QA Classification Analyst"
        )
        self.assertTrue(result)
        saved = database.get_alert("ALT-1001")
        self.assertEqual(saved["classification"], "True Positive")
        self.assertTrue(any(
            row["field_name"] == "classification" and row["analyst"] == "QA Classification Analyst"
            for row in database.get_alert_history("ALT-1001")
        ))

    # QA-08
    def test_qa08_save_investigation_note(self):
        note = "Correlated the authentication alert with the workstation logon event."
        database.update_alert("ALT-1002", {}, analyst="QA Note Analyst", note=note)
        notes = database.get_alert_notes("ALT-1002")
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0]["note"], note)
        self.assertEqual(notes[0]["analyst"], "QA Note Analyst")
        self.assertTrue(notes[0]["created_at"])

    # QA-09
    def test_qa09_saved_information_survives_application_restart(self):
        database.update_alert(
            "ALT-1003", {"classification": "False Positive", "severity": "Low"},
            analyst="QA Persistence Analyst", note="Approved scanner activity confirmed.",
        )
        before = database.get_alert("ALT-1003")
        # Start a separate Python process against the same SQLite file to verify
        # persistence across an application-process restart, not just a new connection.
        script = (
            "import json, sys; from pathlib import Path; from modules import database; "
            "database.DB_PATH=Path(sys.argv[1]); database.init_db(); "
            "row=database.get_alert('ALT-1003'); notes=database.get_alert_notes('ALT-1003'); "
            "print(json.dumps({'classification':row['classification'],'severity':row['severity'],'note':notes[0]['note']}))"
        )
        result = subprocess.run(
            [sys.executable, "-c", script, str(database.DB_PATH)],
            cwd=PROJECT_ROOT, capture_output=True, text=True, check=True,
        )
        reopened = json.loads(result.stdout.strip().splitlines()[-1])
        self.assertEqual(reopened["classification"], before["classification"])
        self.assertEqual(reopened["severity"], before["severity"])
        self.assertEqual(reopened["note"], "Approved scanner activity confirmed.")

    # QA-10
    def test_qa10_create_case_with_three_linked_alerts(self):
        case_id = self.create_three_alert_case()
        case = database.get_case(case_id)
        linked = database.get_case_alerts(case_id)
        self.assertTrue(case_id.startswith("INC-"))
        self.assertEqual(case["title"], "Synthetic multi-alert incident")
        self.assertEqual(set(linked["alert_id"].tolist()), {"ALT-1001", "ALT-1002", "ALT-1003"})
        self.assertEqual(len(linked), 3)

    # QA-11
    def test_qa11_incident_timeline_is_chronological(self):
        case_id = self.create_three_alert_case()
        database.update_alert(
            "ALT-1001", {"classification": "True Positive", "severity": "High"},
            analyst="QA Timeline Analyst", note="Endpoint evidence reviewed.",
        )
        database.add_case_note(case_id, "Containment validation started.", "QA Case Analyst")
        database.set_case_status(case_id, "In Progress", "QA Case Analyst")
        timeline = database.get_case_timeline(case_id)
        timestamps = [event["sort_timestamp"] for event in timeline if not event["timestamp_missing"]]
        self.assertEqual(timestamps, sorted(timestamps))
        event_names = {event["event_type"] for event in timeline}
        self.assertTrue({"Case created", "Alert detected", "Alert classification changed", "Alert severity changed",
                         "Alert investigation note", "Investigation note", "Case status changed"}.issubset(event_names))
        self.assertEqual(sum(event["event_type"] == "Alert linked" for event in timeline), 3)

    # QA-12
    def test_qa12_update_incident_case_status(self):
        case_id = self.create_three_alert_case()
        database.set_case_status(case_id, "In Progress", "QA Status Analyst")
        self.assertEqual(database.get_case(case_id)["status"], "In Progress")
        self.assertTrue(any(event["event_type"] == "Case status changed" for event in database.get_case_timeline(case_id)))

    # QA-13
    def test_qa13_calculate_financial_impact(self):
        case_id = self.create_three_alert_case()
        database.save_settings({"cost_per_record": 2.5})
        database.save_financial_assessment(case_id, self.assessment_values(), analyst="QA Financial Analyst")
        saved = database.get_financial_assessment(case_id)
        self.assertEqual(saved["workforce_cost"], 1000.0)
        self.assertEqual(saved["service_cost"], 400.0)
        self.assertEqual(saved["recovery_cost"], 500.0)
        self.assertEqual(saved["data_exposure_cost"], 500.0)
        self.assertEqual(saved["total_impact"], 2400.0)

    # QA-14
    def test_qa14_compare_2_8_24_hour_scenarios(self):
        case_id = self.create_three_alert_case()
        database.save_settings({"cost_per_record": 2.5})
        database.save_financial_assessment(case_id, self.assessment_values(), analyst="QA Scenario Analyst")
        values = {**self.assessment_values(), "cost_per_record": 2.5}
        outcomes = {hours: scenario_breakdown(values, hours) for hours in (2, 8, 24)}
        self.assertEqual([outcomes[h]["total_impact"] for h in (2, 8, 24)], [1700.0, 3800.0, 9400.0])
        self.assertEqual({outcomes[h]["recovery_cost"] for h in outcomes}, {500.0})
        self.assertEqual({outcomes[h]["data_exposure_cost"] for h in outcomes}, {500.0})

    # QA-15
    def test_qa15_financial_calculation_matches_independent_manual_calculation(self):
        case_id = self.create_three_alert_case()
        rate = Decimal("2.50")
        values = self.assessment_values()
        database.save_settings({"cost_per_record": str(rate)})
        database.save_financial_assessment(case_id, values, analyst="QA Manual Check")
        saved = database.get_financial_assessment(case_id)
        workforce = Decimal("10") * Decimal("25") * Decimal("4")
        service = Decimal("100") * Decimal("4")
        recovery = Decimal("500")
        exposure = Decimal("200") * rate
        manual_total = workforce + service + recovery + exposure
        self.assertEqual(Decimal(str(saved["workforce_cost"])), workforce)
        self.assertEqual(Decimal(str(saved["service_cost"])), service)
        self.assertEqual(Decimal(str(saved["recovery_cost"])), recovery)
        self.assertEqual(Decimal(str(saved["data_exposure_cost"])), exposure)
        self.assertEqual(Decimal(str(saved["total_impact"])), manual_total)

    # QA-16
    def test_qa16_export_pdf_incident_report(self):
        case_id = self.create_three_alert_case()
        database.save_settings({"currency": "USD", "cost_per_record": 2.5})
        database.save_financial_assessment(case_id, self.assessment_values(), analyst="QA PDF Analyst")
        payload = build_case_pdf(case_id)
        self.assertTrue(payload.startswith(b"%PDF-"))
        reader = PdfReader(io.BytesIO(payload))
        self.assertGreaterEqual(len(reader.pages), 2)
        self.assertTrue(all((page.extract_text() or "").strip() for page in reader.pages))

    # QA-17
    def test_qa17_pdf_matches_saved_case_alert_note_timeline_and_financial_data(self):
        case_id = self.create_three_alert_case()
        database.update_alert(
            "ALT-1001", {"classification": "True Positive", "severity": "High"},
            analyst="QA PDF Review", note="Evidence package hash and event sequence reviewed.",
        )
        database.add_case_note(case_id, "Containment remains in validation.", "QA Incident Owner")
        database.save_settings({"currency": "USD", "cost_per_record": 2.5})
        database.save_financial_assessment(case_id, self.assessment_values(), analyst="QA Financial Owner")
        case = database.get_case(case_id)
        linked = database.get_case_alerts(case_id)
        saved_financial = database.get_financial_assessment(case_id)
        pdf, page_count = self.pdf_text(build_case_pdf(case_id))
        pdf = " ".join(pdf.split())  # Normalize PDF line wrapping before exact content comparisons.

        # Compare report text against current app data-layer values rather than fixtures.
        self.assertIn(case["case_id"], pdf)
        self.assertIn(case["title"], pdf)
        self.assertIn(case["description"], pdf)
        self.assertIn(case["owner"], pdf)
        self.assertIn(case["status"], pdf)
        for _, alert in linked.iterrows():
            for field in ("alert_id", "source", "host", "username", "source_ip", "event_type", "description", "severity", "classification"):
                value = str(alert.get(field) or "").strip()
                if value:
                    self.assertIn(value, pdf)
        self.assertIn("True Positive", pdf)
        self.assertIn("High", pdf)
        self.assertIn("Evidence package hash and event sequence reviewed.", pdf)
        self.assertIn("Containment remains in validation.", pdf)
        self.assertIn("Chronological Incident Timeline", pdf)
        self.assertIn("Next Review Action", pdf)
        self.assertIn("Review correlated telemetry at the next shift handover.", pdf)
        self.assertIn("Selected report scenario: 24-hour downtime", pdf)
        self.assertIn("Financial Impact Assessment", pdf)
        self.assertIn("USD 2,400.00", pdf)
        self.assertIn("USD 9,400.00", pdf)  # selected 24-hour scenario
        self.assertEqual(saved_financial["report_scenario_hours"], 24)
        for page_number in range(1, page_count + 1):
            self.assertIn(f"Page {page_number}", pdf)


if __name__ == "__main__":
    unittest.main()
