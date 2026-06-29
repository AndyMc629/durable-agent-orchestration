"""Shared pytest fixtures for the durable-agent-orchestration test suite.

These fixtures centralise the Temporal testing primitives so the individual
test modules stay focused on behaviour rather than boilerplate:

* ``env`` - a time-skipping ``WorkflowEnvironment``. Time-skipping fast-forwards
  workflow timers/sleeps, so tests are fast and deterministic and never touch a
  real Temporal server.
* ``task_queue`` - a unique task queue name per test, isolating concurrent workers.
* ``activities`` / ``activity_functions`` - the orchestration activities instance
  and the list of registerable activity callables (the same list the production
  worker uses).
* ``orchestration_input`` - a representative workflow input.

The project sets ``asyncio_mode = "auto"`` in pyproject.toml, so async tests and
fixtures do not need an explicit ``@pytest.mark.asyncio`` marker.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Callable

import pytest
import pytest_asyncio
from temporalio.testing import WorkflowEnvironment

from src.activities.orchestration import OrchestrationActivities
from src.workflows.orchestration_workflow import OrchestrationInput


@pytest_asyncio.fixture
async def env() -> AsyncIterator[WorkflowEnvironment]:
    """Yield a time-skipping Temporal test environment, cleaned up afterwards.

    Scoped per-test to keep the event loop scope aligned with pytest-asyncio's
    default function-scoped loop and to guarantee state isolation between tests.
    """
    async with await WorkflowEnvironment.start_time_skipping() as environment:
        yield environment


@pytest.fixture
def task_queue() -> str:
    """A unique task queue name so workers in different tests never collide."""
    return f"test-orchestration-{uuid.uuid4()}"


@pytest.fixture
def activities() -> OrchestrationActivities:
    """A fresh ``OrchestrationActivities`` instance per test."""
    return OrchestrationActivities()


@pytest.fixture
def activity_functions(activities: OrchestrationActivities) -> list[Callable]:
    """The activity callables to register on a worker.

    Kept in one place so tests register exactly the same set as
    ``src/workers/_run.py`` and a newly added activity only needs updating here.
    """
    return [
        activities.decompose_goals,
        activities.assemble_context,
        activities.plan,
        activities.execute,
        activities.review,
        activities.output,
    ]


@pytest.fixture
def orchestration_input() -> OrchestrationInput:
    """A representative workflow input used across the workflow tests."""
    return OrchestrationInput(target="solve the bank", budget_limit=500.0)
