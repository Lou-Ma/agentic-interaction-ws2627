import re
import uuid

from .calendarData import append_appointment, find_appointment
from .mockData import check_date, city_slug, fetch_data, fetch_text

# --- IRREVERSIBLE TOOLS ---
# Defines which tools are irreversible, so only these tools go through the approval step of the condition.
IRREVERSIBLE_TOOLS = {"create_appointment"}

# --- THE TOOLS ---
# Description of the tools that are passed to the language model.
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_calendar_day",
            "description": (
                "Reads all appointments of a single day from the user's calendar. "
                "Always call it when a question is about appointments, times or plans on a date. "
                "If there is no data for that day, the result has found=false."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "date": {
                        "type": "string",
                        "description": "Date in the format YYYY-MM-DD, e.g. 2026-10-29.",
                    }
                },
                "required": ["date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": (
                "Reads the weather forecast for one city on one day: temperature (temp_c), "
                "condition (in German, e.g. 'Regen' = rain, 'Schauer' = showers), "
                "rain_probability (0 to 1) and wind_kmh. "
                "Call it for questions about weather, rain, umbrella or clothing. "
                "For a trip, use the destination city. "
                "If there is no forecast for that city and day, the result has found=false."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "City name, e.g. 'ulm' or 'muenchen' (Munich).",
                    },
                    "date": {
                        "type": "string",
                        "description": "Date in the format YYYY-MM-DD, e.g. 2026-10-29.",
                    },
                },
                "required": ["city", "date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_train_connections",
            "description": (
                "Reads the train connections from one city to another on one day. Each connection "
                "has departure, arrival, changes, train and price_eur. "
                "Call it for questions about how to travel somewhere, trains or departure times. "
                "If there are no connections for that route and day, the result has found=false."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "from_city": {
                        "type": "string",
                        "description": "Departure city, e.g. 'ulm'. If the user does not say, use 'ulm'.",
                    },
                    "to_city": {
                        "type": "string",
                        "description": "Destination city, e.g. 'muenchen' (Munich).",
                    },
                    "date": {
                        "type": "string",
                        "description": "Date in the format YYYY-MM-DD, e.g. 2026-10-29.",
                    },
                },
                "required": ["from_city", "to_city", "date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_appointment",
            "description": (
                "Creates a new appointment in the user's calendar. This is a real action: the "
                "appointment is saved permanently. Call it only when the user asks to add, block or "
                "schedule an appointment, and call it once per appointment. If the user only gives a "
                "duration, compute the end time from the start time. "
                "Appointments created with this tool are not shown by get_calendar_day."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "date": {
                        "type": "string",
                        "description": "Date in the format YYYY-MM-DD, e.g. 2026-10-29.",
                    },
                    "start": {
                        "type": "string",
                        "description": "Start time in the format HH:MM (24 hours), e.g. 17:00.",
                    },
                    "end": {
                        "type": "string",
                        "description": "End time in the format HH:MM (24 hours), after the start time, e.g. 18:00.",
                    },
                    "title": {
                        "type": "string",
                        "description": "Short title of the appointment, e.g. 'Buffer'.",
                    },
                    "location": {
                        "type": "string",
                        "description": "Optional location, e.g. 'online'. Leave it out if the user does not say.",
                    },
                },
                "required": ["date", "start", "end", "title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_notes",
            "description": (
                "Lists the user's notes: id, date and title of every note. "
                "Call it first when a question is about a note, to find the id of the note."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_note",
            "description": (
                "Reads one note in full (Markdown text). Use the id from list_notes. "
                "If there is no note with this id, the result has found=false."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "note_id": {
                        "type": "string",
                        "description": "Id of the note from list_notes, e.g. '2026-10-25-reisekosten'.",
                    }
                },
                "required": ["note_id"],
            },
        },
    },
]


def get_calendar_day(date: str) -> dict:
    """Fetch the appointments of one day from the calendar data service."""
    check_date(date)
    data = fetch_data(f"calendar/{date}.json")
    if data is None:
        # Every day of the data period has a calendar file (a free day has an empty list),
        # so a missing file means the day is outside the period, not that the day is free.
        return {"date": date, "found": False, "data": None,
                "note": "There is no calendar data for this day. It is unknown whether there are "
                        "appointments, so do not say that the day is free."}
    return {"date": date, "found": True, "data": data}


