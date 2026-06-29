"""Tests for :mod:`src.workflows.orchestration_workflow`.

The end-to-end tests follow the canonical Temporal Python pattern: spin up a
time-skipping ``WorkflowEnvironment``, run a ``Worker`` over the workflow and its
activities, then drive it through ``client.execute_workflow``. The plain
dataclass tests cover the input/state/result value objects without any Temporal
machinery.
"""

from __future__ import annotations

import uuid

from temporalio import activity
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker

from src.workflows.orchestration_workflow import (
    OrchestrationInput,
    OrchestrationWorkflow,
    WorkflowResult,
    WorkflowState,
)


# --------------------------------------------------------------------------- #
# Dataclass / value-object tests (no Temporal runtime needed)
# --------------------------------------------------------------------------- #
class TestOrchestrationInput:
    def test_defaults(self) -> None:
        input = OrchestrationInput(target="ship it")

        assert input.target == "ship it"
        assert input.budget_limit == 500.0
        assert input.autonomy_mode == "HITL"

    def test_overrides(self) -> None:
        input = OrchestrationInput(
            target="ship it", budget_limit=42.0, autonomy_mode="AUTONOMOUS"
        )

        assert input.budget_limit == 42.0
        assert input.autonomy_mode == "AUTONOMOUS"


class TestWorkflowStateAndResult:
    def test_workflow_state_defaults(self) -> None:
        state = WorkflowState()

        assert state.execution_history == []
        assert state.cumulative_cost == 0.0
        assert state.recovery_markers == []

    def test_workflow_state_collections_are_independent(self) -> None:
        # Guards against a mutable-default-argument regression.
        first, second = WorkflowState(), WorkflowState()
        first.execution_history.append("step-1")

        assert second.execution_history == []

    def test_workflow_result_default(self) -> None:
        assert WorkflowResult().output == []


# --------------------------------------------------------------------------- #
# End-to-end workflow execution against the time-skipping test server
# --------------------------------------------------------------------------- #
class TestOrchestrationWorkflow:
    async def test_run_returns_result(
        self,
        env: WorkflowEnvironment,
        task_queue: str,
        activity_functions: list,
        orchestration_input: OrchestrationInput,
    ) -> None:
        async with Worker(
            env.client,
            task_queue=task_queue,
            workflows=[OrchestrationWorkflow],
            activities=activity_functions,
        ):
            result: WorkflowResult = await env.client.execute_workflow(
                OrchestrationWorkflow.run,
                orchestration_input,
                id=str(uuid.uuid4()),
                task_queue=task_queue,
            )

        assert isinstance(result, WorkflowResult)
        assert result.output == [{"output": ""}]

    async def test_run_with_mocked_activities(
        self,
        env: WorkflowEnvironment,
        task_queue: str,
        orchestration_input: OrchestrationInput,
    ) -> None:
        """Template for asserting workflow/activity interactions.

        Activities are mocked by registering a function with the *same* activity
        name as the real one. The workflow does not call activities yet, so this
        currently just proves the wiring; once ``OrchestrationWorkflow.run``
        invokes ``decompose_goals`` you can assert ``calls`` is populated.
        """
        calls: list[str] = []

        @activity.defn(name="decompose_goals")
        async def decompose_goals_mock(target: str) -> list[str]:
            calls.append(target)
            return ["mocked-sub-goal"]

        async with Worker(
            env.client,
            task_queue=task_queue,
            workflows=[OrchestrationWorkflow],
            activities=[decompose_goals_mock],
        ):
            result: WorkflowResult = await env.client.execute_workflow(
                OrchestrationWorkflow.run,
                orchestration_input,
                id=str(uuid.uuid4()),
                task_queue=task_queue,
            )

        assert isinstance(result, WorkflowResult)
        # TODO: once the workflow decomposes goals, assert: calls == [orchestration_input.target]
