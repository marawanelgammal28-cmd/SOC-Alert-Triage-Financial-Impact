"""Initialize or migrate the local SOC SQLite database without launching Streamlit."""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config import DB_PATH  # noqa: E402
from modules.database import get_alerts, get_cases, init_db  # noqa: E402


def main() -> int:
    init_db()
    alerts = get_alerts()
    cases = get_cases()
    print("SOC SQLite database initialized successfully.")
    print(f"Database: {DB_PATH}")
    print(f"Alerts: {len(alerts)}")
    print(f"Incident cases: {len(cases)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
