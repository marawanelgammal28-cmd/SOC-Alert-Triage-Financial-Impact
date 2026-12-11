"""Tests for strict alert import, persistence and analyst audit history."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from modules import database
from modules.utils import parse_triage_alert_upload


class Upload:
    def __init__(self, name: str, payload: bytes):
        self.name = name
        self._payload = payload

    def getvalue(self) -> bytes:
        return self._payload


class TestStrictTriageImport(unittest.TestCase):
    def test_csv_requires_all_nine_schema_columns(self):
        payload = (
            b"alert_id,timestamp,source,username,host,source_ip,event_type,description\n"
            b"A-1,2026-12-11T10:00:00Z,EDR,alex,WS-01,192.0.2.1,Login,Test\n"
        )
        records, errors = parse_triage_alert_upload(Upload("alerts.csv", payload))
        self.assertFalse(records)
        self.assertTrue(any("severity_hint" in error for error in errors))

    def test_csv_accepts_blank_optional_fields_and_normalizes_timestamp(self):
        payload = (
            b"alert_id,timestamp,source,username,host,source_ip,event_type,description,severity_hint\n"
            b"A-2,2026-12-11T10:00:00+02:00,EDR,,WS-02,192.0.2.2,Process Start,,critical\n"
        )
        records, errors = parse_triage_alert_upload(Upload("alerts.csv", payload))
        self.assertFalse(errors)
        self.assertEqual(records[0]["severity"], "Critical")
        self.assertEqual(records[0]["username"], "")
        self.assertEqual(records[0]["timestamp"], "2026-12-11T08:00:00+00:00")
        self.assertEqual(json.loads(records[0]["original_data_json"])["alert_id"], "A-2")

    def test_optional_destination_ip_is_preserved_when_supplied(self):
        payload = (
            b"alert_id,timestamp,source,username,host,source_ip,destination_ip,event_type,description,severity_hint\n"
            b"A-2B,2026-12-11T10:00:00Z,Firewall,alex,FW-01,192.0.2.5,198.51.100.8,Outbound Connection,Test,High\n"
        )
        records, errors = parse_triage_alert_upload(Upload("alerts.csv", payload))
        self.assertFalse(errors)
        self.assertEqual(records[0]["source_ip"], "192.0.2.5")
        self.assertEqual(records[0]["destination_ip"], "198.51.100.8")

    def test_json_single_object_is_accepted_and_invalid_severity_is_reported(self):
        payload = json.dumps({
            "alert_id": "A-3", "timestamp": "2026-12-11T10:00:00Z", "source": "SIEM",
            "username": "sam", "host": "WS-03", "source_ip": "192.0.2.3",
            "event_type": "Suspicious Login", "description": "Repeated failures", "severity_hint": "Urgent",
        }).encode()
        records, errors = parse_triage_alert_upload(Upload("one-alert.json", payload))
        self.assertFalse(records)
        self.assertTrue(any("unsupported severity_hint" in error for error in errors))


class TestAlertAuditPersistence(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = database.DB_PATH
        database.DB_PATH = Path(self.temp_dir.name) / "triage-test.db"
        database.init_db()

    def tearDown(self):
        database.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def sample_record(self):
        return {
            "alert_id": "A-100",
            "timestamp": "2026-12-11T08:00:00+00:00",
            "source": "Endpoint Detection",
            "username": "analyst.test",
            "host": "WS-TEST-01",
            "source_ip": "192.0.2.100",
            "event_type": "Suspicious PowerShell",
            "description": "Encoded command was detected.",
            "severity_hint": "High",
            "severity": "High",
            "title": "Suspicious PowerShell",
            "original_data_json": json.dumps({"alert_id": "A-100", "raw_field": "retained"}),
            "original_filename": "synthetic-alerts.csv",
        }

    def test_import_preserves_source_fields_and_skips_duplicate_ids(self):
        record = self.sample_record()
        inserted, skipped = database.insert_alerts([record, record], analyst="Import Analyst")
        self.assertEqual((inserted, skipped), (1, 1))
        saved = database.get_alert("A-100")
        self.assertEqual(saved["username"], "analyst.test")
        self.assertEqual(saved["host"], "WS-TEST-01")
        self.assertEqual(saved["source"], "Endpoint Detection")
        self.assertEqual(json.loads(saved["original_data_json"])["raw_field"], "retained")
        history = database.get_alert_history("A-100")
        self.assertEqual(history[0]["analyst"], "Import Analyst")

    def test_decisions_and_notes_persist_with_analyst_and_timestamp(self):
        database.insert_alerts([self.sample_record()], analyst="Import Analyst")
        database.update_alert(
            "A-100",
            {"severity": "Critical", "classification": "True Positive", "status": "Investigating"},
            analyst="M. Analyst",
            note="Correlated with a second endpoint event.",
        )
        # Re-read through fresh database connections to verify persistence.
        saved = database.get_alert("A-100")
        self.assertEqual(saved["severity"], "Critical")
        self.assertEqual(saved["classification"], "True Positive")
        self.assertEqual(saved["status"], "Investigating")
        notes = database.get_alert_notes("A-100")
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0]["analyst"], "M. Analyst")
        self.assertTrue(notes[0]["created_at"])
        history = database.get_alert_history("A-100")
        decision_fields = {entry["field_name"] for entry in history}
        self.assertTrue({"severity", "classification", "status", "note"}.issubset(decision_fields))
        self.assertTrue(all(entry["analyst"] == "M. Analyst" for entry in history if entry["field_name"] != "record"))

        # Reinitializing the existing database must not remove the saved investigation.
        database.init_db()
        reopened = database.get_alert("A-100")
        self.assertEqual(reopened["classification"], "True Positive")
        self.assertEqual(len(database.get_alert_notes("A-100")), 1)

    def test_reaffirmed_decisions_are_also_audited(self):
        database.insert_alerts([self.sample_record()])
        database.update_alert(
            "A-100",
            {"severity": "High", "classification": "Needs Review", "status": "New"},
            analyst="Review Analyst",
        )
        history = database.get_alert_history("A-100")
        saved_fields = {row["field_name"] for row in history if row["action"] == "Alert decision saved"}
        self.assertTrue({"severity", "classification", "status"}.issubset(saved_fields))


if __name__ == "__main__":
    unittest.main()
