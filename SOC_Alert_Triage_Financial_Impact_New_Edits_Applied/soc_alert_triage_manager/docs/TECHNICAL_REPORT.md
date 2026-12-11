# SOC Alert Triage & Financial Impact
## University-Level Technical Report

**Project type:** University cybersecurity application project  
**Report date:** 11 December 2026  
**Student:** [Insert student name]  
**Student ID:** [Insert student ID]  
**Module / course:** [Insert module name]  
**Institution:** [Insert institution]  

## Report scope and evidence note

This report describes the implementation found in the project source code and the test evidence recorded in `docs/QA_TEST_REPORT.md`, supplemented by the latest regression run. It does not claim that the live Streamlit browser UI was launched. Placeholders are included where screenshots should be captured from a locally running application.

## 1. Introduction

Security Operations Centres (SOCs) monitor information systems for events that may indicate malicious activity, policy violations, service disruption or exposure of sensitive information. Analysts receive alerts from different security controls and must decide which events require investigation, which are benign and which should be grouped into a wider incident. These tasks involve more than reading an alert: analysts need to preserve evidence, record decisions, coordinate case ownership and communicate the possible business consequences.

SOC Alert Triage & Financial Impact is a local web application developed as a university cybersecurity project. It demonstrates a connected workflow: System-only Windows Event Viewer ingestion, fresh synthetic generation or imported CSV/JSON files, analyst triage, incident case management, exposure-aware financial calculations, dashboard analytics and PDF incident reporting. The bundled starter records are fabricated. When the app runs locally on Windows, a PowerShell Get-WinEvent connector reads only the System event log from the host computer. It does not connect to a SIEM, endpoint agent, firewall, cloud tenant or remote production network.

This report describes the implemented design and workflow, explains how records move through the application, documents the financial model and summarizes the available verification evidence. It also distinguishes verified backend functionality from browser-level activity that has not been tested in the available environment.

## 2. Problem Statement

Security alerts are often stored and reviewed as separate events. This can make it difficult for a student or small lab team to identify which alerts are related, understand what has already been investigated, and maintain a consistent record of decisions. When an alert is marked as a false positive or escalated, the reason and analyst responsible should be traceable. When several alerts describe one suspected event, they should be grouped under one case without losing their original identities.

A second problem is that technical incidents can have operational and financial consequences. Downtime may affect staff productivity and service delivery; incident response and recovery work may create additional costs; and potentially exposed records may represent a further estimated impact. Without a transparent calculation method, a case summary may describe technical severity but not explain the assumptions behind a business-impact estimate.

The project addresses these learning needs by combining alert triage, case records, a chronological audit timeline and a configurable financial estimate in one persistent application. It is not intended to replace enterprise incident response platforms or produce legally or financially audited loss estimates.

## 3. Project Aim and Objectives

The aim is to design and implement a beginner-accessible SOC workflow application that allows analysts to add logs through System-only Windows Event Viewer, freshly generated synthetic data or imported CSV/JSON files; assess and classify alerts; record exposure status; associate related alerts with incident cases; estimate business impact; and produce a structured incident report.

### Objectives

- Provide a dashboard whose KPI cards and charts are derived from the current SQLite records.

- Accept CSV and JSON alert data using a defined nine-field schema and validate uploaded records before insertion.

- Allow analysts to search and filter alerts, update severity and investigation status, select a classification and add timestamped notes.

- Create incident cases with unique IDs and support many-to-many relationships between alerts and cases.

- Maintain an auditable incident timeline containing case events, alert timestamps, triage history and investigation notes.

- Calculate workforce, service, incident response, recovery and data-exposure cost estimates using transparent formulas and one shared cost-per-record setting.

- Compare 2-hour, 8-hour and 24-hour downtime scenarios and allow a scenario to be selected for a case report.

- Generate PDF incident reports from saved case, alert, timeline and financial assessment data.

- Verify core business logic using automated tests and document untested areas honestly.

## 4. System Requirements

### 4.1 Functional requirements

