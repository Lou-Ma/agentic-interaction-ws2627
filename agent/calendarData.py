import json

from .config import ROOT

# --- CALENDAR DATA ---
# New appointments are appended to var/calendar.jsonl with one JSON line per appointment,
# so that the mock data not get changed. 
CALENDAR_FILE = ROOT / "var" / "calendar.jsonl"


def append_appointment(appointment: dict) -> None:
    """Append one appointment as a JSON line to var/calendar.jsonl (the folder is created if needed)."""
    CALENDAR_FILE.parent.mkdir(exist_ok=True)
    with CALENDAR_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(appointment, ensure_ascii=False) + "\n")
