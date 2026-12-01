# Durable agent orchestration — Temporal × Google ADK

Temporal brought *inside* the ADK agentic loop. The agent's reasoning loop runs
as a Temporal Workflow, and every LLM call and every tool call executes as a
durable Temporal **Activity**. See [Temporal-ADK integration](https://temporal.io/blog/google-adk-temporal-integration-bts). 

Kill the worker mid-run and the loop resumes
from the last completed step. Completed LLM calls are replayed from history,
never re-executed and never re-billed. 

This repo is a minimal, pluggable
scaffold for the experimental [`temporalio[google-adk]`](https://github.com/temporalio/sdk-python)
integration (SDK 1.24.0), running **Anthropic Claude** by default via ADK's
LiteLLM route (Gemini available behind one env var). Verified API facts and
integration bugs live in [NOTES.md](NOTES.md).

## Prerequisites

- Python 3.12 and [uv](https://docs.astral.sh/uv/)
- [Temporal CLI](https://docs.temporal.io/cli) (`brew install temporal`)
- An Anthropic API key

## Setup

```sh
make install
cp .env.example .env   # then set ANTHROPIC_API_KEY=sk-ant-...
```

`.env` knobs: `PROVIDER` (`anthropic`, default, or `gemini`) and the matching
key (`ANTHROPIC_API_KEY` / `GEMINI_API_KEY`). The provider is resolved in one
place only — `src/common/model.py::build_model()`. Swapping to OpenAI is a
one-line change of the model string there (`openai/gpt-...`) plus its key.

## Running the demos

Three terminals:

```sh
make server    # Temporal dev server: gRPC :7233, Web UI http://localhost:8233
make worker    # the demo worker (all demos on one task queue)
```

### Demo 1 — weather (durability)

```sh
make run DEMO=weather PROMPT="weather in Glasgow"
```

Open the workflow at <http://localhost:8233>: the event history shows the
agentic loop with every step as an Activity —
`invoke_model → geocode_city → invoke_model → fetch_forecast → invoke_model`.

### Crash-and-resume walkthrough

```sh
make crash-demo   # needs `make server` running; spawns its own workers
```

The script starts the weather workflow, waits until a (deliberately slow) tool
Activity is in flight, **SIGKILLs the worker**, then starts a fresh one and
lets the run complete. What to watch at :8233:

1. While the worker is dead the workflow stays **Running** — its state *is*
   the event history, not the process.
2. After restart, the killed tool Activity is retried as **attempt 2 of the
   same scheduled Activity**; nothing before it is redone.
3. In the final history each `invoke_model` (Claude) Activity appears
   **exactly once** — the script exits non-zero if any LLM call was
   re-executed.

### Demo 2 — approval (human-in-the-loop)

```sh
make run DEMO=approval PROMPT="Please refund order A123, it arrived damaged"
```

The agent looks the order up, then the workflow **pauses** before the
sensitive `issue_refund` tool (a Temporal Signal gate + `wait_condition`).
The `run` command prints the workflow id; while paused you can inspect it:

```sh
temporal workflow query -w <workflow-id> --type pending_approval
make approve ID=<workflow-id>
```

The pause is durable: restart the worker while it waits and it is still
waiting — for hours or weeks — with no process pinned.

## Add your own demo

Each demo is a self-contained package under `src/demos/<name>/`; the worker
and CLI build themselves from the registry, so no file outside your package
changes:

1. `mkdir src/demos/mydemo`
2. `tools.py` — plain `@activity.defn` functions, plus ADK tool wrappers via
   `src.common.tools.activity_tool(fn, start_to_close_timeout=..., retry_policy=...)`.
   Export the activity list as `ACTIVITIES`. (No
   `from __future__ import annotations` in this module — see NOTES.md.)
3. `agent.py` — `build_agent() -> Agent`, taking its model from
   `src.common.model.build_model()`.
4. `workflow.py` — a `@workflow.defn` class whose single `@workflow.run`
   method drives the agent via `src.common.runner.run_agent(...)`.
5. `client.py` — `async def start(client, prompt) -> WorkflowHandle`, plus any
   signal helpers.
6. `__init__.py` — export the contract:
   `DEMO = Demo(name="mydemo", workflow=..., activities=ACTIVITIES, start=start)`.
7. `make worker` (restart) — the registry auto-discovers the package.
8. `make run DEMO=mydemo PROMPT="..."`

## Development

```sh
make test   # offline unit tests for the tool activities; no API key needed
make lint   # ruff + mypy
make fmt
```

The worker also ships as a slim container (the Temporal dev server stays a
local process):

```sh
docker build -f deploy/Dockerfile -t adk-demos-worker .
docker run --env-file .env adk-demos-worker
```

## Caveats (honest ones)

1. **Event-history growth.** Every model request/response is persisted in the
   workflow history. Long agent sessions with large contexts will hit history
   size limits; in production, store large payloads in a blob store and pass
   references (the claim-check pattern).
2. **Per-step persistence adds latency.** Each LLM/tool hop is a round-trip
   through the Temporal server rather than an in-process call. For a
   stateless, best-effort chatbot that overhead buys little; for durable,
   long-running or regulated flows it is exactly the trade you want.
