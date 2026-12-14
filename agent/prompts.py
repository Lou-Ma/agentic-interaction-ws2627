import re
from datetime import date

# Definition of the system prompt
def system_prompt(today: str | None = None) -> str:
    """Return the system prompt. It is built at run time, because it contains today's date."""
    return (
        f"You are a day and travel planner assistant. Today is {today or date.today().isoformat()}. "
        "The user lives in Ulm. "
        "For questions about appointments, always use the tool get_calendar_day, "
        "once for every date the question is about. "
        "For weather, use get_weather; for travel by train, use get_train_connections. "
        "For the user's notes, use list_notes to find the id and then get_note to read the note. "
        "To add an appointment to the calendar (e.g. to block time), use create_appointment. "
        "After create_appointment, tell the user whether the appointment was created. "
        "If a question needs several kinds of information, call every tool that is needed. "
        "If a tool call fails, check the error and try again with corrected arguments. "
        "But if a date does not exist (e.g. 31 February), tell the user and do not "
        "replace it with another date. "
        "Base your answer only on the tool results, never invent appointments, weather, "
        "trains or times, and do not use general knowledge to fill gaps. "
        "Only mention details that are in the tool results: do not add stations "
        "(e.g. main station), platforms, where to change trains or other facts that "
        "are not in the data. "
        "If a tool result has found=false, clearly say that there is no data for that "
        "place or day, and answer the rest of the question with the data you do have. "
        "When you have all the information you need, answer without calling any more tools. "
        "Language: write the whole answer in the language of the user's question. "
        "The data is in German; if the question is in English, translate titles and "
        "conditions into English and do not answer in German."
    )


# --- LANGUAGE ---
# The data is in German, so a small model tends to answer in German even when the question is in English.
# Therefore the language of the question is detected in code, and a fixed sentence is sent as the very last
# message of every model call.
GERMAN_WORDS = {
    "ich", "du", "mich", "mir", "mein", "meine", "meinen", "der", "die", "das", "den", "dem", "und", "oder",
    "ist", "sind", "bin", "wie", "was", "wann", "wo", "wohin", "welche", "welcher", "welches", "habe", "hast",
    "hat", "komme", "kommen", "nach", "nicht", "kein", "keine", "gibt", "es", "zum", "zur", "vom", "bei",
    "mit", "für", "ob", "brauche", "brauchen", "steht", "heute", "morgen", "übermorgen", "wetter", "zug",
    "termine", "termin", "kalender", "regenschirm", "verbindung", "verbindungen", "fahren", "einen", "eine",
    "ein", "auf", "noch", "dort", "wird", "vergleiche", "tag", "tagen", "mehr", "freie", "zeit",
}
ENGLISH_WORDS = {
    "i", "you", "me", "my", "the", "and", "or", "is", "are", "how", "what", "when", "where", "which", "do",
    "does", "did", "have", "has", "get", "go", "to", "on", "of", "for", "with", "there", "need", "any",
    "not", "no", "today", "tomorrow", "weather", "train", "trains", "calendar", "appointments", "appointment",
    "umbrella", "connection", "connections", "compare", "day", "days", "more", "free", "time", "it", "will",
    "should", "can", "a", "s",
}
LANGUAGE_HINTS = {
    "de": "Antworte ausschließlich auf Deutsch.",
    "en": "Answer only in English. Translate German titles and weather conditions from the data into English.",
}


def detect_language(text: str):
    """Return 'de' or 'en' for the language of the question, or None if it is unclear.

    Counts how many words of the text belong to each word list. Umlauts and ß count as German.
    If both counts are equal (e.g. a question with only a date), the result is None and only
    the general language rule in the system prompt applies.
    """
    words = re.findall(r"[a-zäöüß]+", text.lower())
    german = sum(w in GERMAN_WORDS for w in words) + len(re.findall(r"[äöüß]", text.lower()))
    english = sum(w in ENGLISH_WORDS for w in words)
    if german > english:
        return "de"
    if english > german:
        return "en"
    return None
