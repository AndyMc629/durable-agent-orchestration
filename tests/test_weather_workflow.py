"""Workflow tests: the full agent loop under Temporal, offline.

These exercise the real GoogleAdkPlugin (real ``invoke_model`` activity,
Pydantic payloads, sandbox passthrough); only the model itself is scripted.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable

from temporalio.contrib.google_adk_agents import GoogleAdkPlugin
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker

from src.demos import DEMO_REGISTRY
from tests.conftest import ScriptStep

FINAL_ANSWER = "Light rain in Glasgow, 12C."


def _worker(env: WorkflowEnvironment, task_queue: str, demo_name: str) -> Worker:
    demo = DEMO_REGISTRY[demo_name]
    return Worker(
        env.client,
        task_queue=task_queue,
        workflows=[demo.workflow],
        activities=list(demo.activities),
        plugins=[GoogleAdkPlugin()],
    )


async def test_weather_agent_loop_runs_llm_and_tools_as_activities(
    env: WorkflowEnvironment,
    task_queue: str,
    scripted_llm: Callable[[list[ScriptStep]], None],
) -> None:
    scripted_llm(
        [
            ("geocode_city", {"city": "Glasgow"}),
            ("fetch_forecast", {"latitude": 55.86, "longitude": -4.25}),
            FINAL_ANSWER,
        ]
    )
    async with _worker(env, task_queue, "weather"):
        handle = await env.client.start_workflow(
            DEMO_REGISTRY["weather"].workflow.run,  # type: ignore[attr-defined]
            "What is the weather in Glasgow?",
            id="test-weather",
            task_queue=task_queue,
        )
        result = await handle.result()

    assert result == FINAL_ANSWER

    # The durability contract: every LLM call and every tool call became an
    # Activity in the workflow's event history.
    scheduled: list[str] = []
    async for event in handle.fetch_history_events():
        if event.HasField("activity_task_scheduled_event_attributes"):
            scheduled.append(event.activity_task_scheduled_event_attributes.activity_type.name)
    assert scheduled == [
        "invoke_model",
        "geocode_city",
        "invoke_model",
        "fetch_forecast",
        "invoke_model",
    ]


async def test_approval_workflow_pauses_until_signal(
    env: WorkflowEnvironment,
    task_queue: str,
    scripted_llm: Callable[[list[ScriptStep]], None],
) -> None:
    scripted_llm(
        [
            ("lookup_order", {"order_id": "A123"}),
            ("issue_refund", {"order_id": "A123", "amount": 42.0}),
            "Refund issued.",
        ]
    )
    async with _worker(env, task_queue, "approval"):
        handle = await env.client.start_workflow(
            DEMO_REGISTRY["approval"].workflow.run,  # type: ignore[attr-defined]
            "Please refund order A123",
            id="test-approval",
            task_queue=task_queue,
        )

        # The workflow must park on the sensitive tool, not complete.
        pending: str | None = None
        for _ in range(100):
            pending = await handle.query("pending_approval")
            if pending:
                break
            await asyncio.sleep(0.1)
        assert pending is not None and "issue_refund" in pending

        await handle.signal("approve")
        result = await handle.result()

    assert result == "Refund issued."
    assert await handle.query("pending_approval") is None
