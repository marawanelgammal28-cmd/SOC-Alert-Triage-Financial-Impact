from __future__ import annotations

import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from modules.event_viewer import (
    WINDOWS_EVENT_LOGS,
    fetch_windows_event_viewer_alerts,
    generate_synthetic_alerts,
    load_synthetic_alerts,
    normalize_windows_event_records,
)


class TestWindowsEventViewerNormalization(unittest.TestCase):
    def test_event_record_maps_to_an_alert_and_preserves_raw_evidence(self):
        raw = {
            "TimeCreated": "2026-12-11T12:34:56Z",
            "LogName": "Security",
            "Id": 4625,
            "ProviderName": "Microsoft-Windows-Security-Auditing",
            "MachineName": "SOC-WIN-01",
            "RecordId": "98765",
            "LevelDisplayName": "Information",
            "UserId": "S-1-5-21-1001",
            "ProcessId": "1234",
            "Message": "An account failed to log on from 192.0.2.40.",
        }
        alerts, warnings = normalize_windows_event_records([raw])

        self.assertEqual(warnings, [])
        self.assertEqual(len(alerts), 1)
        alert = alerts[0]
        self.assertTrue(alert["alert_id"].startswith("WEV-"))
        self.assertEqual(alert["timestamp"], "2026-12-11T12:34:56+00:00")
        self.assertEqual(alert["severity"], "High")
        self.assertEqual(alert["source_ip"], "192.0.2.40")
        self.assertEqual(alert["host"], "SOC-WIN-01")
        self.assertEqual(alert["username"], "S-1-5-21-1001")
        self.assertEqual(json.loads(alert["original_data_json"]), raw)

    def test_event_ids_are_stable_across_repeated_reads(self):
        raw = {
            "TimeCreated": "2026-12-11T12:34:56Z",
            "LogName": "System",
            "Id": 6005,
            "ProviderName": "EventLog",
            "MachineName": "SOC-WIN-01",
            "RecordId": "500",
            "LevelDisplayName": "Information",
            "Message": "The event log service was started.",
        }
        first, _ = normalize_windows_event_records([raw])
        second, _ = normalize_windows_event_records([raw])
        self.assertEqual(first[0]["alert_id"], second[0]["alert_id"])

    def test_invalid_timestamp_is_skipped_with_warning(self):
        alerts, warnings = normalize_windows_event_records([{"LogName": "System", "Id": 1}])
        self.assertEqual(alerts, [])
        self.assertEqual(len(warnings), 1)
        self.assertIn("timestamp is missing", warnings[0].lower())

    def test_severity_mapping_handles_log_levels_and_high_risk_event_ids(self):
        records = [
            {"TimeCreated": "2026-12-11T12:00:00Z", "LogName": "Security", "Id": 1102,
             "ProviderName": "Audit", "MachineName": "WIN-1", "RecordId": "1",
             "LevelDisplayName": "Information", "Message": "The audit log was cleared."},
            {"TimeCreated": "2026-12-11T12:00:00Z", "LogName": "System", "Id": 1001,
             "ProviderName": "System", "MachineName": "WIN-1", "RecordId": "2",
             "LevelDisplayName": "Warning", "Message": "Warning"},
            {"TimeCreated": "2026-12-11T12:00:00Z", "LogName": "Application", "Id": 1002,
             "ProviderName": "App", "MachineName": "WIN-1", "RecordId": "3",
             "LevelDisplayName": "Information", "Message": "Information"},
        ]
        alerts, warnings = normalize_windows_event_records(records)
        self.assertEqual(warnings, [])
        self.assertEqual([row["severity"] for row in alerts], ["Critical", "Medium", "Low"])


