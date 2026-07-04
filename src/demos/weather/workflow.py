"""Durable weather workflow: the ADK agent loop runs inside Temporal."""

from __future__ import annotations

from temporalio import workflow

from src.common.runner import run_agent
from src.demos.weather.agent import build_agent


@workflow.defn
class WeatherWorkflow:
    @workflow.run
    async def run(self, prompt: str) -> str:
        return await run_agent(build_agent(), prompt)
