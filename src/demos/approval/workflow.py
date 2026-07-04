"""Human-in-the-loop workflow: the agent pauses before its sensitive tool.

The agent loop runs as usual, but the ``issue_refund`` tool is a closure over
workflow state: when the model decides to call it, the workflow parks on
``workflow.wait_condition`` until an ``approve`` Signal arrives, then executes
the real activity. The pause is durable — the worker can restart while
waiting and the workflow resumes exactly where it was.
"""

from __future__ import annotations

from temporalio import workflow

from src.common.runner import run_agent
from src.demos.approval.agent import build_agent
from src.demos.approval.tools import TOOL_RETRY, TOOL_TIMEOUT, issue_refund

APPROVE_SIGNAL = "approve"


@workflow.defn
class ApprovalWorkflow:
    def __init__(self) -> None:
        self._approved = False
        self._pending_action: str | None = None

    @workflow.signal(name=APPROVE_SIGNAL)
    def approve(self) -> None:
        self._approved = True

    @workflow.query
    def pending_approval(self) -> str | None:
        """The action awaiting approval, or None if not paused."""
        return self._pending_action

    @workflow.run
    async def run(self, prompt: str) -> str:
        async def issue_refund_gated(order_id: str, amount: float) -> str:
            """Issue a refund for an order. Requires human approval first."""
            self._pending_action = f"issue_refund(order_id={order_id!r}, amount={amount})"
            workflow.logger.info("Awaiting approval for: %s", self._pending_action)
            await workflow.wait_condition(lambda: self._approved)
            self._pending_action = None
            result: str = await workflow.execute_activity(
                issue_refund,
                args=[order_id, amount],
                start_to_close_timeout=TOOL_TIMEOUT,
                retry_policy=TOOL_RETRY,
            )
            return result

        return await run_agent(build_agent(issue_refund_gated), prompt)
