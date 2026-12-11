"""Shared-assumption financial assessment tests."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from modules import database
from modules.utils import scenario_breakdown


class TestFinancialImpactAssessment(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = database.DB_PATH
        database.DB_PATH = Path(self.temp_dir.name) / "financial-test.db"
        database.init_db()
        self.case_id = database.create_case(
            "Financial assessment test", "Synthetic case for calculations", "Test Analyst", "Open",
            ["ALT-1001"],
        )
        database.update_alert("ALT-1001", {"exposure_status": "Confirmed"}, analyst="Test Analyst")

    def tearDown(self):
        database.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def values(self, **overrides):
        values = {
            "employees": 10,
            "employee_hourly_cost": 25.0,
            "downtime_hours": 4.0,
            "service_cost_per_hour": 100.0,
            "incident_response_cost": 0.0,
            "recovery_cost": 500.0,
            "affected_records": 200,
            "report_scenario_hours": 8,
        }
        values.update(overrides)
        return values

    def test_calculation_uses_shared_settings_cost_per_record(self):
        database.save_settings({"cost_per_record": 2.5})
        # A legacy per-case value is deliberately supplied to prove it is ignored.
        database.save_financial_assessment(self.case_id, self.values(cost_per_record=9999), "Financial Analyst")
        saved = database.get_financial_assessment(self.case_id)
        self.assertEqual(saved["cost_per_record"], 2.5)
        self.assertEqual(saved["workforce_cost"], 1000.0)
        self.assertEqual(saved["service_cost"], 400.0)
        self.assertEqual(saved["recovery_cost"], 500.0)
        self.assertEqual(saved["data_exposure_cost"], 500.0)
        self.assertEqual(saved["total_impact"], 2400.0)
        self.assertEqual(saved["report_scenario_hours"], 8)

    def test_scenario_comparison_keeps_recovery_and_exposure_fixed(self):
        values = self.values(cost_per_record=3.0)
        results = {hours: scenario_breakdown(values, hours) for hours in (2, 8, 24)}
        self.assertEqual(results[2]["workforce_cost"], 500.0)
        self.assertEqual(results[8]["workforce_cost"], 2000.0)
        self.assertEqual(results[24]["workforce_cost"], 6000.0)
        self.assertEqual(results[2]["service_cost"], 200.0)
        self.assertEqual(results[8]["service_cost"], 800.0)
        self.assertEqual(results[24]["service_cost"], 2400.0)
        self.assertEqual({result["recovery_cost"] for result in results.values()}, {500.0})
        self.assertEqual({result["data_exposure_cost"] for result in results.values()}, {600.0})

    def test_incident_response_cost_is_persisted_and_fixed_across_scenarios(self):
        database.save_settings({"cost_per_record": 2.5})
        values = self.values(
            employees=2,
            employee_hourly_cost=10,
            downtime_hours=3,
            service_cost_per_hour=5,
            incident_response_cost=125,
            recovery_cost=200,
            affected_records=4,
        )
        database.save_financial_assessment(self.case_id, values)
        saved = database.get_financial_assessment(self.case_id)
        self.assertEqual(saved["incident_response_cost"], 125.0)
        self.assertEqual(saved["total_impact"], 410.0)

        results = {
            hours: scenario_breakdown({**values, "cost_per_record": 2.5}, hours)
            for hours in (2, 8, 24)
        }
        self.assertEqual({result["incident_response_cost"] for result in results.values()}, {125.0})
        self.assertEqual({result["recovery_cost"] for result in results.values()}, {200.0})
        self.assertEqual({result["data_exposure_cost"] for result in results.values()}, {10.0})
        self.assertEqual(results[2]["total_impact"], 385.0)
        self.assertEqual(results[8]["total_impact"], 535.0)
        self.assertEqual(results[24]["total_impact"], 935.0)

        database.save_settings({"cost_per_record": 3.0})
        database.init_db()
        after_migration = database.get_financial_assessment(self.case_id)
        self.assertEqual(after_migration["incident_response_cost"], 125.0)
        self.assertEqual(after_migration["data_exposure_cost"], 12.0)
        self.assertEqual(after_migration["total_impact"], 412.0)

    def test_global_rate_change_recalculates_all_saved_cases(self):
        database.save_settings({"cost_per_record": 1.0})
        database.save_financial_assessment(self.case_id, self.values())
        initial = database.get_financial_assessment(self.case_id)
        self.assertEqual(initial["data_exposure_cost"], 200.0)
        self.assertEqual(initial["total_impact"], 2100.0)

        database.save_settings({"cost_per_record": 4.0})
        updated = database.get_financial_assessment(self.case_id)
        self.assertEqual(updated["cost_per_record"], 4.0)
        self.assertEqual(updated["data_exposure_cost"], 800.0)
        self.assertEqual(updated["total_impact"], 2700.0)

    def test_assessment_is_persistent_and_linked_to_correct_case(self):
        database.save_settings({"cost_per_record": 0.75})
        database.save_financial_assessment(self.case_id, self.values(report_scenario_hours=24), "Incident Owner")
        database.init_db()
        saved = database.get_financial_assessment(self.case_id)
        self.assertIsNotNone(saved)
        self.assertEqual(saved["case_id"], self.case_id)
        self.assertEqual(saved["report_scenario_hours"], 24)
        timeline_types = [event["event_type"] for event in database.get_case_timeline(self.case_id)]
        self.assertIn("Financial assessment updated", timeline_types)

    def test_invalid_negative_or_non_whole_inputs_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "non-negative"):
            database.save_financial_assessment(self.case_id, self.values(affected_records=-1))
        with self.assertRaisesRegex(ValueError, "whole number"):
            database.save_financial_assessment(self.case_id, self.values(employees=1.5))
        with self.assertRaisesRegex(ValueError, "2, 8 or 24"):
            database.save_financial_assessment(self.case_id, self.values(report_scenario_hours=12))

    def test_restart_migrates_legacy_per_case_rate_to_shared_setting(self):
        database.save_settings({"cost_per_record": 2.0})
        database.save_financial_assessment(self.case_id, self.values())
        with database.connection_scope() as conn:
            conn.execute(
                "UPDATE financial_assessments SET cost_per_record=999, data_exposure_cost=199800, total_impact=201900 WHERE case_id=?",
                (self.case_id,),
            )
        database.init_db()
        saved = database.get_financial_assessment(self.case_id)
        self.assertEqual(saved["cost_per_record"], 2.0)
        self.assertEqual(saved["data_exposure_cost"], 400.0)
        self.assertEqual(saved["total_impact"], 2300.0)

    def test_saving_assessment_for_unknown_case_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "not found"):
            database.save_financial_assessment("INC-MISSING", self.values())

    def test_confirmed_exposure_requires_more_than_zero_records(self):
        with self.assertRaisesRegex(ValueError, "greater than 0"):
            database.save_financial_assessment(self.case_id, self.values(affected_records=0))

    def test_no_evidence_forces_zero_exposure_records_and_data_cost(self):
        database.update_alert("ALT-1001", {"exposure_status": "No Evidence"}, analyst="Financial Analyst")
        self.assertEqual(database.get_case_exposure_status(self.case_id), "No Evidence")
        database.save_financial_assessment(self.case_id, self.values(affected_records=9000))
        saved = database.get_financial_assessment(self.case_id)
        self.assertEqual(saved["affected_records"], 0)
        self.assertEqual(saved["data_exposure_cost"], 0.0)
        expected_other_four = saved["workforce_cost"] + saved["service_cost"] + saved["incident_response_cost"] + saved["recovery_cost"]
        self.assertEqual(saved["total_impact"], expected_other_four)

    def test_exposure_status_change_recalculates_saved_assessment(self):
        database.save_settings({"cost_per_record": 2.5})
        database.save_financial_assessment(self.case_id, self.values(affected_records=200))
        self.assertEqual(database.get_financial_assessment(self.case_id)["data_exposure_cost"], 500.0)
        database.update_alert("ALT-1001", {"exposure_status": "No Evidence"}, analyst="Financial Analyst")
        saved = database.get_financial_assessment(self.case_id)
        self.assertEqual(saved["affected_records"], 0)
        self.assertEqual(saved["data_exposure_cost"], 0.0)
        self.assertEqual(saved["total_impact"], saved["workforce_cost"] + saved["service_cost"] + saved["incident_response_cost"] + saved["recovery_cost"])

    def test_unassessed_exposure_prevents_financial_assessment(self):
        database.update_alert("ALT-1001", {"exposure_status": ""}, analyst="Financial Analyst")
        self.assertEqual(database.get_case_exposure_status(self.case_id), "Unassessed")
        with self.assertRaisesRegex(ValueError, "Exposure Status"):
            database.save_financial_assessment(self.case_id, self.values())

    def test_multi_alert_case_is_confirmed_if_any_linked_alert_is_confirmed(self):
        case_id = database.create_case(
            "Multi-alert exposure test", "Aggregate analyst exposure decisions", "Test Analyst", "Open",
            ["ALT-1001", "ALT-1002"],
        )
        database.update_alert("ALT-1001", {"exposure_status": "No Evidence"}, analyst="Test Analyst")
        self.assertEqual(database.get_case_exposure_status(case_id), "Unassessed")
        database.update_alert("ALT-1002", {"exposure_status": "No Evidence"}, analyst="Test Analyst")
        self.assertEqual(database.get_case_exposure_status(case_id), "No Evidence")
        database.update_alert("ALT-1002", {"exposure_status": "Confirmed"}, analyst="Test Analyst")
        self.assertEqual(database.get_case_exposure_status(case_id), "Confirmed")


if __name__ == "__main__":
    unittest.main()
