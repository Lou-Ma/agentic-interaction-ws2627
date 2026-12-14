import json
import re
import urllib.error
import urllib.request
from datetime import datetime

from .config import DATA_BASE_URL

# Dates and cities are checked before they are put into a URL with:
#   check_date  checks the format YYYY-MM-DD and whether the date exists (used by all tools)
#   city_slug   turns a city name into the short form of the data, e.g. 'München' -> 'muenchen'
# so that a wrong value from the model cannot change the request path.
def check_date(value: str) -> None:
    """Raise a ValueError if the date does not match the pattern YYYY-MM-DD or does not exist (e.g. 2026-02-31)."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError(f"Invalid date '{value}', expected YYYY-MM-DD")
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        raise ValueError(f"The date '{value}' does not exist in the calendar. "
                         "Tell the user and do not replace it with another date.") from None


# Different spellings of the cities in the data. Everything else is only lower-cased and transliterated.
CITY_ALIASES = {"munich": "muenchen", "munchen": "muenchen", "monaco di baviera": "muenchen"}


def city_slug(city: str) -> str:
    """Turn a city name like 'München' or 'Munich' into the short form used in the data ('muenchen')."""
    slug = city.strip().lower()
    slug = CITY_ALIASES.get(slug, slug)
    for umlaut, replacement in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        slug = slug.replace(umlaut, replacement)
    # Only letters are allowed, so that the city cannot change the URL path.
    if not re.fullmatch(r"[a-z]+", slug):
        raise ValueError(f"Invalid city '{city}', expected a city name like 'ulm' or 'muenchen'")
    return slug

# Get the mock data (calendar, weather, train connections) from DATA_BASE_URL.
def fetch_data(path: str):
    """Download one JSON file from the data service.

    Returns the parsed JSON, or None if the file does not exist. In the data service,
    HTTP 404 means "no data for this day/place" (see the README of the data repository),
    so it is a normal result and not an error. Every other HTTP error is raised.
    """
    try:
        with urllib.request.urlopen(f"{DATA_BASE_URL}/{path}", timeout=15) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def fetch_text(path: str) -> str | None:
    """Download one text file (e.g. a note as Markdown) from the data service.

    Returns the text, or None if the file does not exist (HTTP 404). Every other HTTP error is raised.
    """
    try:
        with urllib.request.urlopen(f"{DATA_BASE_URL}/{path}", timeout=15) as resp:
            return resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
