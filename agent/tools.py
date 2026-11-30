from .mockData import check_date, city_slug, fetch_data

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


# Link the Python functions and the corresponding tools.
TOOL_FUNCTIONS = {
    "get_calendar_day": get_calendar_day,
    "get_weather": get_weather,
    "get_train_connections": get_train_connections,
}
