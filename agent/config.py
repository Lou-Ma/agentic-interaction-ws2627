import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# --- EXIT CODES ---
# Short description of every exit code. The error descriptions are printed at the end of a run.
EXIT_CODES = {
    0: "Success: the agent answered the question.",
    1: "Error: the agent could not answer the question (see the error message above).",
    2: "Usage error: the agent was started incorrectly.",
}


def describe_exit(code: int) -> None:
    """Print the exit code and its meaning to stderr."""
    print(f"Exit code {code}: {EXIT_CODES[code]}", file=sys.stderr)


# --- CONFIGURATION ---
# Define the path to the configuration file (.env) and load it.
# Environment variables that have already been set override the values in the .env file.
ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env", override=False)

# Check whether the configuration is complete.
REQUIRED = ["OPENAI_BASE_URL", "OPENAI_API_KEY", "MODEL", "DATA_BASE_URL"]
missing = [name for name in REQUIRED if not os.environ.get(name)]
if missing:
    print(f"Missing configuration: {', '.join(missing)} (see README.md)", file=sys.stderr)
    describe_exit(1)
    sys.exit(1)

# Check the study condition, to decide how irreversible actions are approved.
CONDITIONS = ("preview", "direct")
CONDITION = os.environ.get("CONDITION", "")
if CONDITION not in CONDITIONS:
    print(f"Missing or invalid CONDITION={CONDITION!r}: set CONDITION=preview or CONDITION=direct "
          "(see README.md)", file=sys.stderr)
    describe_exit(1)
    sys.exit(1)
# AUTO_APPROVE=1 approves every irreversible action in the preview condition without asking.
AUTO_APPROVE = os.environ.get("AUTO_APPROVE") == "1"
# NOW=YYYY-MM-DDTHH:MM replaces the time from the context (only used with --trigger).
NOW = os.environ.get("NOW", "").strip()

OPENAI_BASE_URL = os.environ["OPENAI_BASE_URL"]
OPENAI_API_KEY = os.environ["OPENAI_API_KEY"]
MODEL = os.environ["MODEL"]
DATA_BASE_URL = os.environ["DATA_BASE_URL"].rstrip("/")
