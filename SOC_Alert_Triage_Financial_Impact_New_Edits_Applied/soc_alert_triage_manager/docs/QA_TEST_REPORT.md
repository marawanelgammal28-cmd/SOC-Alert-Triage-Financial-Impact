# QA Test Report

## 1. Scope

This report documents the 17 core workflow checks and the additional source-ingestion regressions for SOC Alert Triage & Financial Impact. The checks execute the same parser, SQLite operations, alert filter function, timeline builder, financial calculator and PDF builder used by the Streamlit interface.

**Test scope limitation:** The Streamlit browser interface could not be launched in the available runtime because the `streamlit` package was not installed and the environment could not reach the Python package index. Therefore these results verify the application logic and data workflows, not real browser clicks, visual rendering, or user interaction with Streamlit widgets. Streamlit remains declared in `requirements.txt` for local installation.

## 2. Execution environment

| Item | Actual value |
|---|---|
| Python | 3.13.5 |
| Pandas | 2.2.3 |
| Plotly | 6.5.2 |
| ReportLab | 4.4.9 |
| pypdf | 5.9.0 |
| pytest | 9.0.2 |
| Streamlit | Not installed in QA runtime; installation blocked by unavailable outbound network/DNS |
| Main test command | `pytest -q` |
| Targeted workflow command | `pytest -q -v tests/test_end_to_end_qa.py` |

All end-to-end workflow tests use a temporary SQLite database, leaving the checked-in project database unchanged.

## 3. Requested workflow results

| Test ID | Test description | Expected result | Actual result | Result |
|---|---|---|---|---|
| QA-01 | Import valid CSV file | All 20 sample records parse without validation errors and are inserted once. | 20 records accepted; 20 inserted; 0 skipped. Sample alert fields were retrievable from SQLite after insertion. | PASS |
| QA-02 | Import valid JSON file | All 20 sample records parse without validation errors and are inserted once. | 20 records accepted; 20 inserted; 0 skipped. The last sample record was retrievable from SQLite. | PASS |
| QA-03 | Upload file missing a required column | Importer rejects the file and names the missing field. | No records accepted; validation error explicitly identified `severity_hint` as missing. | PASS |
| QA-04 | Detect duplicate alert IDs | Duplicate IDs are not inserted more than once. | Importing the same record twice returned 1 inserted and 1 skipped; SQLite contained exactly one matching alert. | PASS |
| QA-05 | Filter alerts by host | Every returned record matches the selected host. | Exactly 2 records were returned for `VPN-GW-01`; no non-matching host was present. | PASS |
| QA-06 | Filter alerts by severity | Every returned record matches the selected severity. | Exactly 5 records were returned; every record was `Critical`, and the result count matched the Critical count in the unfiltered alert DataFrame. | PASS |
| QA-07 | Change alert classification | Classification updates in SQLite and records the analyst decision. | `ALT-1001` saved as `True Positive`; alert history recorded the classification field and `QA Classification Analyst`. | PASS |
| QA-08 | Save investigation note | Note persists with analyst and timestamp. | The note was stored in `alert_notes` with the requested content, analyst name and non-empty timestamp. | PASS |
| QA-09 | Restart application and verify saved information | A fresh application process can reopen SQLite and retrieve the saved decision and note. | A separate Python process reopened the same temporary database, ran database initialization, and retrieved the saved `False Positive` classification, `Low` severity and investigation note. | PASS |
| QA-10 | Create incident with three linked alerts | Case gets a unique ID and all three alert associations are present. | New `INC-...` case saved with exactly `ALT-1001`, `ALT-1002` and `ALT-1003` linked. | PASS |
| QA-11 | Verify chronological timeline | Timestamped events sort in ascending time order and expected event types appear. | Timeline timestamps were ascending; case creation, alert detection, classification/severity events, alert/case notes and status change were present. Three linked-alert events appeared exactly once each. | PASS |
| QA-12 | Update incident status | New status persists and status change appears in timeline. | Case changed from `Open` to `In Progress`; SQLite read-back and case timeline both reflected the change. | PASS |
| QA-13 | Calculate financial impact | Each cost component and total match the formula. | Workforce USD 1,000.00; service USD 400.00; incident response USD 0.00; recovery USD 500.00; data exposure USD 500.00; total USD 2,400.00. | PASS |
| QA-14 | Compare 2-, 8- and 24-hour scenarios | Workforce/service vary with downtime; incident response/recovery/data exposure remain fixed. | Totals: 2h USD 1,700.00; 8h USD 3,800.00; 24h USD 9,400.00. Incident response remained USD 0.00, recovery USD 500.00 and data exposure USD 500.00 in every scenario. | PASS |
| QA-15 | Verify calculations against manual calculations | Stored costs equal an independent hand calculation. | Decimal-based manual calculations matched every stored component and total exactly: USD 2,400.00. | PASS |
| QA-16 | Export PDF incident report | Output is a readable PDF with valid signature and report pages. | PDF began with `%PDF-`; pypdf opened it, found at least two pages and extracted non-empty text from each page. | PASS |
| QA-17 | Verify PDF matches application data | PDF includes current case, alert, note, timeline and financial information from the application data source. | Extracted PDF text matched the selected case and current SQLite records, all three linked alert IDs, current classification/severity, notes, timeline, USD 2,400.00 current estimate, USD 9,400.00 selected 24-hour scenario and page numbers. | PASS |

