"""The refund ADK agent for the human-in-the-loop demo."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from google.adk.agents import Agent

    from src.common.model import build_model
    from src.demos.approval.tools import LOOKUP_TOOL

INSTRUCTION = (
    "You are a customer-service refund assistant. To process a refund request "
    "you MUST first call lookup_order to fetch the order, then call "
    "issue_refund with the order id and the order amount. Report the outcome "
    "concisely in one or two sentences."
)


def build_agent(issue_refund_tool: Callable[..., Any]) -> Agent:
    """Build the agent; the sensitive tool is injected by the workflow."""
    return Agent(
        name="refund_agent",
        model=build_model(),
        instruction=INSTRUCTION,
        tools=[LOOKUP_TOOL, issue_refund_tool],
    )
