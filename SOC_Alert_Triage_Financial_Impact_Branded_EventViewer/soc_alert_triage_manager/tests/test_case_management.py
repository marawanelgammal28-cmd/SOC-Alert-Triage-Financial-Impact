"""Persistent incident case, alert association and timeline tests."""
from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from modules import database


class TestIncidentCaseManagement(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = database.DB_PATH
        database.DB_PATH = Path(self.temp_dir.name) / "cases-test.db"
        database.init_db()

    def tearDown(self):
        database.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_create_case_generates_unique_id_and_links_multiple_alerts(self):
        case_id = database.create_case(
            "Correlated endpoint compromise",
            "Investigate related endpoint events.",
            "Case Owner",
            "Open",
            ["ALT-1001", "ALT-1002"],
            priority="Critical",
            analyst="Creating Analyst",
        )
        second_id = database.create_case("Second case", "Description", "Owner B", "Open", ["ALT-1002"])

        self.assertNotEqual(case_id, second_id)
        self.assertRegex(case_id, rf"^INC-{datetime.now(timezone.utc).year}-\d{{4}}$")
        saved = database.get_case(case_id)
        self.assertEqual(saved["priority"], "Critical")
        self.assertEqual(saved["owner"], "Case Owner")
        self.assertEqual(set(database.get_case_alerts(case_id)["alert_id"]), {"ALT-1001", "ALT-1002"})
        # A many-to-many relationship allows the same alert to be linked to multiple cases.
        self.assertIn("ALT-1002", set(database.get_case_alerts(second_id)["alert_id"]))

    def test_missing_alert_rejects_case_creation_without_partial_record(self):
        before = len(database.get_cases())
        with self.assertRaisesRegex(ValueError, "do not exist"):
            database.create_case("Invalid case", "", "Owner", "Open", ["MISSING-ALERT"])
        self.assertEqual(len(database.get_cases()), before)

    def test_case_update_tracks_status_priority_owner_and_link_changes(self):
        case_id = database.create_case("Case A", "Initial", "Owner A", "Open", ["ALT-1001"])
        database.update_case(
            case_id,
            "Case A updated",
            "Updated description",
            "Owner B",
            "In Progress",
            ["ALT-1002"],
            priority="High",
            analyst="Change Analyst",
        )
        saved = database.get_case(case_id)
        self.assertEqual(saved["title"], "Case A updated")
        self.assertEqual(saved["priority"], "High")
        self.assertEqual(saved["owner"], "Owner B")
        self.assertEqual(saved["status"], "In Progress")
        self.assertEqual(set(database.get_case_alerts(case_id)["alert_id"]), {"ALT-1002"})

        timeline_types = [item["event_type"] for item in database.get_case_timeline(case_id)]
        self.assertIn("Case status changed", timeline_types)
        self.assertIn("Case priority changed", timeline_types)
        self.assertIn("Case owner changed", timeline_types)
        self.assertIn("Alert unlinked", timeline_types)
        self.assertIn("Alert linked", timeline_types)

    def test_unlinked_alert_is_not_active_but_remains_in_case_history(self):
        case_id = database.create_case("Association history", "", "Owner", "Open", ["ALT-1001"])
        database.update_case(
            case_id, "Association history", "", "Owner", "Open", ["ALT-1002"], priority="Medium"
        )
        active_alerts = set(database.get_case_alerts(case_id)["alert_id"])
        self.assertEqual(active_alerts, {"ALT-1002"})
        case_row = database.get_cases().set_index("case_id").loc[case_id]
        self.assertEqual(int(case_row["linked_alert_count"]), 1)
        timeline = database.get_case_timeline(case_id)
        historical_alert_events = [
            item for item in timeline if item.get("alert_id") == "ALT-1001" and item["event_type"] == "Alert detected"
        ]
        self.assertEqual(len(historical_alert_events), 1)
        self.assertIn("Alert unlinked", [item["event_type"] for item in timeline])

    def test_case_without_alerts_has_zero_active_link_count(self):
        case_id = database.create_case("No alerts yet", "", "Owner", "Open")
        case_row = database.get_cases().set_index("case_id").loc[case_id]
        self.assertEqual(int(case_row["linked_alert_count"]), 0)
        self.assertTrue(database.get_case_alerts(case_id).empty)

    def test_close_and_reopen_are_persisted_and_audited(self):
        case_id = database.create_case("Lifecycle test", "", "Owner", "Open")
        database.set_case_status(case_id, "Closed", "Closer")
        closed = database.get_case(case_id)
        self.assertEqual(closed["status"], "Closed")
        self.assertTrue(closed["closed_at"])
        database.set_case_status(case_id, "Open", "Reopener")
        reopened = database.get_case(case_id)
        self.assertEqual(reopened["status"], "Open")
        self.assertIsNone(reopened["closed_at"])
        event_types = [item["event_type"] for item in database.get_case_timeline(case_id)]
        self.assertIn("Case closed", event_types)
        self.assertIn("Case reopened", event_types)

    def test_timeline_includes_alert_detection_classification_severity_and_notes(self):
        case_id = database.create_case("Timeline case", "", "Owner", "Open", ["ALT-1001"])
        database.update_alert(
            "ALT-1001",
            {"classification": "True Positive", "severity": "High"},
            analyst="Triage Analyst",
            note="Confirmed malicious activity from endpoint evidence.",
        )
        database.add_case_note(case_id, "Isolate the affected host and preserve evidence.", "Case Analyst")
        timeline = database.get_case_timeline(case_id)
        types = [item["event_type"] for item in timeline]
        self.assertIn("Case created", types)
        self.assertIn("Alert detected", types)
        self.assertIn("Alert classification recorded", types)
        self.assertIn("Alert classification changed", types)
        self.assertIn("Alert severity changed", types)
        self.assertIn("Alert investigation note", types)
        self.assertIn("Investigation note", types)
        parsed = [item["sort_timestamp"] for item in timeline if not item["timestamp_missing"]]
        self.assertEqual(parsed, sorted(parsed))
        self.assertTrue(all(item["actor"] for item in timeline))

    def test_missing_timestamps_are_retained_and_marked_at_end(self):
        case_id = database.create_case("Missing timestamp case", "", "Owner", "Open", ["ALT-1001"])
        with database.connection_scope() as conn:
            conn.execute("UPDATE alerts SET timestamp = '' WHERE alert_id = ?", ("ALT-1001",))
        timeline = database.get_case_timeline(case_id)
        missing = [item for item in timeline if item["timestamp_missing"]]
        self.assertTrue(any(item["event_type"] == "Alert detected" for item in missing))
        self.assertTrue(timeline[-1]["timestamp_missing"])

    def test_notes_survive_database_reinitialization(self):
        case_id = database.create_case("Persistence test", "", "Owner", "Open")
        database.add_case_note(case_id, "Investigation checkpoint saved.", "Persistent Analyst")
        database.init_db()
        reopened_case = database.get_case(case_id)
        notes = database.get_case_notes(case_id)
        self.assertIsNotNone(reopened_case)
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0]["author"], "Persistent Analyst")
        self.assertEqual(notes[0]["note"], "Investigation checkpoint saved.")

    def test_alert_link_timeline_is_not_duplicated_and_unlink_is_visible(self):
        case_id = database.create_case("Link history case", "", "Owner", "Open", ["ALT-1001"])
        initial = database.get_case_timeline(case_id)
        self.assertEqual(sum(item["event_type"] == "Alert linked" for item in initial), 1)

        database.update_case(case_id, "Link history case", "", "Owner", "Open", [], analyst="Link Analyst")
        updated = database.get_case_timeline(case_id)
        self.assertEqual(sum(item["event_type"] == "Alert linked" for item in updated), 1)
        self.assertEqual(sum(item["event_type"] == "Alert unlinked" for item in updated), 1)
        self.assertTrue(any("historical association retained" in item["description"] for item in updated if item["event_type"] == "Alert unlinked"))

    def test_reaffirmed_severity_is_not_misreported_as_a_change(self):
        case_id = database.create_case("Reaffirmation case", "", "Owner", "Open", ["ALT-1001"])
        database.update_alert("ALT-1001", {"severity": "Critical"}, analyst="Triage Analyst")
        timeline = database.get_case_timeline(case_id)
        self.assertIn("Alert severity reaffirmed", [item["event_type"] for item in timeline])
        self.assertFalse(any(
            item["event_type"] == "Alert severity changed"
            and "changed from Critical to Critical" in item["description"]
            for item in timeline
        ))


if __name__ == "__main__":
    unittest.main()
