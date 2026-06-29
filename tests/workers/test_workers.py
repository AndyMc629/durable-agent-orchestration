"""Tests for the orchestration activities and worker wiring.

Two layers are covered:

* The activities in :mod:`src.activities.orchestration` are exercised directly
  with ``ActivityEnvironment``, which runs an activity function in isolation
  (with a mocked activity context) without needing a workflow or server.
* The worker assembled in :mod:`src.workers._run` is smoke-tested against the
  time-skipping ``WorkflowEnvironment`` to prove it constructs, registers the
  expected task queue, and starts/stops cleanly.
"""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from pytest_mock import MockerFixture
from temporalio.testing import ActivityEnvironment, WorkflowEnvironment
from temporalio.worker import Worker

from src import config
from src.activities.orchestration import OrchestrationActivities
from src.workers import _run
from src.workflows.orchestration_workflow import OrchestrationWorkflow


# --------------------------------------------------------------------------- #
# Activity unit tests (ActivityEnvironment - no workflow/server required)
# --------------------------------------------------------------------------- #
class TestOrchestrationActivities:
    @pytest.mark.parametrize(
        ("method_name", "args", "expected"),
        [
            ("decompose_goals", ("build a thing",), [""]),
            ("assemble_context", ("a query",), [{"context": ""}]),
            ("plan", (["goal"], [{"context": ""}]), [{"plan": ""}]),
            ("execute", ([{"plan": ""}],), {"result": ""}),
            ("review", ({"result": ""},), {"review": ""}),
            ("output", ({"review": ""},), [{"final_output": ""}]),
        ],
    )
    async def test_activity_returns_expected_shape(
        self,
        activities: OrchestrationActivities,
        method_name: str,
        args: tuple,
        expected: object,
    ) -> None:
        activity_fn = getattr(activities, method_name)

        result = await ActivityEnvironment().run(activity_fn, *args)

        assert result == expected


# --------------------------------------------------------------------------- #
# Worker wiring / lifecycle
# --------------------------------------------------------------------------- #
class TestOrchestrationWorker:
    def _build_worker(
        self,
        env: WorkflowEnvironment,
        task_queue: str,
        activity_functions: list,
    ) -> Worker:
        return Worker(
            env.client,
            task_queue=task_queue,
            workflows=[OrchestrationWorkflow],
            activities=activity_functions,
        )

    async def test_worker_registers_task_queue(
        self,
        env: WorkflowEnvironment,
        task_queue: str,
        activity_functions: list,
    ) -> None:
        worker = self._build_worker(env, task_queue, activity_functions)

        assert worker.task_queue == task_queue
        assert worker.is_shutdown is False

    async def test_worker_starts_and_shuts_down_cleanly(
        self,
        env: WorkflowEnvironment,
        task_queue: str,
        activity_functions: list,
    ) -> None:
        worker = self._build_worker(env, task_queue, activity_functions)

        # Entering/exiting the context manager runs then gracefully shuts down
        # the worker's polling loop.
        async with worker:
            assert worker.is_shutdown is False

        assert worker.is_shutdown is True

    def test_worker_requires_at_least_one_activity_or_workflow(
        self,
        env: WorkflowEnvironment,
        task_queue: str,
    ) -> None:
        # A misconfigured worker (nothing registered) should fail fast.
        with pytest.raises(ValueError):
            Worker(env.client, task_queue=task_queue)


# --------------------------------------------------------------------------- #
# Worker entrypoint (src.workers._run.main) - Temporal client/worker mocked out
# --------------------------------------------------------------------------- #
class TestRunWorkerMain:
    async def test_main_connects_and_runs_worker(self, mocker: MockerFixture) -> None:
        fake_client = mocker.sentinel.client
        connect = mocker.patch.object(
            _run.Client, "connect", new=AsyncMock(return_value=fake_client)
        )
        worker_cls = mocker.patch.object(_run, "Worker")
        worker_cls.return_value.run = AsyncMock()

        await _run.main()

        connect.assert_awaited_once_with(config.TEMPORAL_SERVER_URL, namespace="default")

        _, kwargs = worker_cls.call_args
        assert worker_cls.call_args.args[0] is fake_client
        assert kwargs["task_queue"] == config.AGENT_ORCH_TASK_QUEUE_NAME
        assert kwargs["workflows"] == [OrchestrationWorkflow]
        assert len(kwargs["activities"]) == 6
        worker_cls.return_value.run.assert_awaited_once()


# --------------------------------------------------------------------------- #
# Configuration constants
# --------------------------------------------------------------------------- #
class TestConfig:
    def test_constants(self) -> None:
        assert config.AGENT_ORCH_TASK_QUEUE_NAME == "durable_agent_orchestration"
        assert config.TEMPORAL_SERVER_URL == "localhost:7233"
        assert config.SIMULATION_TIMEOUT.total_seconds() == 3600
