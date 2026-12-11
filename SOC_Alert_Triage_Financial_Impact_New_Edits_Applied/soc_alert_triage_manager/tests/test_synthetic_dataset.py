"""Validation tests for the expanded 38-record synthetic alert dataset."""
from __future__ import annotations

import csv
import ipaddress
import io
import json
from datetime import datetime
from pathlib import Path
import unittest
import tempfile

from modules import database
from modules.utils import TRIAGE_IMPORT_FIELDS, parse_triage_alert_upload

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
CSV_PATH = DATA_DIR / "alerts.csv"
JSON_PATH = DATA_DIR / "alerts.json"


class Upload:
    def __init__(self, name: str, payload: bytes):
        self.name = name
        self._payload = payload

    def getvalue(self) -> bytes:
        return self._payload


class TestExpandedSyntheticDataset(unittest.TestCase):
    def test_csv_and_json_parse_with_exact_schema_and_no_errors(self):
        csv_records, csv_errors = parse_triage_alert_upload(Upload("alerts.csv", CSV_PATH.read_bytes()))
        json_records, json_errors = parse_triage_alert_upload(Upload("alerts.json", JSON_PATH.read_bytes()))
        self.assertEqual(csv_errors, [])
        self.assertEqual(json_errors, [])
        self.assertEqual(len(csv_records), 38)
        self.assertEqual(len(json_records), 38)
        # The parser records the actual source filename in metadata, so compare
        # the nine source fields only; imported business data must match exactly.
        source_fields = TRIAGE_IMPORT_FIELDS
        self.assertEqual(
            [{key: row[key] for key in source_fields} for row in csv_records],
            [{key: row[key] for key in source_fields} for row in json_records],
        )

    def test_files_use_exact_field_order_and_unique_ids(self):
        with CSV_PATH.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            self.assertEqual(reader.fieldnames, TRIAGE_IMPORT_FIELDS)
            csv_rows = list(reader)
        payload = json.loads(JSON_PATH.read_text(encoding="utf-8"))
        self.assertEqual(list(payload.keys()), ["alerts"])
        self.assertEqual(list(payload["alerts"][0].keys()), TRIAGE_IMPORT_FIELDS)
        ids = [row["alert_id"] for row in csv_rows]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(ids, [f"ALT-SYN-{index:03d}" for index in range(1, 39)])

    def test_severity_values_and_timestamp_values_are_valid(self):
        rows = json.loads(JSON_PATH.read_text(encoding="utf-8"))["alerts"]
        self.assertEqual({row["severity_hint"] for row in rows}, {"Critical", "High", "Medium", "Low"})
        for row in rows:
            parsed = datetime.fromisoformat(row["timestamp"])
            self.assertIsNotNone(parsed.tzinfo)
            ipaddress.ip_address(row["source_ip"])

    def test_ips_are_private_or_documentation_reserved(self):
        rows = json.loads(JSON_PATH.read_text(encoding="utf-8"))["alerts"]
        for row in rows:
            address = ipaddress.ip_address(row["source_ip"])
            self.assertTrue(address.is_private or address.is_reserved, row["source_ip"])

    def test_dataset_contains_requested_event_categories(self):
        rows = json.loads(JSON_PATH.read_text(encoding="utf-8"))["alerts"]
        corpus = " ".join((row["event_type"] + " " + row["description"]).lower() for row in rows)
        expected_terms = [
            "routine", "failed", "network", "malware", "privilege",
            "file", "false positive", "data", "outbound",
        ]
        for term in expected_terms:
            self.assertIn(term, corpus)

    def test_suggested_incident_clusters_have_multiple_alerts(self):
        rows = json.loads(JSON_PATH.read_text(encoding="utf-8"))["alerts"]
        by_id = {row["alert_id"]: row for row in rows}
        auth_cluster = [by_id[f"ALT-SYN-{index:03d}"] for index in range(1, 9)]
        self.assertEqual({row["username"] for row in auth_cluster}, {"r.arden"})
        self.assertGreaterEqual(len({row["timestamp"][:10] for row in auth_cluster}), 1)
        data_cluster = [by_id[f"ALT-SYN-{index:03d}"] for index in range(9, 16)]
        self.assertEqual({row["username"] for row in data_cluster}, {"d.marlow"})
        self.assertTrue(any("data" in row["event_type"].lower() for row in data_cluster))

    def test_dataset_imports_into_sqlite_and_duplicate_reimport_is_skipped(self):
        original_db_path = database.DB_PATH
        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                database.DB_PATH = Path(temp_dir) / "synthetic-dataset-test.db"
                database.init_db()
                records, errors = parse_triage_alert_upload(Upload("alerts.csv", CSV_PATH.read_bytes()))
                self.assertEqual(errors, [])
                inserted, skipped = database.insert_alerts(
                    records, analyst="Dataset QA", source_filename="alerts.csv"
                )
                second_inserted, second_skipped = database.insert_alerts(
                    records, analyst="Dataset QA", source_filename="alerts.csv"
                )
                with database.connection_scope() as conn:
                    count = conn.execute(
                        "SELECT COUNT(*) FROM alerts WHERE alert_id LIKE 'ALT-SYN-%'"
                    ).fetchone()[0]
                self.assertEqual((inserted, skipped), (38, 0))
                self.assertEqual((second_inserted, second_skipped), (0, 38))
                self.assertEqual(count, 38)
                self.assertIsNotNone(database.get_alert("ALT-SYN-038"))
            finally:
                database.DB_PATH = original_db_path


if __name__ == "__main__":
    unittest.main()
