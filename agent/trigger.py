from datetime import datetime

from .config import NOW
from .logger import log, set_origin
from .loop import run
from .mockData import fetch_data
from .mode import Mode
from .tools import get_calendar_day


def in_quiet_hours(now: datetime, quiet_hours: list) -> bool:
    """Return True if now is within the quiet hours (start included, end excluded)."""
    start, end = (datetime.strptime(t, "%H:%M").time() for t in quiet_hours)
    if start <= end:
        return start <= now.time() < end
    return now.time() >= start or now.time() < end  # over midnight, e.g. 22:00-07:00


def build_task(signal: dict, now: datetime, home: str) -> str:
    """Turn the signal into a task for the model."""
    return (
        f"Es ist {now:%Y-%m-%d}, {now:%H:%M} Uhr, ich wohne in {home}. Hinweis zu meinem heutigen Tag: "
        f"\"{signal.get('note', '')}\" "
        "Prüfe den Kalender und, falls es um eine Reise geht, die Zugverbindungen. "
        "Gibt es eine machbare Lösung, trage sie mit create_appointment ein (z. B. die Reisezeit als "
        "Block von Abfahrt bis Ankunft). Machbar ist ein Zug nur, wenn er nach dem Ende des vorherigen "
        "Termins abfährt und vor Beginn des nächsten Termins ankommt. "
        "Gibt es keine machbare Lösung, lege nichts an und sage mir kurz, warum es nicht geht."
    )


def travel_guard(now: datetime):
    """Return a check for create_appointment: None if the travel block is feasible, otherwise the reason."""

    def check(args: dict, results: list) -> str | None:
        date, start, end = (str(args.get(k, "")) for k in ("date", "start", "end"))
        if f"{date}T{start}" < f"{now:%Y-%m-%dT%H:%M}":
            return "The block starts in the past."
        events = [e for e in (get_calendar_day(date)["data"] or {}).get("events", []) if not e.get("all_day")]
        if any(e["start"] < end and start < e["end"] for e in events):
            return "The block overlaps with an existing appointment."
        following = sorted((e for e in events if e["start"] >= end), key=lambda e: e["start"])
        place = following[0].get("location", "").lower().replace("ü", "ue") if following else ""
        # Only trains the agent has really looked up and that go to the place of the next appointment count.
        for r in results:
            if "to" in r and r.get("found") and r["date"] == date and r["to"] in place:
                if any(start <= c["departure"] and c["arrival"] <= end for c in r["data"]["connections"]):
                    return None
        return "No train fits between the previous and the next appointment."

    return check


def run_trigger(mode: Mode) -> str:
    """Check the context once and either do nothing (and say why) or work on the first signal."""
    set_origin("trigger")
    context = fetch_data("context.json")
    if context is None:
        raise RuntimeError("context.json was not found under DATA_BASE_URL.")
    now = datetime.strptime(NOW or context["now"], "%Y-%m-%dT%H:%M")
    quiet, signals = context["quiet_hours"], context.get("signals") or []
    details = {"now": f"{now:%Y-%m-%dT%H:%M}", "quiet_hours": quiet}

    # The rule: the code decides whether to act, the model is not called before this point.
    if in_quiet_hours(now, quiet):
        reason = f"Nichts getan: {now:%H:%M} Uhr liegt in der Ruhezeit ({quiet[0]}-{quiet[1]})."
        log("trigger_skipped", args=details, reason="quiet_hours", message=reason)
        return reason
    if not signals:
        reason = "Nichts getan: Im Kontext gibt es kein Signal."
        log("trigger_skipped", args=details, reason="no_signal", message=reason)
        return reason

    signal = signals[0]
    set_origin("trigger", signal)
    log("trigger_fired", args=details)
    guard = travel_guard(now) if signal.get("type") == "travel_time" else None
    return run(build_task(signal, now, context.get("home", "Ulm")), mode, today=f"{now:%Y-%m-%d}", guard=guard)
