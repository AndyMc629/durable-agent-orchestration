"""Crash-and-resume demo: prove the agent loop survives a hard worker kill.

Presenter-paced. The script only pauses while the worker is dead (the workflow
cannot advance, so nothing races you) and it prints, at each stage, exactly
what to look at on the workflow's page in the Web UI. Pauses are skipped when
stdin is not a TTY, so the script also runs unattended (CI).

Sequence:
  1. start a worker subprocess and the weather workflow;
  2. wait until a (deliberately slow) tool Activity is in flight;
  3. SIGKILL the worker mid-activity, then pause for the UI tour;
  4. start a fresh worker and let the workflow run to completion;
  5. audit tshe event history: every LLM Activity (``invoke_model``) that
     completed before the crash was scheduled exactly once — replay did not
     re-execute (or re-bill) it.

Run via ``make crash-demo`` with ``make server`` already running.
"""

from __future__ import annotations

import asyncio
import logging
import signal
import subprocess
import sys
import time
from collections import Counter

from temporalio.api.enums.v1 import PendingActivityState
from temporalio.client import Client, WorkflowHandle

from src.common.client import connect
from src.config import get_settings
from src.demos import DEMO_REGISTRY

TOOL_ACTIVITIES = {"geocode_city", "fetch_forecast"}
LLM_ACTIVITY = "invoke_model"
PROMPT = "What is the weather in Glasgow?"
# Keep in sync with _TOOL_OPTIONS in src/demos/weather/tools.py.
TOOL_START_TO_CLOSE_SECONDS = 30


def say(*lines: str) -> None:
    for line in lines:
        print(line, flush=True)


def stage(title: str, *lines: str) -> None:
    print(f"\n=== {title} " + "=" * max(1, 66 - len(title)), flush=True)
    say(*lines)


def pause(prompt: str) -> None:
    """Wait for Enter — but only when a human is attached."""
    if sys.stdin.isatty():
        input(f"\n>>> {prompt} — press Enter when ready ... ")


