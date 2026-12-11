"""Regression tests for PDF-aligned incident workflow requirements."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pypdf import PdfReader
from io import BytesIO

from modules import database
from modules.reports import build_case_pdf


class TestPdfStructureFeatures(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = database.DB_PATH
        database.DB_PATH = Path(self.temp_dir.name) / "pdf-structure.db"
        database.init_db()

    def tearDown(self):
        database.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_incident_response_actions_persist_and_enter_timeline(self):
        case_id = database.create_case(
            title="Response action test",
            description="Testing containment and remediation storage.",
            owner="QA Analyst",
            status="Open",
            alert_ids=["ALT-1001"],
            priority="High",
            analyst="QA Analyst",
            containment_actions="Host isolated from the network.",
            remediation_actions="Malicious file removed and endpoint scanned.",
        )
        case = database.get_case(case_id)
        self.assertEqual(case["containment_actions"], "Host isolated from the network.")
        self.assertEqual(case["remediation_actions"], "Malicious file removed and endpoint scanned.")

        database.update_case(
            case_id=case_id,
            title=case["title"],
            description=case["description"],
            owner=case["owner"],
            status=case["status"],
            alert_ids=["ALT-1001"],
            priority=case["priority"],
            analyst="QA Analyst",
            containment_actions="Host isolated; affected credentials reset.",
            remediation_actions="Malicious file removed and endpoint rescanned.",
        )
        updated = database.get_case(case_id)
        self.assertEqual(updated["containment_actions"], "Host isolated; affected credentials reset.")
        self.assertEqual(updated["remediation_actions"], "Malicious file removed and endpoint rescanned.")
        timeline_types = [entry["event_type"] for entry in database.get_case_timeline(case_id)]
        self.assertIn("Containment actions updated", timeline_types)
        self.assertIn("Remediation actions updated", timeline_types)

    def test_dashboard_exposes_required_incident_queues_and_analytics(self):
        snapshot = database.get_dashboard_snapshot()
        kpis = snapshot["kpis"]
        self.assertIn("active_incidents", kpis)
        self.assertIn("awaiting_investigation", kpis)
        self.assertIn("incidents_awaiting_financial", kpis)
        self.assertGreaterEqual(kpis["incidents_awaiting_financial"], 0)
        self.assertEqual(sum(row["value"] for row in snapshot["incident_severity"]), kpis["total_cases"])
        self.assertEqual(sum(row["value"] for row in snapshot["incident_activity"]), kpis["total_cases"])
        self.assertIn("incident_categories", snapshot)
        self.assertIn("incident_systems", snapshot)
        self.assertIn("average_resolution_hours", kpis)

        case_id = database.create_case(
            title="Financial queue regression case",
            description="Used to verify the awaiting-assessment count.",
            owner="QA Analyst",
            status="Open",
            alert_ids=["ALT-1001"],
            analyst="QA Analyst",
        )
        database.update_alert("ALT-1001", {"exposure_status": "No Evidence"}, analyst="QA Analyst")
        before_save = database.get_dashboard_snapshot()["kpis"]["incidents_awaiting_financial"]
        database.save_financial_assessment(case_id, {
            "employees": 1,
            "employee_hourly_cost": 10,
            "downtime_hours": 1,
            "service_cost_per_hour": 0,
            "recovery_cost": 0,
            "affected_records": 0,
            "report_scenario_hours": 8,
        })
        after_save = database.get_dashboard_snapshot()
        self.assertEqual(
            after_save["kpis"]["incidents_awaiting_financial"],
            before_save - 1,
        )

    def test_pdf_report_contains_containment_and_remediation_actions(self):
        case_id = database.create_case(
            title="Incident report action test",
            description="Report test case.",
            owner="QA Analyst",
            status="Open",
            alert_ids=["ALT-1001"],
            priority="Critical",
            analyst="QA Analyst",
            containment_actions="Endpoint isolated and suspicious sessions revoked.",
            remediation_actions="System rebuilt and patched; services restored.",
        )
        database.update_alert("ALT-1001", {"exposure_status": "No Evidence"}, analyst="QA Analyst")
        database.save_financial_assessment(case_id, {
            "employees": 1,
            "employee_hourly_cost": 0,
            "downtime_hours": 0,
            "service_cost_per_hour": 0,
            "incident_response_cost": 125,
            "recovery_cost": 0,
            "affected_records": 0,
            "report_scenario_hours": 8,
        }, analyst="QA Analyst")
        pdf = build_case_pdf(case_id)
        reader = PdfReader(BytesIO(pdf))
        extracted = "\n".join(page.extract_text() or "" for page in reader.pages)
        self.assertIn("Containment Actions", extracted)
        self.assertIn("Endpoint isolated and suspicious sessions revoked.", extracted)
        self.assertIn("Remediation Actions", extracted)
        self.assertIn("System rebuilt and patched", extracted)
        self.assertIn("Destination IP", extracted)
        self.assertIn("Incident response cost", extracted)
        self.assertIn("125.00", extracted)


if __name__ == "__main__":
    unittest.main()