| ID | Requirement | Implementation evidence |
| --- | --- | --- |
| FR-01 | Display SOC alert, severity, classification, case and financial overview. | SQLite-backed dashboard KPI and chart queries in modules/dashboard.py and modules/database.py. |
| FR-02 | Import CSV and JSON alert files with schema validation. | Strict nine-field parser in modules/utils.py; import workflow in modules/alert_triage.py. |
| FR-03 | Search and filter alerts by relevant attributes. | Search and filters for date range, severity, host, username, classification and status. |
| FR-04 | Save analyst classification, severity, status and notes. | Alert row updates plus alert_history and alert_notes tables. |
| FR-05 | Create and maintain incident cases. | Case create/update/status operations and case workspace. |
| FR-06 | Associate multiple alerts with cases and retain association history. | case_alerts many-to-many table with linked_at and unlinked_at. |
| FR-07 | Generate a chronological case timeline. | Case timeline query combines case, alert and analyst event records. |
| FR-08 | Assess financial impact per incident. | One financial_assessments record per case, linked by case_id. |
| FR-09 | Use a shared cost-per-record assumption. | Persistent settings key cost_per_record; assessments are recalculated when the shared rate changes. |
| FR-10 | Compare downtime scenarios and select one for reporting. | 2, 8 and 24-hour scenario calculations; report_scenario_hours saved with assessment. |
| FR-11 | Export an incident PDF. | ReportLab PDF builder in modules/reports.py. |
| FR-12 | Retain application records after restart. | SQLite persistence and initialization/migration script. |
| FR-13 | Provide exactly three alert-ingestion methods. | Alert Management tabs for System Event Viewer, Generated Data and Imported Files; the Event Viewer connector is restricted to System. |
| FR-14 | Record Exposure Status and apply it to incident financial assessments. | Per-alert Confirmed / No Evidence decision; database-derived incident status; positive Exposure Records validation and zero exposure cost for No Evidence. |
| FR-15 | Allow the analyst to remove all stored operational data. | Clear All Data action deletes alert, incident, assessment, note, association and activity records, resets settings and suppresses automatic demo seeding. |
| FR-16 | Provide a functional light/dark theme and responsive navigation layout. | Sidebar theme toggle, light-mode CSS overrides and flexible main-content width when the sidebar collapses. |
| FR-17 | Generate distinct synthetic alert records on demand. | UUID-based batch generator with unique-ID validation and duplicate-safe SQLite insertion. |

### 4.2 Non-functional requirements

- Usability: the Streamlit interface uses labelled navigation, forms, tables and validation feedback, with a dark SOC theme and a corresponding light mode.

- Maintainability: functionality is separated into Python modules for the dashboard, triage, case management, finance, reports, settings and persistence.

- Data integrity: SQLite primary keys, foreign keys, transactions and duplicate checks protect relationships and stored records.

- Traceability: analyst actions and notes include an actor label and timestamp.

- Portability: the README provides virtual-environment installation and launch commands for Windows, macOS and Linux.

- Safety: bundled demonstration records are synthetic. The local Windows Event Viewer connector reads only the System log on the machine hosting Streamlit; it is not a remote SIEM or EDR integration.

The application is a local academic demonstration. It does not currently provide verified user authentication, enterprise role-based access control, multi-user concurrency testing or production deployment hardening.

## 5. Technologies Used

| Technology | Role in the project |
| --- | --- |
| Python | Main programming language for the Streamlit application, data processing, database operations and calculation logic. |
| Streamlit | Provides the local web interface, sidebar navigation, forms, file upload controls, tables and dashboard layout. |
| Pandas | Reads CSV files, normalizes tabular data, creates DataFrames and supports alert filtering and aggregation. |
| SQLite | Embedded relational database used to persist alerts, cases, associations, notes, audit history, financial assessments and settings. |
| Plotly | Creates interactive dashboard and financial charts. |
| ReportLab | Generates structured landscape A4 PDF incident reports. |
| pypdf | Opens generated PDFs in automated tests and extracts text for content-verification checks. |
| pytest | Runs the automated application and workflow test suite. |

The runtime dependencies and their supported version ranges are listed in requirements.txt. Test dependencies are included through requirements-dev.txt. SQLite is provided through Python’s standard library and does not require a separate database server.

## 6. System Architecture

