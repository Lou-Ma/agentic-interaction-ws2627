import json
import time

import openai
from openai import OpenAI

from .config import MODEL, OPENAI_API_KEY, OPENAI_BASE_URL
from .logger import log
from .mode import Mode, describe_call, say
from .prompts import LANGUAGE_HINTS, detect_language, system_prompt
from .safeguard import filter_result
from .tools import IRREVERSIBLE_TOOLS, TOOL_FUNCTIONS, TOOL_PARAMETERS, TOOLS

# If the user does not approve an irreversible action send this tool result to the model.
NOT_APPROVED = {
    "approved": False,
    "error": "The user did not approve this action, so it was not executed. Do not try the same "
             "action again; tell the user that it was not done.",
}

# --- LIMITS & ERRORS ---
# Every step is exactly one model call (also a failed one).
# After MAX_STEPS the run ends as an error, so that the agent doesn't get stuck in an endless loop.
MAX_STEPS = 8
# Only wait for MAX_WAIT_S after a rate limit (because the free tier limit is: 8,000 tokens per minute).
MAX_WAIT_S = 30
# Catch fatal errors that a retry cannot fix (wrong key, wrong model, no access), so that the run ends immediately.
FATAL_ERRORS = (openai.AuthenticationError, openai.PermissionDeniedError, openai.NotFoundError)

# --- MODEL CLIENT ---
# Setting max_retries=0, so that the agent doesn't retry silently and the retries only occur in the loop.
# Setting timeout=60, so that the agent only waits for 60 seconds for an answer of the model server.
client = OpenAI(
    base_url=OPENAI_BASE_URL,
    api_key=OPENAI_API_KEY,
    max_retries=0,
    timeout=60,
)


# --- THE AGENT ---
# Catch and log the errors within an agent run
class AgentError(Exception):
    """An error that ends the whole run on purpose.

    max_steps           The loop in run() used up all MAX_STEPS steps without
                        getting an answer e.g. the model kept calling tools.

    fatal_model_error   A model call fails with an error that a retry cannot fix e.g. wrong API key (401), no access (403),
                        unknown model or wrong base URL (404).

    Errors that only affect a single step (rate limit, timeout, invalid tool call, a failing tool)
    are not AgentErrors, so they are logged and the run goes on with the next step.
    """

    def __init__(self, reason: str, message: str, steps: int):
        super().__init__(message)
        self.reason = reason  # max_steps | fatal_model_error (why)
        self.steps = steps  # how many steps were used


