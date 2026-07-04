"""The weather ADK agent. Model comes from the single provider seam."""

from __future__ import annotations

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from google.adk.agents import Agent

    from src.common.model import build_model
    from src.demos.weather.tools import TOOLS

INSTRUCTION = (
    "You are a weather assistant. To answer a weather question you MUST first "
    "call geocode_city to resolve the city, then fetch_forecast with the "
    "returned coordinates. Answer concisely in one or two sentences."
)


def build_agent() -> Agent:
    return Agent(
        name="weather_agent",
        model=build_model(),
        instruction=INSTRUCTION,
        tools=list(TOOLS),
    )
