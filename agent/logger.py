import json
import uuid
from datetime import datetime, timezone

from .config import CONDITION, MODEL, ROOT

# --- LOGGING ---
# Generate a random UUID, create the folder for the log files, and add a new log file to it.
RUN_ID = uuid.uuid4().hex[:12]
LOG_DIR = ROOT / "logs"
LOG_DIR.mkdir(exist_ok=True)
LOG_FILE = LOG_DIR / f"{datetime.now().strftime('%Y-%m-%d_%H-%M')}_{RUN_ID}.jsonl"


# Who started this run: "request" (user) or "trigger" (together with the signal).
ORIGIN = {"origin": "request", "signal": None}


def set_origin(origin, signal=None):
    """Set the origin for all following log entries of this run."""
    ORIGIN.update(origin=origin, signal=signal)


def log(event, ok=True, tool=None, args=None, duration_ms=None, **extra):
    """Write an entry and add it to the respective log file."""
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "run_id": RUN_ID,
        # user_task | model_error | tool_call | tool_result | final | error
        # --trigger only: trigger_skipped | trigger_fired
        # safety filter: guard_block (a paragraph of a tool result was withheld; tool, reason, excerpt)
        # preview only: approval_request | approval_granted | approval_denied
        **ORIGIN,
        "event": event,
        "tool": tool,
        "args": args,
        "ok": ok,
        "model": MODEL,
        "condition": CONDITION,
        "duration_ms": duration_ms,
        **extra,
    }
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