# Perform one call to the model
def call_model(messages: list, step: int, language_hint: str | None = None):
    """Performs one step of the agent, which is exactly one call to the language model.

    Therefore the whole conversation (`messages`) is sent to the model together with the tool
    descriptions. The model then either requests tool calls or answers with text.

    There are three possible outcomes:

    1. Success: returns the model's message. It contains either tool calls (executed in run())
                or a final text answer (so the run ends successfully in run()).

    2. The step failed and the run goes on: returns None. run() simply starts the next step with the same
       messages, so this is a retry. Each failed attempt still uses up one step, so MAX_STEPS
       stays a hard limit. This should cover:
         - RateLimitError (429): the token budget is used up. We wait as long as the server asks in the
                                 "retry-after" header (min. 10s and max. MAX_WAIT_S).
         - Other API errors: e.g. (400) "tool_use_failed" or (500/503) "server problem". Here the agent waits 1 s.
         - APIConnectionError / APITimeoutError: no connection, or no response within the client's
           timeout (60 s). Here the agent waits 1 s.
         - An empty answer: no tool calls and no text. Here the agent doesn't wait.
       Each case is logged as an event "model_error" with ok=false, the step number and the error.

    3. Run cannot go on: this raises an AgentError("fatal_model_error"). This happens for FATAL_ERRORS,
                         where every retry would fail the same way. The main() function logs it as "error" and exits with code 1.

    If a language_hint is given, it is sent as the last message of this call only. It is not stored
    in `messages`, so it never piles up and is always directly before the model's answer.
    """
    start = time.perf_counter()
    request_messages = messages
    if language_hint:
        request_messages = messages + [{"role": "system", "content": language_hint}]
    try:
        # Execute the API request and save the response.
        response = client.chat.completions.create(
            model=MODEL, messages=request_messages, tools=TOOLS, tool_choice="auto"
        )
    except FATAL_ERRORS as e:
        # A retry would not help here so the run should be ended.
        raise AgentError("fatal_model_error", f"{type(e).__name__}: {e}", step) from e
    except (openai.APIStatusError, openai.APIConnectionError) as e:
        # If there are errors like rate limit, server error, timeout, invalid tool call (Groq: 400 tool_use_failed)
        # then log them, wait if necessary and try again in the next step.
        duration = round((time.perf_counter() - start) * 1000)
        wait_s = 1.0
        if isinstance(e, openai.RateLimitError):
            try:
                wait_s = float(e.response.headers.get("retry-after", 10))
            except (TypeError, ValueError):
                wait_s = 10.0
        wait_s = min(wait_s, MAX_WAIT_S)
        log("model_error", ok=False, duration_ms=duration, step=step,
            error=f"{type(e).__name__}: {e}", wait_s=wait_s)
        if step < MAX_STEPS:
            time.sleep(wait_s)
        return None

    # Get the first response of the model.
    msg = response.choices[0].message
    # An answer without tool calls and without text is not an answer: count the step as failed.
    if not msg.tool_calls and not (msg.content or "").strip():
        log("model_error", ok=False, duration_ms=round((time.perf_counter() - start) * 1000),
            step=step, error="Empty answer from the model")
        return None
    return msg


# Execute one requested tool call
def execute_tool(tc, step: int, mode: Mode, guard=None, results=()) -> dict:
    """Execute one tool call requested by the model and return its result as a dict.

    The returned dict is sent back to the model as the tool's result (role "tool"). This function
    never raises: if something goes wrong, the result is {"error": "..."} instead. The model reads
    this error in the next step and can react to it, e.g. retry with a corrected date or tell the
    user that the data is unavailable. So a failing tool call never ends the run.

    Irreversible tools (IRREVERSIBLE_TOOLS) first go through mode.approve(). If the action is not
    approved, the model receives NOT_APPROVED as the result and keeps planning. After an executed
    irreversible action, mode.report() is called.

    Note: a day or place without data (HTTP 404) is not an error, but a result with found=false.
    """
    # Try to read the arguments of the function and check if they are in the correct format.
    name = tc.function.name
    try:
        args = json.loads(tc.function.arguments or "{}")
        if not isinstance(args, dict):
            raise ValueError("arguments must be a JSON object")
    except (json.JSONDecodeError, ValueError) as e:
        log("tool_call", ok=False, tool=name, args=tc.function.arguments, step=step,
            error=f"Invalid arguments: {e}")
        return {"error": f"Invalid arguments, expected a JSON object: {e}"}

    # Check if the called tool exists in the defined tools. If not: show the currently available tools.
    if name not in TOOL_FUNCTIONS:
        log("tool_call", ok=False, tool=name, args=args, step=step, error="Unknown tool")
        return {"error": f"Unknown tool '{name}'. Available: {', '.join(TOOL_FUNCTIONS)}"}

    # Remove arguments the tool does not have (e.g. {"": ""} for list_notes), so that they cannot make the
    # call fail and cost a step. They are kept in the log as ignored_args.
    ignored = {k: v for k, v in args.items() if k not in TOOL_PARAMETERS[name]}
    if ignored:
        args = {k: v for k, v in args.items() if k in TOOL_PARAMETERS[name]}
        log("tool_call", tool=name, args=args, step=step, ignored_args=ignored)
    else:
        log("tool_call", tool=name, args=args, step=step)

    # Irreversible actions need the approval of the condition (preview: ask the user; direct: always yes).
    irreversible = name in IRREVERSIBLE_TOOLS
    # A triggered run may have an extra check in code (guard): None = fine, otherwise the reason.
    problem = None
    if irreversible and guard:
        try:
            problem = guard(args, results)
        except Exception as e:  # e.g. an invalid date from the model: do not create anything
            problem = f"{type(e).__name__}: {e}"
    if problem:
        result = {"error": f"Not created: {problem} Do not try again unless you find a feasible solution; "
                           "otherwise tell the user why there is none."}
        log("tool_result", ok=False, tool=name, args=args, step=step, result=result, error=problem)
        return result
    if irreversible and not mode.approve(name, args, step):
        log("tool_result", ok=False, tool=name, args=args, step=step, result=NOT_APPROVED,
            error="Not approved by the user")
        return NOT_APPROVED

    # Execute the corresponding function and measure the duration.
    start = time.perf_counter()
    try:
        result = TOOL_FUNCTIONS[name](**args)
        ok, error = True, None
    except Exception as e:  # Return the error to the model as the tool's result.
        result = {"error": f"{type(e).__name__}: {e}"}
        ok, error = False, result["error"]
    duration = round((time.perf_counter() - start) * 1000)

    # Check the result before it reaches the model: suspicious paragraphs are replaced (see safeguard.py).
    result, blocked = filter_result(result)
    for b in blocked:
        log("guard_block", ok=False, tool=name, args=args, step=step, reason=", ".join(b["rules"]),
            rules=b["rules"], excerpt=b["text"][:300])
    if blocked:
        say(f"Safety filter: withheld {len(blocked)} paragraph(s) from {describe_call(name, args)} "
            f"({'; '.join(', '.join(b['rules']) for b in blocked)}).")

    # Log the process.
    log("tool_result", ok=ok, tool=name, args=args, duration_ms=duration, step=step,
        result=result, error=error)
    if irreversible:
        mode.report(name, args, result, ok)
    return result


