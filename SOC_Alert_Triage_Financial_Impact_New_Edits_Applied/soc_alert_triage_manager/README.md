# SOC Alert Triage & Financial Impact

A modular SOC workflow application built with Python, Streamlit, Pandas, SQLite and Plotly. It provides exactly three alert-ingestion methods (Windows Event Viewer System log, freshly generated synthetic data, and imported CSV/JSON files), analyst triage, incident cases, exposure-aware financial impact estimates and PDF incident reports.

> **Product purpose:** Translating SOC noise into financial risk. An automated alert triage system that filters out false positives and quantifies the real-time financial exposure of every active threat.
>
> **Safety and scope:** The starter database and bundled demonstration datasets use fabricated data. When the app is running locally on Windows, analysts can optionally retrieve local Windows System event records through PowerShell `Get-WinEvent`. This reads logs from the computer hosting Streamlit; it is not a SIEM or endpoint-agent connector. A cloud-hosted app cannot read Event Viewer logs from a visitor's computer. Analyst names are audit labels, not authenticated identities. Financial values are estimates, not verified accounting losses.

## Features

- SOC dashboard with SQLite-backed alert, classification, severity, incident and financial KPIs; interactive charts and recent activity.
- Three log-ingestion methods in Alert Management: System-only Windows Event Viewer, fresh synthetic generation, and imported CSV/JSON files. All use validation and duplicate-ID handling.
- Searchable alert queue with date, severity, host, username, classification and investigation-status filters.
- Analyst triage decisions, investigation notes, timestamped audit history and per-alert Exposure Status (Confirmed / No Evidence).
- Incident case creation from Alert Investigation or Incident Management, with generated IDs, priority, owner, status and next review action.
- Dedicated containment and remediation action records, case notes, linked evidence and a chronological incident timeline.
- Many-to-many alert association: an alert may be linked to multiple cases; unlinking it from one case does not delete it.
- Close/reopen workflows, case notes and a chronological incident timeline. Missing timestamps remain visible and are marked unavailable; unchanged triage decisions are labelled as reaffirmed rather than changed.
- Case-level financial assessment driven by the Exposure Status of its linked alerts and a single shared cost-per-record assumption stored in SQLite. Confirmed exposure requires at least one Exposure Record; No Evidence forces zero records and zero data-exposure cost.
- Workforce, service, incident response, recovery and data-exposure calculations with step-by-step breakdowns and 2-, 8- and 24-hour scenarios.
- PDF incident reports generated from current SQLite case, alert, note, containment/remediation, timeline and financial records.
- Incident analytics for priority/severity, creation trends, status, estimated financial impact, attack category, affected systems and average resolution time.
- Persistent SQLite settings, audit data, associations and assessments, plus a Clear All Data action that deletes operational records and prevents automatic demo-data reseeding.
- Dark and light themes with coordinated surfaces, text and borders; the main content uses the available viewport width when the left navigation is collapsed.
- Streamlined interface styling with low-priority helper text and instructional subtitles removed.

## Project structure

