from src.demos.approval.client import start
from src.demos.approval.tools import ACTIVITIES
from src.demos.approval.workflow import ApprovalWorkflow
from src.demos.registry import Demo

DEMO = Demo(
    name="approval",
    workflow=ApprovalWorkflow,
    activities=ACTIVITIES,
    start=start,
    description="Human-in-the-loop: pauses on a Signal before the sensitive refund tool.",
)
