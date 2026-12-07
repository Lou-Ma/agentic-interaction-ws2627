import sys

# Importing config first checks the configuration (.env) and stops with exit code 1 if it is incomplete.
from .config import AUTO_APPROVE, CONDITION, describe_exit
from .logger import log
from .loop import AgentError, run
from .mode import create_mode
from .trigger import run_trigger


# Define how the program starts from the command line.
def main() -> int:
    # Make sure to always print in UTF-8, because the Windows console would otherwise fail on characters like ' '.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    # Read answers (approval in preview) as UTF-8; 'utf-8-sig' drops the BOM that Windows PowerShell adds to piped input.
    if sys.stdin:
        sys.stdin.reconfigure(encoding="utf-8-sig", errors="replace")

    # Check whether a question has been provided.
    if len(sys.argv) < 2:
        print(
            "No question given. Start the agent with your question in quotes, "
            'e.g. python -m agent "What is in the calendar on 29.10.2026?"',
            file=sys.stderr,
        )
        return 2

    # Construct the question correctly, using spaces.
    task = " ".join(sys.argv[1:])

    # --trigger starts the agent without a task.
    triggered = sys.argv[1] == "--trigger"
    if triggered and len(sys.argv) > 2:
        print("--trigger does not take a task.", file=sys.stderr)
        return 2

    # Run the process and catch the errors.
    try:
        mode = create_mode(CONDITION, AUTO_APPROVE)
        print(run_trigger(mode) if triggered else run(task, mode))
        return 0
    except AgentError as e:
        log("error", ok=False, error=str(e), reason=e.reason, steps=e.steps)
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        log("error", ok=False, error=f"{type(e).__name__}: {e}", reason="exception")
        print(f"Error: {e}", file=sys.stderr)
        return 1


# Ensure, that main() is automatically executed only when the file is launched directly (entry point).
if __name__ == "__main__":
    exit_code = main()
    # Only describe if there are errors, not if it was a successful run.
    if exit_code != 0:
        describe_exit(exit_code)
    sys.exit(exit_code)
