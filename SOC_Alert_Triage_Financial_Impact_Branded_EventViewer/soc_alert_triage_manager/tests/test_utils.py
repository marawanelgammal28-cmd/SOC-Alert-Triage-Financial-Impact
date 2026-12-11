import io
import unittest

from modules.utils import parse_alert_upload, scenario_breakdown


class Upload:
    def __init__(self, name: str, payload: bytes):
        self.name = name
        self._payload = payload

    def getvalue(self) -> bytes:
        return self._payload


class TestScenarioBreakdown(unittest.TestCase):
    def test_total_uses_all_four_cost_components(self):
        values = {
            "employees": 10,
            "employee_hourly_cost": 20,
            "service_cost_per_hour": 100,
            "recovery_cost": 500,
            "affected_records": 30,
            "cost_per_record": 5,
        }
        result = scenario_breakdown(values, 2)
        self.assertEqual(result["workforce_cost"], 400)
        self.assertEqual(result["service_cost"], 200)
        self.assertEqual(result["recovery_cost"], 500)
        self.assertEqual(result["data_exposure_cost"], 150)
        self.assertEqual(result["total_impact"], 1250)

    def test_downtime_changes_only_time_dependent_costs(self):
        values = {"employees": 2, "employee_hourly_cost": 10, "service_cost_per_hour": 20,
                  "recovery_cost": 100, "affected_records": 5, "cost_per_record": 4}
        two = scenario_breakdown(values, 2)
        eight = scenario_breakdown(values, 8)
        self.assertEqual(eight["workforce_cost"], 4 * two["workforce_cost"])
        self.assertEqual(eight["service_cost"], 4 * two["service_cost"])
        self.assertEqual(eight["recovery_cost"], two["recovery_cost"])
        self.assertEqual(eight["data_exposure_cost"], two["data_exposure_cost"])


class TestAlertParsing(unittest.TestCase):
    def test_csv_aliases_are_normalized(self):
        payload = b"id,alert_name,src_ip,severity\nX-1,Test alert,10.0.0.1,Critical\n"
        records, errors = parse_alert_upload(Upload("alerts.csv", payload))
        self.assertFalse(errors)
        self.assertEqual(records[0]["alert_id"], "X-1")
        self.assertEqual(records[0]["title"], "Test alert")
        self.assertEqual(records[0]["source_ip"], "10.0.0.1")

    def test_json_array_is_accepted(self):
        payload = b'[{"id":"X-2","title":"Example alert"}]'
        records, errors = parse_alert_upload(Upload("alerts.json", payload))
        self.assertFalse(errors)
        self.assertEqual(records[0]["alert_id"], "X-2")

    def test_missing_title_and_description_is_reported(self):
        payload = b'[{"id":"X-3"}]'
        records, errors = parse_alert_upload(Upload("alerts.json", payload))
        self.assertFalse(records)
        self.assertTrue(any("title or description" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
