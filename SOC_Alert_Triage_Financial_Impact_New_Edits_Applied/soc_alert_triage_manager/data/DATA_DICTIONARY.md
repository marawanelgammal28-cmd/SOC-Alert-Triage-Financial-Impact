# Synthetic SOC Alert Dataset — Data Dictionary

## Dataset files

- `alerts.csv` — 38 synthetic alert records in CSV format, using the exact nine-field import schema.
- `alerts.json` — the same 38 records in a JSON object containing an `alerts` array.
- `sample_alerts.csv` — 20 synthetic baseline records used by the documented import QA workflow.
- `sample_alerts.json` — the same 20 baseline records in a JSON `alerts` array.
- `soc_triage.db` — local SQLite application database initialized with 20 synthetic alerts, 3 example incident cases and 6 case-alert association rows.

The expanded CSV and JSON files have matching identifiers and values. Importing both into one database will cause the second import to skip duplicate IDs rather than create duplicate alert rows. The expanded dataset uses `ALT-SYN-*` IDs, distinct from the starter database's `ALT-1001`-style IDs.

## Scope and safety

Every record is fabricated for a university lab demonstration. Usernames, host labels, event descriptions and timestamps are synthetic. IP addresses use private or documentation-reserved ranges where applicable. The data does not represent activity on a real network. The project does not connect to a live SIEM, endpoint agent, firewall, cloud account or production system.

## Field definitions

| Field | Data type | Required | Description | Example |
|---|---|---:|---|---|
| `alert_id` | String | Yes | Unique identifier assigned to the synthetic alert. SQLite uses this as the primary key. | `ALT-SYN-001` |
| `timestamp` | ISO 8601 string | Yes | Time the synthetic event was detected. Time-zone-aware timestamps are normalized to UTC on import. | `2026-12-09T07:42:11+00:00` |
| `source` | String | Yes column; blank allowed | Synthetic source system or control that produced the alert. | `Synthetic Identity Monitor` |
| `username` | String | Yes column; blank allowed | Account identifier associated with the event. | `r.arden` |
| `host` | String | Yes column; blank allowed | Synthetic endpoint, server, gateway or cloud asset label. | `VPN-EDGE-01` |
| `source_ip` | String | Yes column; blank allowed | Source IP address as represented in the synthetic event. | `198.51.100.77` |
| `event_type` | String | Yes column; blank allowed | Short detection/event name. | `Repeated failed VPN authentication` |
| `description` | String | Yes column; blank allowed | Brief analyst-readable explanation of the simulated event. | `Several failed sign-in attempts were recorded for a synthetic account.` |
| `severity_hint` | String | Yes column; blank allowed | Source-provided severity hint. Accepted values are Critical, High, Medium and Low; blank defaults to Medium. | `High` |

The nine columns must be present in every imported file. `alert_id` and `timestamp` must contain valid values. The other fields may contain blank values. Duplicate alert IDs are skipped during database insertion.

An additional `destination_ip` field is optional. When an imported CSV or JSON record includes it, the value is preserved in SQLite and displayed in the alert register, investigation details and incident PDF report. Existing nine-column files remain valid.

## Expanded dataset distribution

| Severity hint | Record count |
|---|---:|
| Critical | 6 |
| High | 15 |
| Medium | 10 |
| Low | 7 |
| **Total** | **38** |

The expanded dataset includes routine system activity, suspicious login attempts, repeated authentication failures, unusual network traffic, malware detections, privilege escalation attempts, suspicious file access, potential false positives and possible data exposure. Several records share fictional users, hosts or time windows so analysts can practice incident grouping.

## Generated application fields

The importer creates or derives additional fields that are not part of the nine-column source file:

| Database field | Description |
|---|---|
| `severity` | Analyst-editable severity, initially derived from `severity_hint`. |
| `classification` | Analyst verdict: True Positive, False Positive or Needs Review. Defaults to Needs Review. |
| `status` | Investigation status: New, Investigating, Escalated, Resolved or Closed. Defaults to New. |
| `original_data_json` | JSON copy of the original imported record for traceability. |
| `original_filename` | Name of the uploaded source file. |
| `imported_at` | UTC time the application stored the alert. |
| `exposure_status` | Analyst decision for this alert: `Confirmed`, `No Evidence` or blank while unassessed. Incident-level financial status is derived from its currently linked alerts. |
| `created_at`, `updated_at` | Application record timestamps. |

## Validation evidence

The application parser accepted the expanded CSV and JSON datasets. The CSV contains 38 data rows; the JSON contains 38 objects inside its `alerts` array. The automated synthetic-dataset tests validate both formats and schema consistency. A separate import check inserted all 38 CSV records into a temporary SQLite database; re-importing the file inserted zero and skipped all 38 duplicates.