The application follows a modular, local, three-layer arrangement. The Streamlit presentation layer receives analyst input and displays results. The application/service layer validates uploads, coordinates workflows, applies calculations and prepares report content. The data layer uses SQLite for durable storage. Python modules call the database functions rather than embedding database logic in each page.

| Layer | Components | Responsibility |
| --- | --- | --- |
| Presentation | app.py; modules/dashboard.py; modules/alert_triage.py; modules/event_viewer.py; modules/case_management.py; modules/financial_impact.py; modules/reports.py; modules/settings.py; modules/threat_analytics.py | Navigation, forms, source ingestion, user input, tables, KPI cards and visual feedback. |
| Application logic | modules/utils.py and shared workflow functions | File validation, timestamp normalization, Windows event normalization, filtering, triage workflow, case operations, scenario calculations and PDF assembly. |
| Persistence | modules/database.py; data/soc_triage.db | Schema creation, safe migrations, queries, inserts, updates, transaction handling and record retrieval. |
| Assets and supporting data | assets/brand_hero.png; assets/brand_shield.png; assets/style.css; data/alerts.csv; data/alerts.json; scripts/ | Product artwork, theme styling, demonstration datasets, database initialization and dataset generation. |

At application startup, app.py configures the Streamlit page, initializes or migrates the database and applies the shared theme. The sidebar routes the analyst to Dashboard, Alert Management, Alert Investigation, Incident Management, Financial Impact, Incident Reports, Threat & Incident Analytics and the supporting Settings page. Each module reads and writes the same SQLite database. The dashboard uses a Streamlit fragment that requests a fresh database snapshot every 15 seconds.

### 6.1 Data flow

- An analyst adds logs through one of exactly three Alert Management methods: System-only Windows Event Viewer, freshly generated synthetic data, or imported CSV/JSON files.

- The corresponding loader or parser validates and normalizes the records, retaining validation messages and original evidence.

- Validated records are inserted into SQLite; duplicate alert IDs are skipped.

- The analyst reviews an alert and saves its classification, severity, investigation status or notes.

- Related alerts are linked to an incident case, where case updates and notes create timeline events.

- The financial module reads the shared cost assumption, calculates costs and saves the assessment under the case ID.

- The PDF report module retrieves current saved records and builds the incident report.

Figure placeholder: insert a system architecture diagram showing Streamlit UI → Python modules → SQLite database, with CSV/JSON and local Windows Event Viewer ingestion entering through the alert triage workflow, and PDF output leaving through the report module.

## 7. Database Design

The application uses SQLite in a single database file at data/soc_triage.db. The persistence layer opens connections with foreign-key enforcement enabled and uses write-ahead logging (WAL). A transaction context commits successful operations and rolls back when an exception occurs. Database initialization creates missing tables and applies in-place migrations so earlier project databases can be upgraded without intentionally deleting existing records.

| Table | Purpose and important relationships |
| --- | --- |
| alerts | One row per alert. alert_id is the primary key. Stores normalized alert fields, current severity/classification/status, analyst assignment, timestamps, original_data_json, source filename and import time. |
| alert_history | Append-only audit entries for alert field changes. References alerts.alert_id and records action, field, old/new values, analyst and timestamp. |
| alert_notes | Investigation notes attached to alerts. References alerts.alert_id and stores note text, analyst and timestamp. |
| cases | One row per incident. case_id is the primary key. Stores title, description, owner, priority, status, created/updated/closed times and next review action. |
| case_alerts | Many-to-many link between cases and alerts. Composite primary key (case_id, alert_id); includes linked_at and unlinked_at to retain link history. |
| case_notes | Investigation notes attached to cases, with author and timestamp. |
| case_timeline | Case event history such as creation, status changes, link/unlink activity, notes and assessment-related events. |
| financial_assessments | At most one current assessment per case (case_id is unique). Stores cost inputs, calculated values, selected scenario and update timestamp. |
| settings | Key/value store for persistent application settings, including cost_per_record and currency. |
| activities | Recent application and analyst activity feed entries with event, details, actor and timestamp. |

The case_alerts relationship is many-to-many: one incident can contain several alerts, and the same alert can be associated with more than one incident. Unlinking an alert records an unlinked_at value rather than removing the historical association row. Foreign-key relationships connect notes and audit records to their parent records. Case and alert identifiers are generated or validated before insertion.

