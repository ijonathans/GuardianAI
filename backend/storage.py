"""
Local log storage - no vector DB. Logs stored as JSON files by patient.
"""
from pathlib import Path
from typing import Optional
import json
from datetime import datetime

# Default storage under project data dir
DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "logs"
DATA_DIR.mkdir(parents=True, exist_ok=True)


def _path_for_patient(patient_id: str) -> Path:
    return DATA_DIR / f"{patient_id}.json"


def load_logs(patient_id: str) -> list[dict]:
    path = _path_for_patient(patient_id)
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_logs(patient_id: str, logs: list[dict]) -> None:
    path = _path_for_patient(patient_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(logs, f, indent=2, ensure_ascii=False)


def add_log(patient_id: str, date: str, caregiver_note: str) -> dict:
    logs = load_logs(patient_id)
    entry = {
        "date": date,
        "patient_id": patient_id,
        "caregiver_note": caregiver_note,
        "created_at": datetime.utcnow().isoformat() + "Z",
    }
    logs.append(entry)
    # Keep sorted by date
    logs.sort(key=lambda x: x["date"])
    save_logs(patient_id, logs)
    return entry


def get_logs_in_range(patient_id: str, days: Optional[int] = None) -> list[dict]:
    logs = load_logs(patient_id)
    if not logs:
        return []
    if days is None:
        return logs
    # Simple filter: last N days from latest log date
    from datetime import timedelta
    try:
        latest = max(d["date"] for d in logs)
        cutoff = (datetime.fromisoformat(latest) - timedelta(days=days)).strftime("%Y-%m-%d")
        return [d for d in logs if d["date"] >= cutoff]
    except Exception:
        return logs