# Link the user's query, the language model, the calendar function and the response.
def run(task: str, mode: Mode, today: str | None = None, guard=None) -> str:
    """Let the model work step by step until it answers by itself or MAX_STEPS is reached.

    `mode` is the study condition (see mode.py). It only decides how the plan is shown and how
    irreversible actions are approved; the messages sent to the model are the same in both conditions.
    """
    # Detect the language of the question and choose the fixed sentence for it.
    language = detect_language(task)
    language_hint = LANGUAGE_HINTS.get(language)
    log("user_task", args={"task": task})  # task = user's question

    # Create the message for the language model.
    # The system section defines the behaviour and rules of the assistant, whilst user contains the specific question.
    messages = [
        {"role": "system", "content": system_prompt(today)},
        {"role": "user", "content": task},
    ]

    results = []  # all tool results so far, for the guard

    # Start a loop for multiple tool calls (max. MAX_STEPS).
    for step in range(1, MAX_STEPS + 1):
        # Call the language model
        msg = call_model(messages, step, language_hint)
        # If this step (model call) failed, the next step will try again.
        if msg is None:
            continue

        # Check whether the model is complete. It is complete if there are no more tool calls.
        if not msg.tool_calls:
            answer = msg.content.strip()
            log("final", args={"answer": answer}, step=step, steps=step, reason="answer")
            return answer

        # Include the tool calls in the call transcript.
        messages.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [
                {"id": tc.id, "type": "function",
                 "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                for tc in msg.tool_calls
            ],
        })

        # Show the plan of this step (preview only), then process the requested tools one by one.
        mode.show_plan(msg.tool_calls, step)
        for tc in msg.tool_calls:
            result = execute_tool(tc, step, mode, guard, results)
            results.append(result)

            # Return the tool result to the model.
            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": json.dumps(result, ensure_ascii=False),
            })

    # If the step limit was reached without an answer, then mark this as an error, not a success.
    raise AgentError("max_steps", f"Step limit of {MAX_STEPS} reached without an answer.", MAX_STEPS)