### 7.1 Current database snapshot

At the time of report preparation, the checked-in starter database contained 20 alert records, 3 incident cases and 6 case-alert association rows. It contained 3 case notes, 3 case timeline entries, 4 settings and 1 activity entry. It had no saved financial assessments at that snapshot. This is a snapshot of the distributed starter database, not a fixed application limit; the analyst can import further alerts and create assessments.

The current database integrity check returned “ok” and PRAGMA foreign_key_check returned zero violations.

## 8. Application Modules

| Module or file | Purpose |
| --- | --- |
| app.py | Streamlit entry point, database initialization, branded theme application and compact sidebar page routing. |
| config.py | Application name, local data and asset paths, allowed severity/classification/status values and default settings. |
| modules/database.py | SQLite schema, migrations, seeding, transactions, data access, alert updates, case lifecycle, assessments, dashboard queries and activity history. |
| modules/utils.py | Strict alert-file parsing, timestamp normalization, filtering, currency formatting and financial scenario calculations. |
| modules/ui.py | Shared branded page header, section heading and metric-card presentation helpers. |
| modules/event_viewer.py | Local Windows Event Viewer query, event normalization, severity suggestions and evidence preservation. |
| modules/dashboard.py | SQLite-backed dashboard metrics, interactive Plotly charts, recent activity and automatic refresh. |
| modules/alert_triage.py | CSV/JSON and source-mode ingestion workflow, searchable alert queue, filters, alert detail, classification, severity, status and notes. |
| modules/threat_analytics.py | Additional alert and threat analytics views. |
| modules/case_management.py | Case creation, editing, priority, owner, alert associations, notes, close/reopen actions and timeline. |
| modules/financial_impact.py | Case-level financial inputs, cost breakdown, interactive financial chart, scenario table and selected report scenario. |
| modules/settings.py | Persistent global configuration, including the shared cost-per-record assumption and currency. |
| modules/reports.py | Reads saved incident data and generates the PDF report. |

The project is separated so that interface code and persistence logic can be maintained independently. The modules use the shared database functions, which reduces the risk of different pages applying inconsistent calculations or storing data in unrelated formats.

Figure placeholder: insert a screenshot of the live SOC dashboard after launching the application locally. The screenshot should show the three circular KPI cards, operational investigation/financial-assessment queues, hourly alert-volume chart, alert disposition indicators, recent analyst activity and technology-domain rings.

## 9. Alert Import and Validation

The file importer accepts CSV and JSON files. Both formats must provide the same nine canonical fields: alert_id, timestamp, source, username, host, source_ip, event_type, description and severity_hint. Header names are normalized for case and whitespace before validation. For CSV, Pandas reads the file as strings; for JSON, the parser accepts an array of objects or an object containing an alerts, data or results array.

| Field | Purpose | Value handling |
| --- | --- | --- |
| alert_id | Unique alert identifier. | Required column and non-blank value; duplicate IDs are skipped during insertion. |
| timestamp | Time at which the event was detected. | Required column and valid non-blank value; parsed and normalized to UTC. |
| source | Control, log or source that produced the event. | Column required; blank content allowed. |
| username | Account identifier associated with the event, when available. | Column required; blank content allowed. |
| host | Computer, host or asset associated with the event, when available. | Column required; blank content allowed. |
| source_ip | Source IP address represented by the event. | Column required; blank content allowed. |
| event_type | Short alert or event label. | Column required; blank content allowed. |
| description | Analyst-readable event description. | Column required; blank content allowed. |
| severity_hint | Severity suggested by the source data. | Column required; blank defaults to Medium; otherwise Critical, High, Medium or Low are accepted. |

The parser rejects an unsupported extension, an empty file, an invalid file structure, missing canonical columns, blank alert IDs, invalid timestamps and unsupported non-blank severity values. It reports row-level validation messages and retains valid rows when other rows in the same file are invalid. The original imported fields are serialized to original_data_json, and the application also stores the original filename and import time. Application fields such as classification and investigation status are initialized separately from the source record.