class TestWindowsEventViewerQuery(unittest.TestCase):
    @patch("modules.event_viewer.subprocess.run")
    @patch("modules.event_viewer.shutil.which", return_value="powershell.exe")
    @patch("modules.event_viewer.platform.system", return_value="Windows")
    def test_query_invokes_get_winevent_and_normalizes_results(self, _system, _which, run):
        payload = {
            "events": [{
                "TimeCreated": "2026-12-11T10:00:00Z",
                "LogName": "System",
                "Id": 6005,
                "ProviderName": "EventLog",
                "MachineName": "LAB-PC",
                "RecordId": "17",
                "LevelDisplayName": "Information",
                "UserId": "",
                "ProcessId": "",
                "Message": "The event log service was started.",
            }],
            "errors": [],
        }
        run.return_value = SimpleNamespace(returncode=0, stdout=json.dumps(payload), stderr="")

        alerts, warnings = fetch_windows_event_viewer_alerts(["System"], hours=12, max_events_per_log=25)

        self.assertEqual(warnings, [])
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["host"], "LAB-PC")
        command = " ".join(run.call_args.args[0])
        self.assertIn("Get-WinEvent", command)
        self.assertIn("FromBase64String", command)
        self.assertEqual(run.call_args.kwargs["timeout"], 90)

    @patch("modules.event_viewer.platform.system", return_value="Linux")
    def test_query_rejects_non_windows_host(self, _system):
        with self.assertRaisesRegex(RuntimeError, "only when the application is running locally on Windows"):
            fetch_windows_event_viewer_alerts(["System"])

    @patch("modules.event_viewer.platform.system", return_value="Windows")
    def test_query_rejects_unsupported_log_name(self, _system):
        with self.assertRaisesRegex(ValueError, "Unsupported Windows event log"):
            fetch_windows_event_viewer_alerts(["Setup"])

    @patch("modules.event_viewer.platform.system", return_value="Windows")
    def test_query_restricts_direct_ingestion_to_system_log_only(self, _system):
        self.assertEqual(tuple(__import__("modules.event_viewer", fromlist=["WINDOWS_EVENT_LOGS"]).WINDOWS_EVENT_LOGS), ("System",))
        for log_name in ("Security", "Application"):
            with self.subTest(log_name=log_name):
                with self.assertRaisesRegex(ValueError, "Only System is supported"):
                    fetch_windows_event_viewer_alerts([log_name])

    @patch("modules.event_viewer.subprocess.run")
    @patch("modules.event_viewer.shutil.which", return_value="powershell.exe")
    @patch("modules.event_viewer.platform.system", return_value="Windows")
    def test_query_reports_powershell_errors(self, _system, _which, run):
        run.return_value = SimpleNamespace(returncode=1, stdout="", stderr="Access is denied.")
        with self.assertRaisesRegex(RuntimeError, "Access is denied"):
            fetch_windows_event_viewer_alerts(["System"])


class TestSyntheticSourceMode(unittest.TestCase):
    def test_bundled_synthetic_source_loads_all_records(self):
        records = load_synthetic_alerts()
        self.assertEqual(len(records), 38)
        self.assertEqual(records[0]["original_filename"], "alerts.csv")
        self.assertTrue(all(row["alert_id"].startswith("ALT-SYN-") for row in records))

    def test_each_generated_batch_has_new_unique_ids_and_distinct_records(self):
        first = generate_synthetic_alerts(25)
        second = generate_synthetic_alerts(25)
        first_ids = {row["alert_id"] for row in first}
        second_ids = {row["alert_id"] for row in second}
        self.assertEqual(len(first), 25)
        self.assertEqual(len(second), 25)
        self.assertEqual(len(first_ids), len(first))
        self.assertEqual(len(second_ids), len(second))
        self.assertTrue(first_ids.isdisjoint(second_ids))
        self.assertNotEqual(first[0]["original_data_json"], second[0]["original_data_json"])

    def test_generated_batch_count_is_validated(self):
        with self.assertRaisesRegex(ValueError, "between 1 and 500"):
            generate_synthetic_alerts(0)


if __name__ == "__main__":
    unittest.main()
