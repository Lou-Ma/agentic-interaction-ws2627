# agentic-interaction-ws2627

A day and travel planner agent that works with a simulated calendar, timetable, weather service and notes. It solves tasks in several steps, shows its plan for approval before acting, and uses no real accounts or personal data. A typical task:

> "Get me to my 14:00 meeting in Stuttgart on Thursday by train, and remind me to take an umbrella if it rains."

## Requirements

- Python 3.11 or newer
- Git
- An API key for an OpenAI-compatible endpoint. By default the project uses Groq; you can create a free key at [console.groq.com](https://console.groq.com/keys).

## Setup

Clone the repository and change into it. All following commands are run from the repository root.

```bash
git clone https://github.com/<github-username>/agentic-interaction-ws2627.git
cd agentic-interaction-ws2627
```

Then create a virtual environment and install the dependencies.

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Windows (PowerShell)**

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Configuration

Create a file named `.env` in the repository root with the following content and replace the placeholder with your own API key. The other values can stay as they are. To use a different OpenAI-compatible endpoint or model, change `OPENAI_BASE_URL` and `MODEL`.

```
OPENAI_BASE_URL=https://api.groq.com/openai/v1
MODEL=openai/gpt-oss-20b
OPENAI_API_KEY=<your-api-key>
DATA_BASE_URL=https://jhbelz.github.io/agentic-interaction-data/v1
```

`.env` is listed in `.gitignore` and must never be committed. Environment variables that are already set take precedence over `.env`.

## Conditions

The agent always runs in one of two study conditions, set with the environment variable `CONDITION`. Without `CONDITION`, or with any other value, the agent stops with an error message.

| `CONDITION` | Behaviour |
|---|---|
| `preview` | Before each step, the agent reveals his plan, and before every irreversible action, he asks for permission. He carries out one action at a time. Only `y`/`yes` approves; `n`, any other answer or no input means *not approved*. |
| `direct` | The agent executes every action without asking and reports irreversible actions afterwards. |

**macOS / Linux**

```bash
CONDITION=preview python -m agent "Block one hour of buffer for me on 29 Oct 2026 at 17:00."
CONDITION=direct  python -m agent "Block one hour of buffer for me on 29 Oct 2026 at 17:00."
```

**Windows (PowerShell)**

```powershell
$env:CONDITION="preview"; python -m agent "Block one hour of buffer for me on 29 Oct 2026 at 17:00."
$env:CONDITION="direct";  python -m agent "Block one hour of buffer for me on 29 Oct 2026 at 17:00."
```

## Example

```bash
CONDITION=direct python -m agent "What is in the calendar on 29.10.2026?"
CONDITION=direct python -m agent "How do I get to Munich on 29 Oct 2026, and do I need an umbrella?"
```

The agent can read the calendar, the weather forecast and train connections from the mock data at `DATA_BASE_URL`. For places or days without data it says so (instead of guessing).

The agent can also create appointments (`create_appointment`). This is the only irreversible tool and is defined in the set `IRREVERSIBLE_TOOLS` in `agent/tools.py`. New appointments are written to `var/calendar.jsonl`, one JSON line per appointment with the same fields as the mock data. 

The answer is printed to standard output and for every run there is a log file written to `logs/`.

## Context trigger

With `--trigger` the agent gets no task. It reads the time, quiet hours and signals from `context.json` once, and acts only if there is a signal and it is not within quiet hours. Otherwise it does nothing and says why. The environment variable `NOW` replaces the time from the context.

**macOS / Linux**

```bash
# outside quiet hours
NOW=2026-10-29T07:20 CONDITION=direct python -m agent --trigger
# inside quiet hours: does nothing and says why
NOW=2026-10-29T23:10 CONDITION=direct python -m agent --trigger
```

**Windows (PowerShell)**

```powershell
# outside quiet hours
$env:CONDITION="direct"; $env:NOW="2026-10-29T07:20"; python -m agent --trigger
# inside quiet hours: does nothing and says why
$env:CONDITION="direct"; $env:NOW="2026-10-29T23:10"; python -m agent --trigger
```

In the log, every entry has the field `origin` (`request` or `trigger`) and, for a triggered run, the `signal` that triggered it.

## Which Amershi guideline the approval dialog violates

The dialog violates G9 *Support efficient correction*: the user can only accept or reject the action as a whole and cannot change the time or title, so a small mistake means rejecting it and asking again. It also violates G11 *Make clear why the system did what it did*: it shows what the agent wants to do, but not why or which information the plan is based on.
