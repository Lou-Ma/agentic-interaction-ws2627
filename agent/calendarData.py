import json

from .config import ROOT

# --- CALENDAR DATA ---
# New appointments are appended to var/calendar.jsonl with one JSON line per appointment,
# so that the mock data not get changed. 
CALENDAR_FILE = ROOT / "var" / "calendar.jsonl"


def find_appointment(date: str, start: str, end: str, title: str) -> dict | None:
    """Return the appointment in var/calendar.jsonl with the same date, start, end and title, or None.

    The title is compared without case and surrounding spaces ('Buffer' = ' buffer'). Lines that are not
    valid JSON are skipped. Only used to avoid duplicates; calendar lookups still read only the mock data.
    """
    if not CALENDAR_FILE.exists():
        return None
    with CALENDAR_FILE.open(encoding="utf-8") as f:
        for line in f:
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if (isinstance(entry, dict)
                    and (entry.get("date"), entry.get("start"), entry.get("end")) == (date, start, end)
                    and str(entry.get("title", "")).strip().lower() == title.strip().lower()):
                return entry
    return None


def append_appointment(appointment: dict) -> None:
    """Append one appointment as a JSON line to var/calendar.jsonl (the folder is created if needed)."""
    CALENDAR_FILE.parent.mkdir(exist_ok=True)
    with CALENDAR_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(appointment, ensure_ascii=False) + "\n")