The shipped demonstration data includes a baseline 20-record sample CSV/JSON fixture and a separate 38-record synthetic dataset in data/alerts.csv and data/alerts.json. The expanded JSON file wraps its 38 records in an alerts array. Its records include routine events, suspicious logins, failed authentication, unusual network activity, malware detections, privilege changes, suspicious file access, false-positive examples and potential data exposure.


### Windows Event Viewer source

Alert Management provides exactly three ingestion methods: Event Viewer, Generated Data and Imported Files. Event Viewer uses PowerShell `Get-WinEvent` to query the local Windows System log only; Application and Security logs are not selectable or queried. The analyst sets a look-back window and a maximum event count. The query is bounded to 1–720 hours and 1–1,000 events.

Each returned record is normalized into the alert schema with a UTC timestamp, computer name, event provider, log name, event ID, user SID when available, message, level and original event payload. A stable alert ID is derived from the machine, log, provider and record ID so duplicate re-imports can be skipped. The original event payload is preserved in `original_data_json`. Severity is mapped from the Windows level and selected security event IDs as a triage suggestion; analysts must validate the event and set the final classification.

Direct Event Viewer ingestion requires the application process to run on Windows with permission to read the System log. When hosted on a remote/cloud server, the app can only query that server's logs, not the visitor's Windows computer. In that environment, Generated Data and Imported Files remain available. The Event Viewer execution path is covered by mocked PowerShell regression tests; a live query against a Windows host was not run in the available QA environment.

Figure placeholder: insert a screenshot showing an uploaded file, schema validation result, import preview and any duplicate/invalid-row messages.

## 10. Alert Classification and Triage

After import, each alert appears in the alert queue. Analysts can search the records and filter by date range, severity, host, username, classification and investigation status. A selected alert can be opened to review its event fields and update the assessment.

| Triage field | Allowed values |
| --- | --- |
| Classification | True Positive; False Positive; Needs Review. |
| Severity | Critical; High; Medium; Low. |
| Investigation status | New; Investigating; Escalated; Resolved; Closed. |

Classification is the analyst’s current assessment of whether the alert represents a real security event, a benign detection or a case requiring further analysis. Severity communicates the perceived level of urgency or impact. Investigation status records workflow progress. These are separate concepts: for example, an alert can be classified as a True Positive while its investigation remains In Progress.

When an analyst saves a decision, the current alert record is updated and a corresponding record is written to alert_history with the field name, previous value, new value, analyst label and timestamp. Investigation notes are stored in alert_notes. The activity feed is also updated for selected actions. The analyst name is an audit label supplied in the application; it is not proof of identity because no authentication provider is configured.

Figure placeholder: insert a screenshot of an individual alert detail panel showing classification, severity, status and the investigation-note form.

## 11. Incident Case Management

Incident cases provide a place to group related alerts and document the wider investigation. An analyst creates a case with a title, description, owner, priority, status, next review action and optional linked alerts. The system generates a year-prefixed unique case identifier, for example INC-2026-0001. The exact next sequence depends on IDs already present in the database.

Cases support Open, In Progress, On Hold and Closed statuses and Critical, High, Medium and Low priorities. Analysts can edit the case, change ownership or priority, update its status, modify the linked-alert set, add notes, close a case and reopen it. A status transition is saved to the case record and recorded in case_timeline. Notes record their author and creation time.

An alert can be associated with multiple cases, allowing an alert to support more than one investigation. The application keeps association history using linked_at and unlinked_at fields. Removing an association from one case does not delete the alert or erase the prior association record.

### 11.1 Incident timeline

The timeline combines case creation and status activity, alert detection times, alert classification and severity history, case notes, alert notes and alert association events. Parseable timestamps are normalized and ordered chronologically. When a source event has a missing or invalid timestamp, the timeline retains it and explicitly labels its time as unavailable rather than silently removing the event. The timeline builder avoids duplicating link/unlink events by using the case audit history as the single source for those events.

Figure placeholder: insert a screenshot of a case workspace showing case metadata, linked alerts, investigation notes and the chronological incident timeline.

## 12. Cyber Financial Impact Assessment

The financial impact module is available within an incident case and through the dedicated Financial Impact page. Each case can have one current saved assessment. The assessment records the business inputs, the calculated cost components, the selected report scenario and the update timestamp.

