"""Shared fixtures: a time-skipping Temporal environment and a scripted LLM.

The workflow tests run the *real* integration stack — GoogleAdkPlugin, the
real ``invoke_model`` activity, the Pydantic converter, the sandbox — but the
LLM itself is stubbed at ADK's ``LLMRegistry`` seam, so no API key and no
network are needed.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Callable

import pytest
import pytest_asyncio
from google.adk.models import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment

import src.demos.approval.tools as approval_tools
import src.demos.weather.tools as weather_tools

# A script step is either a tool call to make or the final text to return.
ScriptStep = tuple[str, dict[str, object]] | str


class ScriptedLlm(BaseLlm):
    """Deterministic stand-in for a real model.

    The step index is the number of tool results seen so far in the request,
    so the script advances exactly once per completed tool round-trip and is
    stable under workflow replay.
    """

    script: list[ScriptStep] = []

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncIterator[LlmResponse]:
        tool_results = sum(
            1
            for content in llm_request.contents or []
            for part in content.parts or []
            if part.function_response is not None
        )
        step = self.script[min(tool_results, len(self.script) - 1)]
        if isinstance(step, str):
            part = types.Part(text=step)
        else:
            name, args = step
            part = types.Part(function_call=types.FunctionCall(name=name, args=dict(args)))
        yield LlmResponse(content=types.Content(role="model", parts=[part]))


@pytest.fixture
def scripted_llm(monkeypatch: pytest.MonkeyPatch) -> Callable[[list[ScriptStep]], None]:
    """Install a script for all LLM calls resolved through ADK's registry."""

    def install(script: list[ScriptStep]) -> None:
        def fake_new_llm(model: str) -> BaseLlm:
            llm = ScriptedLlm(model=model)
            llm.script = script
            return llm

        monkeypatch.setattr(
            "google.adk.models.registry.LLMRegistry.new_llm", staticmethod(fake_new_llm)
        )

    return install


@pytest.fixture(autouse=True)
def fast_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove the deliberate crash-window sleeps so tests are fast."""
    monkeypatch.setattr(weather_tools, "TOOL_DELAY_SECONDS", 0.0)
    monkeypatch.setattr(approval_tools, "TOOL_DELAY_SECONDS", 0.0)


@pytest_asyncio.fixture
async def env() -> AsyncIterator[WorkflowEnvironment]:
    """Time-skipping Temporal test environment with the Pydantic converter."""
    async with await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    ) as environment:
        yield environment


@pytest.fixture
def task_queue() -> str:
    return f"test-{uuid.uuid4()}"
