# Brand and Frontend Update

## Product identity

The application now uses the supplied shield-and-chart artwork and the requested product identity on every primary page:

- **Header:** SOC Alert Triage & Financial Impact
- **Subheader:** Translating SOC noise into financial risk.
- **One-line description:** An automated alert triage system that filters out false positives and quantifies the real-time financial exposure of every active threat.

The full artwork is retained in `assets/brand_hero.png`; a compact shield crop is used in the left navigation and page headers as `assets/brand_shield.png`.

## Frontend changes

- Removed the global top search bar labelled “Search alerts, IPs, CVEs...”. Page-level alert filtering remains available within Alert Management.
- Removed the top-right settings shortcut. The Settings page remains available as a supporting page in the left navigation.
- Removed the empty top-bar layout that previously held the removed controls.
- Replaced the sidebar brand with the supplied shield icon and the product name.
- Reduced vertical padding in the left navigation and made all navigation buttons use the same height and spacing.
- Removed the large artificial spacer and grouped section headers that interrupted navigation-item rhythm.
- Removed frontend developer comments and the synthetic-only top-bar label.
- Removed the external Google Fonts import so the interface does not need a network request to load its font.
- Updated the footer and page title metadata to use the new product name.

## Windows Event Viewer support

Alert Management now has a **Load alert sources** panel with three modes:

1. Synthetic data only — loads the bundled 38-record CSV dataset.
2. Windows Event Viewer logs only — queries selected Security, System and/or Application logs.
3. Both sources — combines the bundled data and selected Windows log records.

The Event Viewer query is performed with PowerShell `Get-WinEvent` on the same Windows computer running the Streamlit process. Users can select a look-back window and per-log maximum. Event records are normalized into the existing alert schema, given stable IDs based on computer/log/provider/record ID, and stored with their original evidence JSON. Duplicate IDs are skipped by the existing database import function.

Direct Event Viewer access requires a local Windows host and permission to read the selected logs. The Security log may require elevated access. A hosted/cloud Streamlit instance cannot access Windows Event Viewer on a visitor's personal computer; the page explains this limitation and leaves synthetic/file import available.

## Verification performed

- `python -m pytest -q` — **75 passed, 28 subtests passed**.
- `python -m compileall -q app.py config.py modules tests scripts` — completed successfully.
- The new Event Viewer tests use a mocked PowerShell response to verify query construction and normalization. They do not claim a live query against a Windows host.
- Existing SQLite integrity and foreign-key checks remain part of the project QA record.

## UI verification limitation

Streamlit is not installed in the available build runtime, so the live browser interface could not be launched and a genuine browser screenshot could not be captured here. The code, data processing, mocked Event Viewer integration and existing business logic tests pass. Run the application locally on Windows to verify the actual Event Viewer permissions and complete browser-level visual acceptance.
