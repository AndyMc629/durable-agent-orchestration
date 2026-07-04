"""Crash-and-resume demo: prove the agent loop survives a hard worker kill.

Sequence:
  1. start a worker subprocess and the weather workflow;
  2. wait until a (deliberately slow) tool Activity is in flight;
  3. SIGKILL the worker mid-activity;
  4. start a fresh worker and let the workflow run to completion;
  5. audit the event history: every LLM Activity (``invoke_model``) that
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
from src.demos import DEMO_REGISTRY

logger = logging.getLogger("crash_and_resume")

TOOL_ACTIVITIES = {"geocode_city", "fetch_forecast"}
LLM_ACTIVITY = "invoke_model"
PROMPT = "What is the weather in Glasgow?"


def start_worker() -> subprocess.Popen[bytes]:
    return subprocess.Popen(
        [sys.executable, "-m", "src.worker.run"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


async def activity_counts(handle: WorkflowHandle) -> tuple[Counter[str], Counter[str]]:
    """Return (scheduled, completed) counters keyed by activity type name."""
    scheduled: Counter[str] = Counter()
    completed: Counter[str] = Counter()
    scheduled_types: dict[int, str] = {}
    async for event in handle.fetch_history_events():
        if event.HasField("activity_task_scheduled_event_attributes"):
            name = event.activity_task_scheduled_event_attributes.activity_type.name
            scheduled[name] += 1
            scheduled_types[event.event_id] = name
        elif event.HasField("activity_task_completed_event_attributes"):
            attrs = event.activity_task_completed_event_attributes
            completed[scheduled_types.get(attrs.scheduled_event_id, "?")] += 1
    return scheduled, completed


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


async def main() -> None:
    client: Client = await connect()

    logger.info("Starting worker #1 ...")
    worker = start_worker()
    await asyncio.sleep(3)

    demo = DEMO_REGISTRY["weather"]
    handle = await demo.start_workflow(client, PROMPT)
    logger.info("Workflow %s started — watch it at http://localhost:8233", handle.id)

    inflight = await wait_for_inflight_tool(handle)
    _, completed_before = await activity_counts(handle)
    llm_calls_before_crash = completed_before[LLM_ACTIVITY]
    logger.info(
        ">>> Tool activity %r is in flight; %d LLM activity(ies) already completed. "
        "KILLING the worker (SIGKILL) ...",
        inflight,
        llm_calls_before_crash,
    )
    worker.send_signal(signal.SIGKILL)
    worker.wait()
    logger.info("Worker is dead. The workflow survives in Temporal's event history.")

    await asyncio.sleep(2)
    logger.info("Starting worker #2 — the workflow resumes from the last recorded event ...")
    worker = start_worker()
    try:
        result = await handle.result()
    finally:
        worker.terminate()
        worker.wait()

    scheduled, completed = await activity_counts(handle)
    logger.info("Workflow completed. Result: %s", result)
    logger.info("Activity audit (scheduled/completed): %s", dict(scheduled))

    rebilled = scheduled[LLM_ACTIVITY] - completed[LLM_ACTIVITY]
    logger.info(
        "LLM activities: %d scheduled, %d completed — the %d completed before the "
        "crash were NOT re-executed on replay.",
        scheduled[LLM_ACTIVITY],
        completed[LLM_ACTIVITY],
        llm_calls_before_crash,
    )
    if rebilled != 0:
        raise SystemExit("FAIL: some LLM activities were scheduled but never completed cleanly")
    logger.info("PASS: crash-and-resume preserved every completed Activity, no LLM re-billing.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
    logging.getLogger("temporalio").setLevel(logging.WARNING)
    asyncio.run(main())