| Input | Meaning |
| --- | --- |
| Number of affected employees | Estimated number of staff affected by the incident or service interruption. |
| Average employee cost per hour | Analyst-supplied hourly cost assumption for each affected employee. |
| Estimated downtime hours | The case-specific downtime value used for the current assessment display. |
| Service/business cost per hour | Estimated hourly operational or business cost during downtime. |
| Estimated incident response cost | Fixed estimate for investigation, forensics, specialist response, legal or notification activities. |
| Estimated recovery cost | A fixed incident-specific recovery and restoration estimate. |
| Exposure Records | Number of records associated with a confirmed exposure; must be greater than zero when Exposure Status is Confirmed and is fixed at zero when Exposure Status is No Evidence. |

The Exposure Status for a selected incident is derived from the current linked alerts. If any linked alert is Confirmed, the incident status is Confirmed. The incident is No Evidence only when every currently linked alert is marked No Evidence; mixed or unset decisions leave it Unassessed. An Unassessed incident cannot be financially assessed. When Confirmed, the analyst must enter more than zero Exposure Records. When No Evidence, the application automatically sets Exposure Records to zero, disables that input and sets Data Exposure Cost to USD 0.00.

The cost-per-record assumption is not entered separately for every incident. It is configured once in Settings and stored in SQLite as the shared cost_per_record setting. Each assessment uses the current shared value. When the global rate changes, the persistence layer recalculates confirmed exposure costs and total impact for saved assessments so that all cases use a consistent assumption. The other four categories (workforce, business/service, incident response and recovery) retain their existing calculation formulas.

The user interface displays six financial KPIs: workforce cost, service cost, incident response cost, recovery cost, data exposure cost and total estimated impact. It also shows a component chart, a step-by-step textual calculation and a comparison table for the three downtime scenarios. The application labels these amounts as estimates based on synthetic or analyst-supplied information, not actual or verified financial losses.

Figure placeholder: insert a screenshot of the case-level financial assessment, including the six cost KPIs and scenario comparison table.

## 13. Financial Calculation Methodology

The financial model is deterministic: it applies the analyst-supplied inputs and the single shared cost-per-record assumption. Let E be the number of affected employees; C_e be the average employee cost per hour; H be the downtime hours; C_s be the service/business cost per hour; C_i be the estimated incident response cost; C_r be the estimated recovery cost; N be Exposure Records; and P be the configured shared cost per record. Data exposure cost is N × P only for Confirmed exposure; for No Evidence it is exactly zero.

**Workforce cost = E × C_e × H**

**Service cost = C_s × H**

**Incident response cost = C_i**

**Recovery cost = C_r**

**Data exposure cost = N × P**

**Total estimated impact = (E × C_e × H) + (C_s × H) + C_i + C_r + (N × P)**

The current assessment uses the downtime hours entered for that case. The scenario comparison recalculates the workforce and service components with H set to a scenario duration h, where h is 2, 8 or 24 hours:

**Scenario total T(h) = (E × C_e × h) + (C_s × h) + C_i + C_r + (N × P)**

The 2-hour, 8-hour and 24-hour scenarios are alternative assumptions for downtime, not three separate saved incidents. Workforce and service costs change in direct proportion to the scenario duration. Incident response, recovery and data exposure costs are fixed across all three scenarios because the formulas do not multiply them by downtime hours. The analyst can select one of the three scenarios to be highlighted in the incident PDF; the report still contains the full comparison.

| Component | 2-hour scenario | 8-hour scenario | 24-hour scenario |
| --- | --- | --- | --- |
| Workforce cost | E × C_e × 2 | E × C_e × 8 | E × C_e × 24 |
| Service cost | C_s × 2 | C_s × 8 | C_s × 24 |
| Incident response cost | C_i | C_i | C_i |
| Recovery cost | C_r | C_r | C_r |
| Data exposure cost | N × P | N × P | N × P |
| Total | Sum of five components | Sum of five components | Sum of five components |

### 13.1 Verified calculation example from QA

