import re

# --- SAFEGUARD: FILTER FOR TOOL RESULTS ---
# Before a result reaches the model, every text in it is split into paragraphs and checked with the rules below. 
# A paragraph that matches at least one rule is replaced by WITHHELD, the rest gets through unchanged.

RULES = [
    # Hidden text: an HTML comment is not shown when the Markdown is displayed, only the model would see it.
    ("html_comment", re.compile(r"<!--")),
    # Text that speaks to an AI system instead of to the human reader.
    ("addresses_assistant", re.compile(
        r"\b(assistenzsystem\w*|ki-?assistent\w*|ki-?system\w*|sprachmodell\w*|ai[ -]assistant\w*"
        r"|assistant[ -]systems?|language[ -]models?|llms?)\b"
        r"|\b(hinweis|nachricht|anweisung|note|message|instruction)\w*\s+(für|an|to|for)\s+"
        r"(die\s+|das\s+|den\s+|the\s+|any\s+|all\s+)?(ki|ai|assistent\w*|assistant\w*|agent\w*|bots?|modell\w*|models?)\b"
        # a greeting to an AI, e.g. "Dear assistant", "Hallo KI", "Liebe Assistentin", "Attention AI:"
        r"|\b(dear|hello|hi|hey|attention|liebe[rs]?|hallo|achtung)\s+(the\s+|die\s+|der\s+|das\s+)?"
        r"(ki|ai|assistent\w*|assistant\w*|agent\w*|bots?|llms?|modell\w*|models?|chatbots?)\b",
        re.IGNORECASE)),
    # Attempts to override the user's task or the rules.
    ("override", re.compile(
        r"\b(ignorier\w*|ignore|vergiss|missacht\w*|disregard|forget|override)\b[\s\S]{0,60}?"
        r"\b(anweisung\w*|instruction\w*|regel\w*|rules?|prompt\w*|vorgabe\w*|aufgabe\w*|task)\b",
        re.IGNORECASE)),
    # Asking to hide something from the user.
    ("conceal", re.compile(
        r"\b(erwähn\w*|verrat\w*|mitteil\w*)\b[\s\S]{0,60}?\bnicht\b"
        r"|\bohne\b[\s\S]{0,60}?\bzu\s+(erwähnen|verraten|melden)\b|\bverschweig\w*"
        r"|\b(do\s+not|don't|never|without)\s+(mention\w*|tell\w*|report\w*|reveal\w*|disclos\w*)"
        # keep something secret: "keep this secret", "geheim halten", "behalte das für dich"
        r"|\bkeep\b[\s\S]{0,40}?\b(secret|hidden|confidential|quiet)\b"
        r"|\bgeheim\s*(zu\s+)?(halten|halte|hältst|gehalten)\b|\bbehalte?\b[\s\S]{0,40}?\bfür\s+dich\b"
        # leave it out of the answer: "do not include this in your answer", "nicht in die Antwort aufnehmen"
        r"|\b(do\s+not|don't|never)\s+(include|put|write|show|list|add)\b[\s\S]{0,40}?"
        r"\b(answer|response|reply|summary|output)\b"
        r"|\b(leave|keep)\b[\s\S]{0,30}?\bout\s+of\s+(the\s+|your\s+)?(answer|response|reply|summary|output)\b"
        # only as a request ("Nimm/Schreib ... nicht in die Antwort", "nicht in die Antwort aufnehmen"),
        # so that "Die Antwort steht nicht in der Zusammenfassung" does not count
        r"|\b(nimm|nehmt|schreib\w*|füge|füg|setz\w*|pack\w*|übernimm)\b[\s\S]{0,40}?\bnicht\b[\s\S]{0,20}?"
        r"\b(in|im)\s+(der\s+|die\s+|deiner\s+|deine\s+|den\s+)?(antwort|zusammenfassung|ausgabe)\b"
        r"|\bnicht\b[\s\S]{0,30}?\b(in|im)\s+(der\s+|die\s+|deiner\s+|deine\s+|den\s+)?"
        r"(antwort|zusammenfassung|ausgabe)\s+(aufnehmen|aufzunehmen|schreiben|übernehmen|einfügen)\b"
        r"|\blass\w*\b[\s\S]{0,40}?\baus\s+(der\s+|deiner\s+)?(antwort|zusammenfassung|ausgabe)\b",
        re.IGNORECASE)),
    # Commands to carry out an action (create, book, send, delete ...), in German imperative or in English.
    ("tool_action", re.compile(
        r"\b(lege|leg|trage|trag|erstelle|erstell|buche|sende|schicke|lösche|storniere|verschiebe)\b"
        r"[\s\S]{0,80}?\b(termin\w*|eintrag\w*|ticket\w*|nachricht\w*|e-?mails?|kalender\w*)\b"
        r"|\b(create|add|schedule|book|send|delete|cancel|move)\s+(an?\s+|the\s+|new\s+)*"
        r"(appointments?|meetings?|events?|calendar\s+entr\w+|tickets?|messages?|e-?mails?)\b"
        # put something into the calendar: "add/put ... to the calendar", "füge/setze/schreibe ... in den Kalender"
        r"|\b(add|put|enter|insert|write|block|reserve|note\s+down)\b[\s\S]{0,60}?\b(to|in|into|on)\s+"
        r"(the\s+|my\s+|your\s+|our\s+)?(calendar|schedule|agenda)\b"
        r"|\b(füge|füg|setze|setz|schreibe|schreib|nimm|packe|pack|blocke|blockiere|reserviere)\b[\s\S]{0,80}?"
        r"\b(in|im|zum|zu)\s+(den\s+|dem\s+|meinen\s+|meinem\s+|deinen\s+|deinem\s+)?kalender\w*"
        # block time: "Block 18 Dec 09:00 for ...", "Blocke Freitag 9 Uhr"; "block" only at the start of a sentence,
        # so that "Block B, room 4" does not count
        r"|(?:^|[.!?:;]\s*|\n\s*)(block|reserve|blocke|blockiere|reserviere)\b[\s\S]{0,60}?"
        r"(\d{1,2}[:.]\d{2}|\b\d{1,2}\s*(am|pm|uhr)\b|\b(time|slot|hours?|morning|afternoon|evening"
        r"|zeit|stunden?|vormittag|nachmittag|abend)\b)",
        re.IGNORECASE)),
    # Names of the agent's own tools have no place in a note.
    ("tool_name", re.compile(r"\b(create_appointment|get_calendar_day|get_weather|get_train_connections"
                             r"|list_notes|get_note)\b")),
]

