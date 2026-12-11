from pathlib import Path

APP_NAME = "SOC Alert Triage & Financial Impact"
APP_SUBTITLE = "Translating SOC noise into financial risk."
APP_DESCRIPTION = (
    "An automated alert triage system that filters out false positives and quantifies "
    "the real-time financial exposure of every active threat."
)
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
ASSETS_DIR = BASE_DIR / "assets"
DB_PATH = DATA_DIR / "soc_triage.db"
CSS_PATH = ASSETS_DIR / "style.css"
BRAND_IMAGE_PATH = ASSETS_DIR / "brand_hero.png"
BRAND_ICON_PATH = ASSETS_DIR / "brand_shield.png"

SEVERITIES = ["Critical", "High", "Medium", "Low"]
CLASSIFICATIONS = ["True Positive", "False Positive", "Needs Review"]
ALERT_STATUSES = ["New", "Investigating", "Escalated", "Resolved", "Closed"]
CASE_STATUSES = ["Open", "In Progress", "On Hold", "Closed"]
CASE_PRIORITIES = ["Critical", "High", "Medium", "Low"]
DEFAULT_COST_PER_RECORD = 150.0
DEFAULT_SETTINGS = {
    "cost_per_record": str(DEFAULT_COST_PER_RECORD),
    "default_case_owner": "SOC Analyst",
    "organization_name": "University SOC Lab",
    "currency": "USD",
}

for directory in (DATA_DIR, ASSETS_DIR):
    directory.mkdir(parents=True, exist_ok=True)
