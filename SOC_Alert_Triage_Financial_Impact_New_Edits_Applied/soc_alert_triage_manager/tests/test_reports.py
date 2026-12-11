"""PDF report content and case review-action persistence tests."""
from __future__ import annotations

import tempfile
import unittest
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader

from config import APP_NAME
from modules import database
from modules.reports import build_case_pdf


class TestIncidentPDFReports(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = database.DB_PATH
        database.DB_PATH = Path(self.temp_dir.name) / "reports-test.db"
        database.init_db()

    def tearDown(self):
        database.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def _pdf_text(self, pdf_bytes: bytes) -> str:
        reader = PdfReader(BytesIO(pdf_bytes))
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    def test_report_contains_case_alert_notes_timeline_financials_and_action(self):
        database.save_settings({"currency": "USD", "cost_per_record": 2.5})
        case_id = database.create_case(
            "Suspicious endpoint activity",
            "Investigate a synthetic endpoint alert cluster.",
            "Incident Owner",
            "In Progress",
            ["ALT-1001"],
            priority="High",
            analyst="Case Creator",
            next_review_action="Review endpoint telemetry and validate containment by the next shift.",
        )
        database.update_alert(
            "ALT-1001",
            {"classification": "True Positive", "severity": "Critical", "exposure_status": "Confirmed"},
            analyst="Triage Analyst",
            note="Synthetic malicious activity confirmed for report testing.",
        )
        database.add_case_note(case_id, "Preserve the endpoint evidence package.", "Incident Owner")
        database.save_financial_assessment(
            case_id,
            {
                "employees": 10,
                "employee_hourly_cost": 25,
                "downtime_hours": 4,
                "service_cost_per_hour": 100,
                "recovery_cost": 500,
                "affected_records": 200,
                "report_scenario_hours": 24,
            },
            analyst="Financial Analyst",
        )

        linked = database.get_case_alerts(case_id).iloc[0]
        pdf_bytes = build_case_pdf(case_id)
        self.assertTrue(pdf_bytes.startswith(b"%PDF"))
        text = self._pdf_text(pdf_bytes)

        expected_values = [
            APP_NAME,
            "SECURITY INCIDENT REPORT",
            case_id,
            "Suspicious endpoint activity",
            "Investigate a synthetic endpoint alert cluster.",
            "Incident Owner",
            "In Progress",
            "Next Review Action",
            "Review endpoint telemetry and validate containment by the next shift.",
            "ALT-1001",
            "True Positive",
            "Critical",
            "Preserve the endpoint evidence package.",
            "Synthetic malicious activity confirmed for report testing.",
            "Chronological Incident Timeline",
            "Alert classification changed",
            "Financial Impact Assessment",
            "Workforce cost",
            "Service cost",
            "Recovery cost",
            "Data exposure cost",
            "Total estimated impact",
            "2 hours",
            "8 hours",
            "24 hours",
            "24-hour downtime",
            "USD",
            "Page 1",
        ]
        for value in expected_values:
            with self.subTest(expected=value):
                self.assertIn(value, text)

        # Ensure the PDF is sourced from the database's alert identity fields.
        for field in ("source", "host", "username"):
            field_value = str(linked.get(field) or linked.get("hostname") or "").strip()
            if field_value:
                self.assertIn(field_value, text)

        self.assertGreaterEqual(len(PdfReader(BytesIO(pdf_bytes)).pages), 1)

    def test_report_without_optional_records_does_not_create_empty_sections(self):
        case_id = database.create_case(
            "Unassessed incident", "Initial observation only.", "SOC Analyst", "Open"
        )
        pdf_bytes = build_case_pdf(case_id)
        text = self._pdf_text(pdf_bytes)

        self.assertIn("No security alerts are currently linked", text)
        self.assertIn("No financial assessment has been saved", text)
        self.assertNotIn("Investigation Notes", text)
        # A newly created case has a real "Case created" timeline event, so
        # its timeline section is valid even when no additional activity exists.
        self.assertIn("Chronological Incident Timeline", text)
        self.assertIn("Case created", text)
        self.assertNotIn("Downtime scenario comparison", text)

    def test_next_review_action_is_persistent_and_audited(self):
        case_id = database.create_case(
            "Review action test", "Description", "Owner", "Open",
            next_review_action="Check EDR status after containment.",
        )
        self.assertEqual(
            database.get_case(case_id)["next_review_action"],
            "Check EDR status after containment.",
        )
        database.update_case(
            case_id, "Review action test", "Description", "Owner", "Open", [],
            next_review_action="Validate recovery and close the incident if clean.",
            analyst="Review Analyst",
        )
        database.init_db()
        saved = database.get_case(case_id)
        self.assertEqual(
            saved["next_review_action"],
            "Validate recovery and close the incident if clean.",
        )
        event_types = [event["event_type"] for event in database.get_case_timeline(case_id)]
        self.assertIn("Next review action updated", event_types)


if __name__ == "__main__":
    unittest.main()