**Result for the 17 requested workflow checks: 17 PASS, 0 FAIL.**

## 4. Additional regression results

The complete project test suite was freshly rerun after the new specification changes:

```text
pytest -q
85 passed, 30 subtests passed
```

The targeted 17-workflow test file was also rerun independently and reported `17 passed`. Four additional PDF-structure regression checks cover response-action persistence and timeline entries, the new incident dashboard queue/analytics data, optional destination-IP preservation during import, and generated PDF content. Python compilation completed successfully with `python -m compileall -q app.py config.py modules tests scripts`. The checked-in database returned `integrity_check = ok` and zero foreign-key violations.

The standard-library runner `python -m unittest discover -s tests -q` was also executed after the new specification changes and reported 85 tests passing. The separate compileall command completed without a syntax or compilation error. Dashboard query regression coverage verifies the 24-hour KPI, triage totals, hourly alert-volume aggregation, technology-domain rollups, incident queues, incident creation trends, incident priority distribution and saved assessment totals. Financial regression coverage verifies that incident response costs are saved, included in total impact, preserved when the shared per-record rate changes, and held fixed across 2-, 8- and 24-hour scenarios.


### Branding and Windows Event Viewer ingestion checks

The expanded suite adds nine tests in `tests/test_event_viewer.py`. They verify that the bundled synthetic dataset loads through the same validated parser, Windows event records are normalized with UTC timestamps and preserved evidence, severity suggestions are mapped, source IDs remain stable across repeated reads, invalid timestamps are skipped, PowerShell `Get-WinEvent` is invoked with a bounded query, platform and log-name restrictions are enforced, and PowerShell access failures are reported. The PowerShell interaction is mocked in this QA environment; a live query against an actual Windows host has not been performed.

Alert Management now exposes exactly three ingestion methods: **Event Viewer** (System log only), **Generated Data** (new UUID-backed records on each activation) and **Imported Files** (CSV/JSON). Application and Security Event Viewer logs are not offered. Direct Event Viewer ingestion requires the Streamlit process to run on Windows; a cloud deployment cannot read local Event Viewer records from a visitor's PC.

### Defects identified and fixed during QA

1. **Test invocation path:** Plain `pytest -q` initially failed collection because the project root was not on pytest's import path. Added `pytest.ini` with `pythonpath = .` and `testpaths = tests`; plain `pytest -q` now runs successfully.
2. **Misleading timeline message:** Saving an unchanged severity value was represented as a severity *change* from the same value to itself. Timeline generation now distinguishes a real change from a reaffirmed decision (`Alert severity reaffirmed`). Regression coverage was added.
3. **Duplicate timeline link entries:** Each alert-link event was synthesized from both `case_timeline` and `case_alerts`, causing duplicate timeline rows. Timeline construction now uses the case audit log as the single source for link/unlink events; a regression test verifies one link event and one unlink event while retaining association history.
4. **Incomplete sample files:** The example CSV and JSON initially contained only three records. Both are now consistent 20-record synthetic datasets.
5. **Missing standalone database setup instructions:** Added `scripts/initialize_database.py` and documented it in the technical report and README.
6. **Dashboard and PDF structure alignment:** Updated navigation to the seven required sections, added active-incident and pending-assessment dashboard metrics, and expanded incident analytics to include priority, trend, status, financial impact, category, affected system and average resolution time. Domain rings still represent alert-category shares rather than infrastructure uptime.

