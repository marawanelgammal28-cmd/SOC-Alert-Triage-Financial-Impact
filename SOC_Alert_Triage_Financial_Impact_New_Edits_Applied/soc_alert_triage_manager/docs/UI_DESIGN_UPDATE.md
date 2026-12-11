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

Alert Management now has an **Add logs** panel with exactly three methods:

1. **Event Viewer** — queries the local Windows **System** event log only. Application and Security logs are not offered or queried.
2. **Generated Data** — generates a fresh batch using UUID-based alert IDs each time the action is triggered. Repeated batches therefore create new records rather than reusing the same IDs.
3. **Imported Files** — accepts external CSV or JSON log files using the validated nine-field alert schema.

The Event Viewer query is performed with PowerShell `Get-WinEvent` on the same Windows computer running the Streamlit process. The analyst sets a look-back window and maximum event count. Event records are normalized into the alert schema, assigned stable IDs based on computer/log/provider/record ID, and stored with original evidence JSON. Duplicate IDs are skipped by the database import function.

Direct Event Viewer access requires a local Windows host and permission to read the System log. A hosted/cloud Streamlit instance cannot access Windows Event Viewer on a visitor's personal computer; Generated Data and Imported Files remain available.

## Additional functional and presentation edits

- Added the per-alert Exposure Status field to Alert Management and Alert Investigation. Incident Financial Impact reads the linked-alert decision and enforces Confirmed / No Evidence exposure rules.
- Renamed the financial input to **Exposure Records**. Confirmed exposure requires a positive value and uses the Settings shared rate. No Evidence locks the field at zero and sets data-exposure cost to zero.
- Added a confirmed Clear All Data action that deletes operational records and resets settings without automatically reseeding demo data.
- Added a Light mode toggle with explicit background, surface, border, form, table and text overrides.
- Updated the main content to use available width, including when the native sidebar is collapsed.
- Removed low-priority gray helper/caption text and tooltip hints from the frontend.

## Verification performed

- `python -m pytest -q` — **85 passed, 30 subtests passed**.
- `python -m compileall -q app.py config.py modules tests scripts` — completed successfully.
- Event Viewer tests use mocked PowerShell responses to verify System-only query construction and normalization. They do not claim a live query against a Windows host. Additional tests cover Confirmed / No Evidence calculations, zero-record prevention, unique synthetic batches and Clear All Data.
- Existing SQLite integrity and foreign-key checks remain part of the project QA record.

## UI verification limitation

Streamlit is not installed in the available build runtime, so the live browser interface could not be launched and a genuine browser screenshot could not be captured here. The code, data processing, mocked Event Viewer integration and existing business logic tests pass. Run the application locally on Windows to verify the actual Event Viewer permissions and complete browser-level visual acceptance.