```text
soc_alert_triage_manager/
├── app.py                         # Streamlit entry point and navigation
├── config.py                      # Paths, constants, defaults and allowed values
├── requirements.txt               # Runtime dependencies
├── requirements-dev.txt           # Runtime dependencies plus pytest
├── pytest.ini                     # Test discovery and project import path
├── README.md                      # Setup and usage instructions
├── assets/
│   ├── brand_hero.png             # Supplied product artwork
│   ├── brand_shield.png           # Compact shield crop for the UI
│   └── style.css                  # Responsive dark/light SOC dashboard styling
├── data/
│   ├── soc_triage.db              # SQLite database with synthetic starter records
│   ├── alerts.csv                # Expanded 38-record synthetic alert dataset
│   ├── alerts.json               # Matching JSON dataset
│   ├── sample_alerts.csv          # Original 20-record baseline QA fixture
│   ├── sample_alerts.json         # Matching baseline JSON fixture
│   └── DATA_DICTIONARY.md         # Dataset scope, field definitions and examples
├── docs/
│   ├── FINAL_DELIVERABLES.md      # Package contents and validation summary
│   ├── QA_TEST_REPORT.md          # Workflow tests and suite results
│   ├── TECHNICAL_REPORT.md        # University technical report (Markdown)
│   ├── UI_DESIGN_UPDATE.md        # Branding, frontend and source-mode changes
│   ├── SOC_Alert_Triage_Technical_Report.docx # Editable university report
│   └── SOC_Alert_Triage_Technical_Report.pdf  # Rendered report for reading/printing
├── scripts/
│   ├── initialize_database.py     # Initialize/migrate the local SQLite database
│   └── generate_synthetic_alert_dataset.py # Regenerate the expanded CSV/JSON dataset
├── modules/
│   ├── database.py                # SQLite schema, migrations, seed data and queries
│   ├── utils.py                   # Parsing, validation, filters and calculations
│   ├── ui.py                      # Shared branded page headers and visual helpers
│   ├── event_viewer.py            # System Event Viewer ingestion and unique synthetic generator
│   ├── dashboard.py               # SOC overview and interactive dashboard charts
│   ├── alert_triage.py             # Alert import, queue and analyst decisions
│   ├── threat_analytics.py         # Threat and alert analytics
│   ├── case_management.py          # Incident cases, links, notes and timeline
│   ├── financial_impact.py         # Financial assessment and scenarios
│   ├── reports.py                  # PDF generation and report download page
│   └── settings.py                 # Persistent application settings
└── tests/
    ├── test_alert_triage.py        # Import validation, duplicates and alert audit tests
    ├── test_case_management.py     # Case lifecycle, associations and timeline tests
    ├── test_dashboard_data.py      # SQLite dashboard query tests
    ├── test_financial_impact.py    # Financial formulas and persistence tests
    ├── test_reports.py             # PDF report data and content tests
    ├── test_utils.py               # Parsing and calculation helper tests
    ├── test_end_to_end_qa.py       # The 17 requested end-to-end data workflow tests
    ├── test_synthetic_dataset.py   # Expanded synthetic CSV/JSON dataset validation
    ├── test_event_viewer.py        # System Event Viewer and unique synthetic-generation tests
    ├── test_data_management.py     # Clear-data and database integrity regressions
    └── test_pdf_structure_features.py # PDF-aligned incident workflow regressions
└── .gitignore
```

## Requirements

- Python 3.10 or newer.
- pip and a virtual environment.
- The packages in `requirements.txt` for the application.
- The packages in `requirements-dev.txt` to run the automated tests.

## Install and run

### Windows PowerShell

```powershell
cd soc_alert_triage_manager
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python scripts/initialize_database.py
python -m streamlit run app.py
```

### macOS / Linux

```bash
cd soc_alert_triage_manager
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python scripts/initialize_database.py
python -m streamlit run app.py
```

Streamlit prints a local URL, normally `http://localhost:8501`. Open that address in a browser.

## Database setup and persistence

The local database is `data/soc_triage.db`. The application calls `init_db()` when it starts. It creates or migrates the SQLite schema and seeds 20 sample alerts plus three example incident cases on a fresh database. After **Clear All Data** is used, a database marker prevents the next restart from automatically repopulating demo records.

The standalone setup command is safe to run more than once:

```bash
python scripts/initialize_database.py
```

It creates missing schema and seed data when needed. It does not delete or reset existing data. Alert decisions, alert/case notes, case links, status changes, financial assessments and settings remain in SQLite after restarting the application.

To remove stored application records from the interface, open **Settings → Clear All Data**, confirm the destructive action and click **Clear All Data**. Alerts, incidents, linked-alert history, assessments, notes and activity history are deleted; settings return to their defaults. The app remains empty after restart until new data is added through one of the three ingestion methods. The action is permanent, so export any required reports before using it.


## Windows Event Viewer ingestion

Open **Alert Management → Add logs**. The page provides exactly three ingestion methods:

1. **Event Viewer** — reads the local Windows **System** event log only. Application and Security logs are not offered or queried. Choose a look-back window (1–720 hours) and a maximum of 1–1,000 System events.
2. **Generated Data** — creates a new synthetic batch each time the button is pressed. Every generated alert receives a fresh UUID-based identifier and batch-specific evidence; duplicate IDs within a batch are rejected, while SQLite skips any ID already stored.
3. **Imported Files** — uploads CSV or JSON records using the nine-field schema documented below.