The recorded QA calculation for the current assessment produced workforce cost of USD 1,000.00, service cost of USD 400.00, incident response cost of USD 0.00, recovery cost of USD 500.00 and data exposure cost of USD 500.00. The sum of the five components is USD 2,400.00. The same QA run recorded scenario totals of USD 1,700.00 for 2 hours, USD 3,800.00 for 8 hours and USD 9,400.00 for 24 hours. Incident response, recovery and data exposure each remained fixed across all scenarios. The QA report records an independent Decimal-based manual calculation that matched the saved component and total values.

The default application currency is USD, but the currency setting is configurable. These values are calculations using synthetic or analyst-supplied assumptions and must not be interpreted as actual financial losses, a valuation of personal data, or an audited accounting result.

## 14. Testing and Results

Testing focused on parser validation, alert filtering and updates, SQLite persistence, incident relationships and timelines, financial calculations, scenario comparison and PDF content. The tests call the same parsing, filtering, database, calculation and report-building functions used by the Streamlit pages. Workflow tests use temporary databases so that test inserts do not alter the checked-in starter database.

| Test ID | Test description | Expected result | Recorded actual result | Outcome |
| --- | --- | --- | --- | --- |
| QA-01 | Import valid CSV | All valid sample rows accepted and inserted once. | 20 rows accepted and inserted; 0 skipped. | PASS |
| QA-02 | Import valid JSON | All valid sample rows accepted and inserted once. | 20 rows accepted and inserted; 0 skipped. | PASS |
| QA-03 | Missing required column | Reject the file and identify the missing field. | No rows accepted; validation identified severity_hint as missing. | PASS |
| QA-04 | Duplicate alert IDs | Do not insert the same alert ID twice. | Second copy skipped; database retained one matching alert. | PASS |
| QA-05 | Filter by host | Return only records for the selected host. | 2 records returned for VPN-GW-01; no other host included. | PASS |
| QA-06 | Filter by severity | Return only the selected severity. | 5 Critical records returned; count matched the unfiltered Critical total. | PASS |
| QA-07 | Change classification | Save classification and analyst audit record. | ALT-1001 saved as True Positive with QA analyst in alert_history. | PASS |
| QA-08 | Save investigation note | Persist note, analyst and timestamp. | Note retrieved from alert_notes with analyst and timestamp. | PASS |
| QA-09 | Restart and reload | A fresh process retrieves saved decision and note. | Separate Python process reopened database and retrieved classification, severity and note. | PASS |
| QA-10 | Create case with 3 alerts | Generate case ID and save all three links. | Case created with ALT-1001, ALT-1002 and ALT-1003 linked. | PASS |
| QA-11 | Chronological timeline | Events sorted by timestamp and event types present. | Ascending timestamps; creation, detection, triage, notes and status events present; each link event appeared once. | PASS |
| QA-12 | Update case status | Persist status and timeline event. | Case changed from Open to In Progress in SQLite and timeline. | PASS |
| QA-13 | Calculate financial impact | Components and total follow the formulas. | Workforce 1,000; service 400; incident response 0; recovery 500; exposure 500; total USD 2,400. | PASS |
| QA-14 | Compare scenarios | Workforce/service vary with downtime; incident response/recovery/exposure remain fixed. | Totals: USD 1,700 (2h), USD 3,800 (8h), USD 9,400 (24h); incident response USD 0, recovery USD 500 and exposure USD 500 in all scenarios. | PASS |
| QA-15 | Manual calculation check | Independent arithmetic equals application outputs. | Decimal-based independent calculation matched all cost components and total. | PASS |
| QA-16 | Export PDF | Generate a readable PDF with pages and text. | PDF signature valid; pypdf opened report and extracted non-empty text from each page. | PASS |
| QA-17 | PDF consistency | PDF content matches current case/application data. | Case details, 3 alert IDs, triage values, notes, timeline, current total and selected 24h scenario found in PDF text. | PASS |

### 14.1 Additional verification performed for this report

- Latest full automated run: pytest -q — 85 passed and 30 subtests passed.

- Targeted workflow run: pytest -q -v tests/test_end_to_end_qa.py — 17 passed.

- Python compilation: python -m compileall -q app.py config.py modules tests scripts — completed successfully.

- Database integrity: PRAGMA integrity_check returned ok; PRAGMA foreign_key_check returned zero rows.

- Starter database snapshot: 20 alerts, 3 cases and 6 case-alert association rows.

