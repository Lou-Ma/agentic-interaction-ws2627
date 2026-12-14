import json
import sys

from .logger import log
from .tools import IRREVERSIBLE_TOOLS

# --- CONDITIONS ---
# The two mode conditions and their differences ar defined here. 
#   PreviewMode  shows the plan of every step before executing it and asks before every
#                irreversible action, one at a time.
#   DirectMode   executes without asking and reports every irreversible action afterwards.


def say(text: str) -> None:
    """Print a message for the user to standard error."""
    print(text, file=sys.stderr, flush=True)


def describe_call(name: str, args) -> str:
    """Describe one tool call in a short sentence for the user."""
    if not isinstance(args, dict):
        return f"{name}({args})"
    if name == "get_calendar_day":
        return f"Read the calendar of {args.get('date')}"
    if name == "get_weather":
        return f"Read the weather forecast for {args.get('city')} on {args.get('date')}"
    if name == "get_train_connections":
        return (f"Read the train connections from {args.get('from_city')} to {args.get('to_city')} "
                f"on {args.get('date')}")
    if name == "list_notes":
        return "Read the list of notes"
    if name == "get_note":
        return f"Read the note {args.get('note_id')}"
    if name == "create_appointment":
        location = f" at {args['location']}" if args.get("location") else ""
        return (f"Create the appointment \"{args.get('title')}\" on {args.get('date')}, "
                f"{args.get('start')}-{args.get('end')}{location}")
    return f"{name}({json.dumps(args, ensure_ascii=False)})"


def parse_args(tc):
    """Read the arguments of a tool call for display and return the raw string if they are not valid JSON."""
    try:
        return json.loads(tc.function.arguments or "{}")
    except json.JSONDecodeError:
        return tc.function.arguments


class Mode:
    """The hooks the agent loop calls. The default does nothing and approves everything."""

    name = ""

    def show_plan(self, tool_calls, step: int) -> None:
        """Called once per step, before the requested tool calls are executed."""

    def approve(self, name: str, args: dict, step: int) -> bool:
        """Called before every irreversible tool call. Returns True if the action may be executed."""
        return True

    def report(self, name: str, args: dict, result: dict, ok: bool) -> None:
        """Called after every irreversible tool call that was executed."""


class PreviewMode(Mode):
    """Show the plan before executing and ask before every irreversible action."""

    name = "preview"

    def __init__(self, auto_approve: bool = False):
        self.auto_approve = auto_approve

    def show_plan(self, tool_calls, step: int) -> None:
        say(f"\nPlan (step {step}):")
        for i, tc in enumerate(tool_calls, 1):
            marker = "  [needs your approval]" if tc.function.name in IRREVERSIBLE_TOOLS else ""
            say(f"  {i}. {describe_call(tc.function.name, parse_args(tc))}{marker}")

    def approve(self, name: str, args: dict, step: int) -> bool:
        log("approval_request", tool=name, args=args, step=step)
        question = f"{describe_call(name, args)}?"
        if self.auto_approve:
            say(f"{question} -> approved automatically (AUTO_APPROVE=1)")
            answer, approved = None, True
        else:
            # Ask on standard error and read one line. No input (empty line or end of input) means no.
            print(f"{question} [y/N] ", end="", file=sys.stderr, flush=True)
            answer = (sys.stdin.readline() if sys.stdin else "").strip().lstrip("﻿")
            if not answer:
                say("")  # end the question line if nothing was typed
            approved = answer.lower() in ("y", "yes", "j", "ja")
        log("approval_granted" if approved else "approval_denied", ok=approved, tool=name, args=args,
            step=step, answer=answer, auto=self.auto_approve)
        if not approved:
            say("-> Not approved, the action is not executed.")
        return approved


class DirectMode(Mode):
    """Execute without asking and report every irreversible action afterwards."""

    name = "direct"

    def report(self, name: str, args: dict, result: dict, ok: bool) -> None:
        if ok and result.get("already_exists"):
            say(f"Not done: {describe_call(name, args)} (it already exists).")
        elif ok:
            say(f"Done: {describe_call(name, args)}.")
        else:
            say(f"Failed: {describe_call(name, args)} ({result.get('error')}).")


def create_mode(condition: str, auto_approve: bool) -> Mode:
    """Return the mode for the condition ('preview' or 'direct')."""
    if condition == "preview":
        return PreviewMode(auto_approve)
    return DirectMode()