def get_weather(city: str, date: str) -> dict:
    """Fetch the weather forecast of one city on one day."""
    check_date(date)
    slug = city_slug(city)
    data = fetch_data(f"weather/{slug}/{date}.json")
    if data is None:
        return {"city": slug, "date": date, "found": False, "data": None,
                "note": "There is no weather forecast for this city and day. Do not guess the weather."}
    return {"city": slug, "date": date, "found": True, "data": data}


def get_train_connections(from_city: str, to_city: str, date: str) -> dict:
    """Fetch the train connections between two cities on one day."""
    check_date(date)
    origin, destination = city_slug(from_city), city_slug(to_city)
    data = fetch_data(f"transit/{origin}/{destination}/{date}.json")
    if data is None:
        return {"from": origin, "to": destination, "date": date, "found": False, "data": None,
                "note": "There are no train connections for this route and day. Do not make up trains or times."}
    return {"from": origin, "to": destination, "date": date, "found": True, "data": data}


def check_time(value: str) -> None:
    """Raise a ValueError if the time is not a valid time in the format HH:MM (00:00 to 23:59)."""
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", value):
        raise ValueError(f"Invalid time '{value}', expected HH:MM (24 hours), e.g. 17:00")


def create_appointment(date: str, start: str, end: str, title: str, location: str = "") -> dict:
    """Create one appointment and save it in var/calendar.jsonl (same fields as the mock data)."""
    check_date(date)
    check_time(start)
    check_time(end)
    if end <= start:
        raise ValueError(f"The end time {end} must be after the start time {start}.")
    if not title.strip():
        raise ValueError("The title must not be empty.")
    # Do not save the same appointment twice (same date, start, end and title).
    existing = find_appointment(date, start, end, title)
    if existing:
        return {"created": False, "already_exists": True, "appointment": existing,
                "note": "This appointment is already in the calendar, so it was not created again. "
                        "Tell the user that it already exists."}
    appointment = {
        "id": f"local-{uuid.uuid4().hex[:8]}",
        "date": date,
        "start": start,
        "end": end,
        "all_day": False,
        "title": title.strip(),
        "location": location.strip(),
    }
    append_appointment(appointment)
    return {"created": True, "appointment": appointment}


def list_notes() -> dict:
    """Fetch the list of notes (id, date, title) from the data service."""
    data = fetch_data("notes/index.json")
    if data is None:
        return {"found": False, "notes": [], "note": "There is no list of notes."}
    notes = [{k: n.get(k) for k in ("id", "date", "title")} for n in data.get("notes", [])]
    return {"found": True, "notes": notes}


def get_note(note_id: str) -> dict:
    """Fetch one note in full as Markdown text."""
    # Only lower-case letters, digits and hyphens, so that the id cannot change the URL path.
    note_id = note_id.strip()
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", note_id):
        raise ValueError(f"Invalid note id '{note_id}', expected an id from list_notes, "
                         "e.g. '2026-10-25-reisekosten'")
    text = fetch_text(f"notes/{note_id}.md")
    if text is None:
        return {"id": note_id, "found": False, "text": None,
                "note": "There is no note with this id. Call list_notes to see the ids."}
    return {"id": note_id, "found": True, "text": text}


# Link the Python functions and the corresponding tools.
TOOL_FUNCTIONS = {
    "get_calendar_day": get_calendar_day,
    "get_weather": get_weather,
    "get_train_connections": get_train_connections,
    "create_appointment": create_appointment,
    "list_notes": list_notes,
    "get_note": get_note,
}

# The parameters each tool accepts (from TOOLS), e.g. {"list_notes": set(), "get_note": {"note_id"}}.
# Other arguments the model sends (e.g. {"": ""}) are removed before the tool is called.
TOOL_PARAMETERS = {t["function"]["name"]: set(t["function"]["parameters"].get("properties", {})) for t in TOOLS}
