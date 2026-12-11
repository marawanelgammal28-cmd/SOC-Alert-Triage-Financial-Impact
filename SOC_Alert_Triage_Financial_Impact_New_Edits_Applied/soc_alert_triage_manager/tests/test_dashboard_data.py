"""Integration tests for live dashboard data sourced from SQLite."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from modules import database


class TestDashboardSnapshot(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = database.DB_PATH
        database.DB_PATH = Path(self.temp_dir.name) / "dashboard-test.db"
        database.init_db()

    def tearDown(self):
        database.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_kpis_and_charts_are_based_on_sqlite_records(self):
        snapshot = database.get_dashboard_snapshot()
        self.assertEqual(snapshot["kpis"]["total_alerts"], 20)
        self.assertEqual(sum(row["value"] for row in snapshot["severity"]), 20)
        self.assertEqual(sum(row["value"] for row in snapshot["classification"]), 20)
        self.assertEqual(snapshot["kpis"]["active_cases"], 2)
        self.assertEqual(sum(row["value"] for row in snapshot["case_status"]), 3)

    def test_dashboard_reflects_alert_updates_without_caching(self):
        database.update_alert("ALT-1001", {"severity": "Low", "classification": "True Positive"})
        snapshot = database.get_dashboard_snapshot()
        self.assertEqual(snapshot["kpis"]["low"], 4)
        self.assertEqual(snapshot["kpis"]["true_positive"], 9)

    def test_financial_kpi_and_incident_chart_use_saved_assessments(self):
        cases = database.get_cases()
        case_id = str(cases.iloc[0]["case_id"])
        linked_alerts = database.get_case_alerts(case_id)
        alert_id = str(linked_alerts.iloc[0]["alert_id"])
        database.update_alert(alert_id, {"exposure_status": "Confirmed"}, analyst="Dashboard QA")
        database.save_settings({"cost_per_record": 5})
        database.save_financial_assessment(case_id, {
            "employees": 5,
            "employee_hourly_cost": 20,
            "downtime_hours": 2,
            "service_cost_per_hour": 100,
            "recovery_cost": 300,
            "affected_records": 10,
            "cost_per_record": 5,
        })
        snapshot = database.get_dashboard_snapshot()
        self.assertEqual(snapshot["kpis"]["financial_assessments"], 1)
        self.assertAlmostEqual(snapshot["kpis"]["financial_impact"], 750)
        self.assertEqual(len(snapshot["financial_by_case"]), 1)
        self.assertEqual(snapshot["financial_by_case"][0]["case_id"], case_id)

    def test_recent_activity_reflects_new_database_events(self):
        database.log_activity("Dashboard test event", "Verifying live audit trail.", "Test Analyst")
        snapshot = database.get_dashboard_snapshot()
        self.assertEqual(snapshot["recent_activity"][0]["event"], "Dashboard test event")

    def test_reference_dashboard_hourly_and_domain_charts_use_database_records(self):
        snapshot = database.get_dashboard_snapshot()
        self.assertEqual(sum(row["total"] for row in snapshot["hourly_activity"]), 20)
        self.assertEqual(sum(row["value"] for row in snapshot["domain_activity"]), 20)
        domains = {row["label"] for row in snapshot["domain_activity"]}
        self.assertTrue({"Network", "Endpoint", "Cloud", "Identity"}.issubset(domains))
        self.assertEqual(snapshot["kpis"]["triaged_alerts"], 12)
        self.assertEqual(snapshot["kpis"]["resolved_alerts"], 5)
        self.assertEqual(snapshot["kpis"]["escalated_alerts"], 3)
        self.assertGreaterEqual(snapshot["kpis"]["last_24h"], 0)
        self.assertLessEqual(snapshot["kpis"]["last_24h"], 20)


if __name__ == "__main__":
    unittest.main()