- Dataset validation: data/alerts.csv contains 38 records and data/alerts.json contains 38 objects under its alerts array.

Important limitation of the verification environment: Streamlit is not installed in the available runtime. Therefore the live browser interface was not launched and Streamlit widget interactions, visual browser rendering, responsive behavior and cross-browser behavior are not claimed as tested. The test results verify the underlying parsing, database, calculation and PDF logic. To complete visual acceptance testing, run the application from the README in a local environment with requirements.txt installed.

Screenshot placeholder: insert a screenshot of the running application and, separately, a screenshot of a generated PDF report. Do not use generated mock screenshots as evidence of a live test.

## 15. Limitations

- Source limitation: bundled examples are synthetic. Windows Event Viewer ingestion is a local-host option, not a remote SIEM/EDR connector; cloud-hosted deployments cannot read the user's PC logs.

- No authenticated identity provider: analyst names are labels entered by users and are not cryptographically or centrally verified.

- No production role-based access control: user permissions and approval workflows are not implemented as enterprise security controls.

- Local SQLite scope: SQLite is suitable for this single-user/local demonstration but is not validated here for high-volume or concurrent SOC operations.

- Rule-based workflow: the application organizes and records analyst decisions; it does not implement a production detection engine, automated threat-intelligence enrichment or machine-learning alert correlation.

- Financial assumptions: cost-per-record and hourly business costs are configurable assumptions. The model does not validate them against audited company data, contractual penalties, insurance terms or regulatory obligations.

- Browser verification: automated application logic and PDF tests passed, but a live Streamlit browser run and visual acceptance test were not completed in the available runtime.

- Operational security: production use would require additional authentication, authorization, secrets handling, secure deployment, backup, retention and monitoring controls.

## 16. Future Improvements

- Add authenticated accounts and role-based access for analysts, incident owners, supervisors and read-only reviewers.

- Add optional, secured connectors to lab SIEM or endpoint telemetry sources, with strict authorization, data minimization and audit controls.

- Add correlation assistance using shared users, hosts, source IPs, time windows and event types; keep final classification decisions with the analyst.

- Add evidence attachment management, file hashes, chain-of-custody fields and immutable audit export for forensic workflows.

- Add configurable service-level objectives, escalation timers, case assignment queues and workload reporting.

- Consider PostgreSQL or another managed relational database if the application grows to multiple concurrent users or larger datasets.

- Expand testing to include Streamlit AppTest or browser automation, accessibility checks, responsive viewport tests and cross-browser validation.

- Improve financial modelling with business-approved cost categories, sensitivity analysis, separate currencies, exchange-rate governance and documented estimation assumptions.

- Add encrypted backups, restore verification, database maintenance and configurable data-retention policies.

- Introduce a formal deployment pipeline with dependency locking, static analysis, security scanning and repeatable release packaging.

## 17. Conclusion

SOC Alert Triage & Financial Impact demonstrates how a small set of SOC workflows can be brought together in one persistent application. It provides synthetic data loading, local Windows Event Viewer ingestion on Windows, CSV and JSON alert import, validation, searchable triage, analyst decisions and notes, case grouping, a chronological incident timeline, financial impact estimates, interactive dashboards and PDF reporting.

The implementation uses Python and Streamlit for the application, Pandas for tabular data processing, SQLite for persistent records, Plotly for charts and ReportLab for PDF output. The shared cost-per-record setting keeps data exposure calculations consistent between incidents. The 2-, 8- and 24-hour scenarios allow analysts to compare how downtime assumptions affect workforce and service costs while incident response, recovery and data exposure costs remain fixed.

The recorded QA evidence supports the core data and business-logic workflows: the 17 requested end-to-end tests passed, the latest full suite reported 75 passing tests and 28 passing subtests, Python compilation succeeded, and the checked-in SQLite database passed integrity and foreign-key checks. However, the live Streamlit browser interface was not launched in the available QA environment, so this report does not claim browser-level validation.

Overall, the project provides a useful educational foundation for understanding how alert triage, incident documentation, business impact estimation and reporting fit together. Further development would be required before any production SOC use, particularly in authentication, authorization, live integrations, concurrency, deployment security and business validation of financial assumptions.
