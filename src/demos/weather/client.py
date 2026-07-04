"""Client-side helpers for the weather demo."""

from __future__ import annotations

import uuid

from temporalio.client import Client, WorkflowHandle

from src.config import get_settings
from src.demos.weather.workflow import WeatherWorkflow


async def start(client: Client, prompt: str) -> WorkflowHandle[WeatherWorkflow, str]:
    return await client.start_workflow(
        WeatherWorkflow.run,
        prompt,
        id=f"weather-{uuid.uuid4().hex[:8]}",
        task_queue=get_settings().task_queue,
    )