The scenario test was also corrected to use the mathematically accurate 24-hour total. With the supplied values, 24 hours gives workforce USD 6,000 + service USD 2,400 + incident response USD 0 + recovery USD 500 + exposure USD 500 = **USD 9,400**. This was an incorrect test expectation, not an application calculation defect.

## 5. PDF project-structure alignment checks

The application navigation now exposes the seven primary sections named in `SOC_Project_Final_Structure.pdf`: Dashboard, Alert Management, Alert Investigation, Incident Management, Financial Impact, Incident Reports, and Threat & Incident Analytics. Settings remains a supporting configuration page.

Additional changes made for alignment:

1. Alert Management and Alert Investigation are separate pages. The alert register includes alert ID/name, description, source/destination IP when supplied, hostname, timestamp, severity, classification and investigation status.
2. Alert Investigation provides general recommended-response suggestions and actions to create an incident with the current alert linked or link that alert to an existing incident.
3. Incident Management stores dedicated containment and remediation actions in SQLite, alongside notes, related alerts, progress/status and a timeline.
4. Incident Reports include containment/remediation actions, technical alert fields, investigation notes/timeline and financial estimates/scenarios.
5. Threat & Incident Analytics includes incident priority, creation trend, status, estimated impact by incident, attack category, affected system and average resolution time, plus supporting alert-level analytics.

6. The application-wide brand header uses the supplied SOC Alert Triage & Financial Impact artwork and exact tagline/one-line description. The global search bar and top-right settings shortcut were removed; Settings remains available from the compact, evenly spaced left navigation.
7. Alert Management offers exactly three log-ingestion methods: System-only Windows Event Viewer, newly generated synthetic data and imported CSV/JSON files. Application and Security event channels are not offered. A platform limitation message explains that a cloud-hosted app cannot access the user's local Windows logs.

The extra regression tests verify database persistence and generated PDF content for these changes. The Streamlit browser interface remains unverified in this build runtime because Streamlit is not installed; no browser-click or visual acceptance test is claimed.

## 6. New specification regression coverage

The additional regression coverage verifies these requirements from the latest edits:

- Each alert can be assigned **Confirmed** or **No Evidence** exposure status, and the alert register displays that status.
- An incident is treated as Confirmed when at least one active linked alert is Confirmed; it is No Evidence only when every active linked alert is No Evidence; mixed/unset cases remain Unassessed.
- Confirmed exposure requires Exposure Records greater than zero. The database rejects zero, negative, non-integral or unassessed saves. No Evidence forces Exposure Records to zero and Data Exposure Cost to zero without changing the other four cost formulas.
- The shared cost-per-record setting updates saved Confirmed assessments; No Evidence records remain at zero exposure cost.
- Event Viewer rejects all channels except System; the UI has precisely three ingestion methods.
- Multiple generated batches receive unique identifiers and do not duplicate previously stored alerts.
- Clear All Data removes records, resets settings and prevents automatic sample-data reseeding after restart.

The light/dark theme and collapsed-sidebar layout are covered by source/CSS review, not live browser automation. The Streamlit browser remains unavailable in this verification environment.

## 7. Checked-in database integrity

The existing project database was inspected without changing its records:

| Check | Actual result |
|---|---|
| SQLite `PRAGMA integrity_check` | `ok` |
| SQLite `PRAGMA foreign_key_check` | 0 violations |
| Alert records | 20 |
| Incident cases | 3 |
| Historical/active association rows | 6 |

## 8. Final QA assessment

The 17 requested backend/data workflows and the expanded automated regression suite (85 passed tests plus 30 passed subtests) passed. CSV and JSON QA examples each contain 20 records. SQLite integrity and foreign-key checks passed. Python compilation passed and generated PDF text was checked against database records, including containment/remediation content.

The Streamlit UI still requires a local clean-environment launch after installing `requirements.txt`. Because Streamlit could not be installed in this offline runtime, actual browser interaction and visual checks are explicitly **not claimed as passed**.
