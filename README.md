# SOC Alert Triage & Financial Impact

A Streamlit-based Security Operations Center (SOC) workspace for reviewing security alerts, documenting investigations, managing incident cases, and estimating the business and financial impact of security incidents.

## Live Application

**Open the deployed application:** [SOC Alert Triage & Financial Impact](https://soc-alert-triage-financial-impact.streamlit.app/)

## Overview

The application brings alert triage and incident management into one interface. Analysts can import or generate alerts, review evidence, record triage decisions, group related alerts into incident cases, and estimate the operational and data-exposure costs associated with an incident.

The project is built for learning, demonstration, and SOC workflow practice. Its financial figures are estimates based on user-provided assumptions; they are not verified accounting losses.

## Features

- **Dashboard:** View alert and incident KPIs, recent activity, alert disposition, and system-level summaries.
- **Alert management:** Review and filter stored alerts by relevant alert attributes and workflow state.
- **Alert ingestion:** Add alerts using CSV or JSON files, generate synthetic alerts, or import Windows Event Viewer System events when running locally on Windows.
- **Alert investigation:** Review event details, set severity and classification, update investigation status, assign an analyst, record exposure status, and save investigation notes and decision history.
- **Incident management:** Create incident cases, link related alerts, assign an owner and priority, update case status, record containment and remediation actions, and maintain notes and a chronological timeline.
- **Financial impact assessment:** Estimate workforce, service downtime, incident response, recovery, and data-exposure costs for each incident.
- **Downtime scenarios:** Compare estimated impact across 2-hour, 8-hour, and 24-hour scenarios, and select the scenario highlighted in the incident report.
- **Threat and incident analytics:** Explore alert classifications, severity, status, categories, incident trends, affected systems, and estimated financial impact.
- **PDF incident reports:** Generate and download a case report containing the saved incident information, linked alerts, investigation notes, timeline, and financial assessment where available.
- **Application settings:** Configure the organization/lab name, default case owner, display currency, and shared cost per affected record. The interface supports USD, EGP, EUR, and GBP.
- **Display preference:** Switch between dark and light themes.

## Technology Stack

- **Python** – application logic
- **Streamlit** – web application interface
- **SQLite** – local application database
- **Pandas** – tabular data processing
- **Plotly** – interactive charts
- **ReportLab** – PDF report generation
- **pypdf** – PDF-related dependency

## Project Structure

```text
SOC_Alert_Triage_Website_Cleaned/
├── app.py                  # Streamlit application entry point
├── config.py               # Application settings and shared constants
├── requirements.txt        # Python dependencies
├── README.md               # Project documentation
├── assets/
│   ├── brand_shield.png    # Application branding
│   └── style.css           # Application styling
├── data/
│   ├── alerts.csv          # Sample alert data for import
│   └── soc_triage.db       # SQLite application database
└── modules/
    ├── alert_triage.py     # Alert management and investigation
    ├── case_management.py  # Incident case workflow
    ├── dashboard.py        # SOC dashboard
    ├── database.py         # SQLite operations and audit records
    ├── event_viewer.py     # Synthetic alerts and Windows Event Viewer import
    ├── financial_impact.py # Financial impact calculations
    ├── reports.py          # PDF incident reports
    ├── settings.py         # Application settings
    ├── threat_analytics.py # Alert and incident analytics
    ├── ui.py               # Shared interface and theme components
    └── utils.py            # Validation, parsing, and formatting helpers
```

## Run the Application Locally

### 1. Requirements

- Python **3.10 or later**
- pip
- A Windows, macOS, or Linux environment

### 2. Get the project files

Download or clone the project, then open a terminal in the `SOC_Alert_Triage_Website_Cleaned` project directory (the directory containing `app.py` and `requirements.txt`).

### 3. Create and activate a virtual environment

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Start Streamlit

```bash
streamlit run app.py
```

Streamlit will print a local URL in the terminal. Open that URL in your browser; the default is usually:

```text
http://localhost:8501
```

## Importing Alert Data

The **Alert Management** page provides CSV and JSON file import. CSV files must include these nine column names:

```csv
alert_id,timestamp,source,username,host,source_ip,event_type,description,severity_hint
```

| Field | Description |
|---|---|
| `alert_id` | Unique identifier for the alert. Required and cannot be blank. |
| `timestamp` | Date and time when the event was detected. Required and must be a valid timestamp. |
| `source` | Source system or security tool. |
| `username` | Associated user, if available. |
| `host` | Affected or reporting host. |
| `source_ip` | Source IP address, if available. |
| `event_type` | Event or detection type. |
| `description` | Description of the event. |
| `severity_hint` | `Critical`, `High`, `Medium`, or `Low`. Defaults to `Medium` when blank. |

Only `alert_id` and `timestamp` must contain values; the other fields may be blank. Use a unique `alert_id` for each alert. Duplicate IDs are skipped during import. Timestamps are normalized to UTC when parsed.

JSON imports may contain an array of alert objects, a single alert object, or an object that wraps the array in an `alerts`, `data`, or `results` property. Each alert object must use the same nine fields shown above.

The included `data/alerts.csv` file can be used to test the import workflow.

## Financial Impact Method

The financial assessment is linked to an incident case. Before an assessment can be saved, the linked alert records must have an exposure status of **Confirmed** or **No Evidence**.

The application calculates an estimated total using these components:

```text
Workforce cost       = affected employees × employee hourly cost × downtime hours
Service cost         = service/business cost per hour × downtime hours
Incident response    = estimated incident response cost
Recovery cost        = estimated recovery and restoration cost
Data exposure cost   = affected records × configured cost per record

Total estimated impact = sum of the five components
```

The cost per affected record is configured once in **Settings** and shared across incident assessments. The 2-hour, 8-hour, and 24-hour comparisons change downtime-based costs; incident response, recovery, and data-exposure inputs remain fixed for those scenarios. These values are scenario estimates, not confirmed financial losses.

## Windows Event Viewer Import

The Event Viewer import option uses PowerShell to query the **System** event log on the computer running the Streamlit process. It is available only when the application is running locally on Windows.

The deployed cloud application cannot access the Event Viewer logs on a visitor's personal computer. Use CSV/JSON import or synthetic data when working with the hosted demo.

## Data Storage

Application records and settings are stored in the SQLite database at:

```text
data/soc_triage.db
```

Back up this file before moving, replacing, or cleaning the project directory if you need to preserve locally stored records. The **Clear All Data** control in Settings permanently deletes stored alerts, incidents, assessments, notes, and activity history.

## Important Usage Notes

- The application is an educational and workflow demonstration; it is not a replacement for a production SIEM, EDR, ticketing platform, or formal incident-response process.
- Suggested response actions are general guidance based on alert fields. An analyst must validate evidence and decide what action is appropriate.
- Financial impact values depend on the assumptions entered by the analyst and should be treated as estimates.
- The codebase does not implement application login or role-based access control. Do not upload confidential production logs, credentials, or personal data to the publicly accessible demo.

---

**Live demo:** https://soc-alert-triage-financial-impact.streamlit.app/