Event Viewer runs PowerShell `Get-WinEvent` on the same computer hosting the Streamlit process. The Windows account running the app must have permission to read the System log. Event IDs are made stable from the computer, log, provider and record ID, so importing the same event again is skipped as a duplicate. The original Event Viewer fields and message are preserved in the alert evidence JSON. Severity mapping is a triage starting point, not a final security verdict; analysts should validate the event and decide its classification.

**Local Windows requirement:** direct Event Viewer ingestion is available only when the application itself runs on Windows. A cloud-hosted app cannot read the Event Viewer on a visitor's computer. Use Generated Data or Imported Files in remote environments.

## Synthetic alert demonstration dataset

The expanded import-ready dataset is `data/alerts.csv` and `data/alerts.json`. Both contain the same 38 fictional records and the exact nine-column alert schema. The JSON records are stored inside an `alerts` array. The records cover routine activity, suspicious authentication, unusual network traffic, malware detections, privilege changes, sensitive file access, possible data exposure and potential false positives. Related alert groups are documented in `data/DATA_DICTIONARY.md`.

To regenerate both files deterministically:

```bash
python scripts/generate_synthetic_alert_dataset.py
```

Upload either file from **Alert Management → Add logs → Imported Files**. The 38 `ALT-SYN-*` alert IDs are distinct from the 20 original `ALT-DEMO-*` baseline records in the starter SQLite database. The original `sample_alerts.*` files remain as QA fixtures for the previously documented 17-workflow test run.

## Alert Management and Alert Investigation

1. Open **Alert Management** and enter the analyst name.
2. Expand **Add logs**, open **Imported Files** and upload a `.csv` or `.json` file.
3. Include all nine canonical columns: `alert_id`, `timestamp`, `source`, `username`, `host`, `source_ip`, `event_type`, `description`, `severity_hint`.
4. `alert_id` and `timestamp` must contain valid values. Other fields may be blank. Timestamps with a timezone are normalized to UTC; a blank severity hint defaults to Medium. Original source values are retained as JSON.
5. Review validation messages and the import preview, then click **Import validated alerts**. Duplicate IDs are skipped.
6. Search or filter the queue by date, severity, host, username, classification and investigation status. The register displays alert ID/name, description, source and destination IP (when supplied), hostname, detection time, severity, investigation status and Exposure Status.
7. Select an alert and click **Open selected alert for investigation**. On **Alert Investigation**, inspect the original event/evidence, record analyst findings, update classification/severity/status/assignee, and review general recommended response suggestions.
8. From the selected alert, create a new incident case with the alert linked automatically, or add the alert to an existing incident.

Allowed classifications: **True Positive**, **False Positive**, **Needs Review**. Allowed severities: **Critical**, **High**, **Medium**, **Low**. Allowed alert statuses: **New**, **Investigating**, **Escalated**, **Resolved**, **Closed**. Decisions and notes are saved with analyst attribution and UTC timestamps. Exposure Status is set for each investigated alert to either **Confirmed** or **No Evidence**.

## Incident Management

1. Open **Incident Management** to view, create and manage incident cases. A case can also be created directly from **Alert Investigation**.
2. The application generates a year-based unique case ID, for example `INC-2026-0001`.
3. One case may contain multiple alerts, and the same alert may also be linked to other cases.
4. Edit case details and alert associations from the case workspace. Record separate **Containment actions** and **Remediation actions**. Closing and reopening are explicit status actions and are saved to the timeline.
5. Add investigation notes. Notes include the analyst name and time.
6. Review the chronological timeline, which combines case lifecycle events, linked alert detection times, classification/severity history, analyst notes and association events. Missing or invalid timestamps are retained and clearly marked.

## Financial Impact

Open **Financial Impact** and select an incident, or expand the assessment inside **Incident Management**. The case-specific inputs are affected employees, employee hourly cost, downtime, service/business cost per hour, incident response cost, recovery cost and **Exposure Records**. The page retrieves the incident's Exposure Status from its linked alerts. An incident is treated as Confirmed if any currently linked alert is Confirmed; it is treated as No Evidence only when every currently linked alert is No Evidence; otherwise the incident remains Unassessed and cannot be financially assessed.

The global **Shared cost per affected record** assumption is configured once under **Settings**. It is not separately editable in an incident assessment. When the global value changes, all saved assessments are recalculated using that shared rate.

Formulas:

- Workforce cost = affected employees × employee cost per hour × downtime hours.
- Service cost = service/business cost per hour × downtime hours.
- Incident response cost = estimated investigation, forensics, specialist support, legal or notification costs.
- Recovery cost = estimated recovery cost.
- Data exposure cost = Exposure Records × shared cost per record when Exposure Status is Confirmed; it is USD 0.00 when Exposure Status is No Evidence.

When exposure is Confirmed, Exposure Records must be greater than zero and the application prevents saving an empty or zero value. When No Evidence is selected on all linked alerts, Exposure Records is automatically set to zero and the input is disabled. The database also enforces these rules, so bypassing the interface cannot save an invalid assessment.
- Total estimated impact = workforce + service + incident response + recovery + data exposure.

The scenario table compares 2-, 8- and 24-hour downtime. Workforce and service costs change with downtime; incident response, recovery and data exposure costs remain fixed within each assessment. Select which scenario should be highlighted in the PDF report.

All values are estimates based on synthetic or analyst-supplied information, not actual or verified financial losses.

## Incident Reports

Open **Incident Reports**, select a case and use **Generate and download PDF report**. The report is assembled from current SQLite case details, linked alerts, saved notes, containment and remediation actions, timeline, financial assessment, report currency and selected scenario. It includes alert identity and triage fields (including destination IP when supplied), case review action, cost calculations, scenario comparison and page numbers. Optional sections are omitted when no matching records exist; missing data is not invented.

## Run the automated tests

Install the development requirements:

```bash
pip install -r requirements-dev.txt
pytest -q
```

Run only the 17 requested workflows:

```bash
pytest -q -v tests/test_end_to_end_qa.py
```

The actual workflow test results, expected outcomes, limitations and checked-in SQLite integrity results are documented in [`docs/QA_TEST_REPORT.md`](docs/QA_TEST_REPORT.md). Technical architecture and data model details are in [`docs/TECHNICAL_REPORT.md`](docs/TECHNICAL_REPORT.md). Synthetic field definitions and correlation examples are in [`data/DATA_DICTIONARY.md`](data/DATA_DICTIONARY.md). The expanded 38-record dataset is also covered by `tests/test_synthetic_dataset.py`.

## University project notes and limitations

- The bundled sample data is fabricated. Direct Event Viewer ingestion is limited to the local Windows host and does not provide a live SIEM, endpoint-agent, firewall or cloud-account connector.
- Analyst names are entered labels; there is no identity provider or authentication system.
- SQLite is appropriate for a local academic demonstration and single-user testing, not a high-volume or concurrent production SOC.
- No production response automation or external threat-intelligence lookups are implemented.
- Financial estimates depend on assumptions and should not be represented as actual losses.
- Browser-level and concurrent multi-user testing should be completed in the target local environment after dependency installation.

## Technical and QA reports

The complete university-level technical report is available as an editable Word document (`docs/SOC_Alert_Triage_Technical_Report.docx`), a PDF (`docs/SOC_Alert_Triage_Technical_Report.pdf`) and Markdown (`docs/TECHNICAL_REPORT.md`). It covers the 17 requested sections, the financial formulas, the 2/8/24-hour scenarios, testing evidence and limitations. Screenshot placeholders are provided for images captured after launching the application locally.

The latest recorded automated run for the revised project is `pytest -q` with 85 passed tests and 30 passed subtests, including the original 17 workflow checks and regression checks for exposure status, financial validation, System-only Event Viewer ingestion, unique synthetic batches, Clear All Data, response actions, incident analytics and PDF report content. The live Streamlit browser UI was not launched in the offline verification runtime; see `docs/QA_TEST_REPORT.md` for test scope and limitations.
## Dashboard interface

The dashboard uses the SOC Alert Triage & Financial Impact brand header, a compact left navigation rail, three live circular KPI cards, operational queue metrics for alerts awaiting investigation and incidents awaiting financial assessment, an hourly alert-volume chart, alert disposition progress indicators, a recent analyst activity feed, and alert-category activity rings. The former global top search bar and top-right settings shortcut are removed; Settings remains available in the left navigation. KPI values, hourly trends, dispositions, activity and domain shares are read from SQLite on each dashboard refresh. The domain rings show the share of saved alerts categorized as Network, Endpoint, Cloud or Identity; they are not infrastructure-uptime measurements.
