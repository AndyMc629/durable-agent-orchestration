"""Client-side helpers for the approval demo."""

from __future__ import annotations

import uuid

from temporalio.client import Client, WorkflowHandle

from src.config import get_settings
from src.demos.approval.workflow import APPROVE_SIGNAL, ApprovalWorkflow


async def start(client: Client, prompt: str) -> WorkflowHandle[ApprovalWorkflow, str]:
    return await client.start_workflow(
        ApprovalWorkflow.run,
        prompt,
        id=f"approval-{uuid.uuid4().hex[:8]}",
        task_queue=get_settings().task_queue,
    )


async def approve(client: Client, workflow_id: str) -> None:
    """Send the approval Signal to a paused approval workflow."""
    await client.get_workflow_handle(workflow_id).signal(APPROVE_SIGNAL)