def start_worker() -> subprocess.Popen[bytes]:
    return subprocess.Popen(
        [sys.executable, "-m", "src.worker.run"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


async def audit_history(
    handle: WorkflowHandle,
) -> tuple[Counter[str], Counter[str], dict[str, int]]:
    """Return (scheduled, completed, final attempt) counters keyed by activity name."""
    scheduled: Counter[str] = Counter()
    completed: Counter[str] = Counter()
    attempts: dict[str, int] = {}
    scheduled_types: dict[int, str] = {}
    async for event in handle.fetch_history_events():
        if event.HasField("activity_task_scheduled_event_attributes"):
            name = event.activity_task_scheduled_event_attributes.activity_type.name
            scheduled[name] += 1
            scheduled_types[event.event_id] = name
        elif event.HasField("activity_task_started_event_attributes"):
            attrs = event.activity_task_started_event_attributes
            name = scheduled_types.get(attrs.scheduled_event_id, "?")
            attempts[name] = max(attempts.get(name, 1), attrs.attempt)
        elif event.HasField("activity_task_completed_event_attributes"):
            done = event.activity_task_completed_event_attributes
            completed[scheduled_types.get(done.scheduled_event_id, "?")] += 1
    return scheduled, completed, attempts


async def wait_for_inflight_tool(handle: WorkflowHandle, timeout: float = 120.0) -> str:
    """Block until a tool activity is executing on the worker.

    In-flight activities never appear in the event history (ActivityTaskStarted
    is only recorded once the activity closes); they are visible as *pending
    activities* on the workflow description.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        description = await handle.describe()
        for pending in description.raw_description.pending_activities:
            if (
                pending.activity_type.name in TOOL_ACTIVITIES
                and pending.state == PendingActivityState.PENDING_ACTIVITY_STATE_STARTED
            ):
                return pending.activity_type.name
        await asyncio.sleep(0.2)
    raise TimeoutError("no tool activity went in-flight within the timeout")


async def wait_result_narrating(handle: WorkflowHandle, inflight: str) -> str:
    """Await the workflow result, announcing the tool retry when it becomes visible."""
    result_task = asyncio.ensure_future(handle.result())
    announced = 1
    while not result_task.done():
        description = await handle.describe()
        for pending in description.raw_description.pending_activities:
            if pending.activity_type.name == inflight and pending.attempt > announced:
                announced = pending.attempt
                say(
                    f"  ... {inflight} is now on attempt {announced} of the SAME scheduled"
                    " Activity — refresh the page to see it in Pending Activities."
                )
        await asyncio.wait([result_task], timeout=1.0)
    return result_task.result()


async def main() -> None:
    client: Client = await connect()
    settings = get_settings()

    stage("STAGE 1/4 — start worker #1 and the weather workflow")
    worker = start_worker()
    await asyncio.sleep(3)

    demo = DEMO_REGISTRY["weather"]
    handle = await demo.start_workflow(client, PROMPT)
    url = f"http://localhost:8233/namespaces/{settings.temporal_namespace}/workflows/{handle.id}"
    say(
        f"Workflow started: {handle.id}",
        f"Open it now and stay on this one page:  {url}",
        "",
        "Waiting for the first Claude call to finish and a tool Activity to start ...",
    )

    inflight = await wait_for_inflight_tool(handle)
    _, completed_before, _ = await audit_history(handle)
    llm_calls_before_crash = completed_before[LLM_ACTIVITY]
    worker.send_signal(signal.SIGKILL)
    worker.wait()

    stage(
        f"STAGE 2/4 — CRASH: worker SIGKILLed while {inflight!r} was executing",
        f"{llm_calls_before_crash} Claude call(s) ({LLM_ACTIVITY}) had already completed.",
        "No worker process exists any more. The workflow is frozen — take your time.",
        "",
        "On the workflow page, top to bottom:",
        "  1. Status (next to the workflow id): still 'Running'. The agent's state is",
        "     the event history in Temporal, not the dead process.",
        f"  2. 'Pending Activities' card (above the event history): {inflight},",
        "     Attempt 1. This card — not the history — is where in-flight work shows.",
        "  3. Event History (below): the LAST row is 'ActivityTaskScheduled' for",
        f"     {inflight}. Running work is only written to history when it closes,",
        "     so the crash left no half-written state behind.",
        f"  4. Click the earlier {LLM_ACTIVITY} 'ActivityTaskCompleted' row: the full",
        "     Claude response is stored as its result. Replay reuses this payload;",
        "     the API is never called again for a completed step.",
        "",
        f"Optional: stay here ~{TOOL_START_TO_CLOSE_SECONDS}s and refresh — the Pending",
        "Activities card flips to 'Attempt 2' with Last Failure 'activity StartToClose",
        "timeout'. Temporal queues the retry even though no worker exists to run it.",
    )
    pause("Start the replacement worker")

    stage(
        "STAGE 3/4 — RESUME: starting worker #2",
        "If attempt 2 hasn't appeared yet, Temporal is still waiting out the dead",
        f"attempt's {TOOL_START_TO_CLOSE_SECONDS}s start-to-close timeout — without",
        "heartbeats it cannot tell a dead worker from a slow activity. Nothing is",
        "wrong; narrate the wait.",
    )
    worker = start_worker()
    try:
        result = await wait_result_narrating(handle, inflight)
    finally:
        worker.terminate()
        worker.wait()

    scheduled, completed, attempts = await audit_history(handle)
    stage(
        "STAGE 4/4 — COMPLETED: audit of the final event history",
        f"Result: {result}",
        "",
        "Refresh the page: history now shows the killed tool completing on a later",
        "attempt under its ORIGINAL 'ActivityTaskScheduled' row, then the loop",
        f"finishing normally. Audit ({url}):",
    )
    for name in sorted(scheduled):
        say(
            f"  {name}: scheduled {scheduled[name]}, completed {completed[name]},"
            f" final attempt {attempts.get(name, 1)}"
        )
    say(
        "",
        f"  -> {inflight} finished on attempt {attempts.get(inflight, 1)}: the retry reused",
        "     the same scheduled Activity, so nothing before it was redone.",
        f"  -> {LLM_ACTIVITY} (Claude): {scheduled[LLM_ACTIVITY]} scheduled /"
        f" {completed[LLM_ACTIVITY]} completed — each call ran exactly once;",
        f"     the {llm_calls_before_crash} completed before the crash were never"
        " re-executed or re-billed.",
    )

    if scheduled[LLM_ACTIVITY] != completed[LLM_ACTIVITY]:
        raise SystemExit("FAIL: some LLM activities were scheduled more than they completed")
    say("", "PASS: crash-and-resume preserved every completed Activity, no LLM re-billing.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s: %(message)s")
    asyncio.run(main())
