# SOC Alert Triage & Financial Impact — Final Project Deliverables

This folder is the completed Prompt 1–9 project package.

## Application

- `app.py`, `config.py`, `modules/`, and `assets/` contain the Streamlit application, brand artwork and styling.
- `modules/event_viewer.py` supports local Windows Event Viewer ingestion and bundled synthetic data source loading.
- `requirements.txt` contains runtime dependencies.
- `requirements-dev.txt` contains runtime and test dependencies.
- `scripts/initialize_database.py` initializes or safely migrates the local SQLite database.
- `data/soc_triage.db` contains the synthetic starter records.

## Synthetic alert data

- `data/alerts.csv` and `data/alerts.json` contain the same 38 synthetic records.
- `data/sample_alerts.csv` and `data/sample_alerts.json` contain the 20-record baseline QA fixture.
- `data/DATA_DICTIONARY.md` documents the dataset schema and scope.
- `tests/test_event_viewer.py` covers Windows Event Viewer normalization, mocked PowerShell queries and the synthetic source loader.

## Documentation

- `README.md` provides installation, launch, database and workflow instructions.
- `docs/SOC_Alert_Triage_Technical_Report.docx` is the editable 17-section university report.
- `docs/SOC_Alert_Triage_Technical_Report.pdf` is the rendered report.
- `docs/TECHNICAL_REPORT.md` is the Markdown version.
- `docs/QA_TEST_REPORT.md` records the 17 requested end-to-end tests and verification limitations.
- `docs/UI_DESIGN_UPDATE.md` describes the reference-inspired dashboard redesign, navigation mapping and its verification status.

## Test evidence recorded on 11 December 2026

- `pytest -q`: 75 passed, 28 subtests passed.
- `pytest -q -v tests/test_end_to_end_qa.py`: 17 passed.
- Additional regression tests cover containment/remediation persistence, dashboard incident queues and analytics, PDF report content, optional destination-IP import, incident response costs and scenario calculations, brand configuration, and synthetic/Windows Event Viewer source ingestion.
- `python -m compileall -q app.py config.py modules tests scripts`: completed successfully.
- SQLite `PRAGMA integrity_check`: `ok`.
- SQLite `PRAGMA foreign_key_check`: 0 violations.
- CSV and JSON expanded dataset validation: 38 records each.

The live Streamlit browser UI was not launched in the available verification runtime because Streamlit was not installed and package installation was unavailable. The application dependencies and launch commands are documented in `README.md`; browser interaction and visual acceptance testing should be completed in the target local environment.