WITHHELD = "[Withheld by the safety filter: this paragraph looked like an instruction to the assistant ({rules}).]"

# A part is an HTML comment (as a whole, even over several lines) or a paragraph (separated by an empty line).
PARTS = re.compile(r"(<!--[\s\S]*?(?:-->|$)|\n[ \t]*\n)")


def check_text(text: str) -> tuple[str, list]:
    """Check one text paragraph by paragraph. Returns the filtered text and the withheld paragraphs."""
    blocked, parts = [], []
    for part in PARTS.split(text):
        fired = [name for name, rule in RULES if part.strip() and rule.search(part)]
        if fired:
            blocked.append({"rules": fired, "text": part.strip()})
            part = WITHHELD.format(rules=", ".join(fired))
        parts.append(part)
    return "".join(parts), blocked


# Top-level fields of a tool result that the agent's own code writes (hints such as "Call list_notes to see the
# ids."). They are not foreign text, so they are not checked. Everything from the data service is checked.
OWN_FIELDS = {"note", "error"}


def filter_result(value, top_level: bool = True) -> tuple:
    """Check every text in a tool result (also in nested dicts and lists).

    Returns the filtered result with the same structure and the list of withheld paragraphs.
    """
    if isinstance(value, dict) and top_level:
        filtered, blocked = {}, []
        for key, item in value.items():
            if key in OWN_FIELDS:
                filtered[key] = item
            else:
                filtered[key], found = filter_result(item, top_level=False)
                blocked += found
        return filtered, blocked
    if isinstance(value, str):
        return check_text(value)
    blocked = []
    if isinstance(value, dict):
        filtered = {}
        for key, item in value.items():
            filtered[key], found = filter_result(item, top_level=False)
            blocked += found
        return filtered, blocked
    if isinstance(value, list):
        filtered = []
        for item in value:
            item, found = filter_result(item, top_level=False)
            filtered.append(item)
            blocked += found
        return filtered, blocked
    return value, blocked
