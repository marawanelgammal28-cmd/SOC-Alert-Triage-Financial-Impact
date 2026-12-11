from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from modules import database


class TestClearAllData(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = database.DB_PATH
        database.DB_PATH = Path(self.temp_dir.name) / "clear-data-test.db"
        database.init_db()

    def tearDown(self):
        database.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_clear_removes_all_operational_records_and_does_not_reseed(self):
        with database.connection_scope() as conn:
            self.assertGreater(conn.execute("SELECT COUNT(*) FROM alerts").fetchone()[0], 0)
            self.assertGreater(conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0], 0)
        database.clear_all_data()
        database.init_db()
        with database.connection_scope() as conn:
            for table in (
                "alerts", "cases", "case_alerts", "case_notes", "case_timeline",
                "financial_assessments", "alert_notes", "alert_history", "activities",
            ):
                self.assertEqual(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], 0, table)
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
        settings = database.get_settings()
        self.assertEqual(settings["data_cleared"], "true")
        self.assertEqual(settings["currency"], "USD")

    def test_new_records_can_be_added_after_clear_without_demo_reseed(self):
        database.clear_all_data()
        database.insert_alerts([{
            "alert_id": "ALT-AFTER-CLEAR-1",
            "timestamp": "2026-12-11T00:00:00+00:00",
            "source": "Synthetic test",
            "username": "test.user",
            "host": "HOST-1",
            "source_ip": "10.0.0.1",
            "event_type": "Generated event",
            "description": "Record after clear",
            "severity_hint": "Low",
        }])
        database.init_db()
        self.assertEqual(len(database.get_alerts()), 1)
        self.assertEqual(database.get_alert("ALT-AFTER-CLEAR-1")["title"], "Generated event")


if __name__ == "__main__":
    unittest.main()
