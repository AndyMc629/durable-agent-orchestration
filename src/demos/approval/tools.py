"""Refund tools for the human-in-the-loop demo.

``lookup_order`` is an ordinary durable tool. ``issue_refund`` is *sensitive*:
its activity is defined here, but the workflow gates it behind an approval
Signal before executing it (see workflow.py).

NOTE: no ``from __future__ import annotations`` here — ADK's tool-schema
builder cannot resolve string annotations through the ``activity_tool``
wrapper (KeyError on the first parameter name).
"""

import asyncio
import logging
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from pydantic import BaseModel
from temporalio import activity
from temporalio.common import RetryPolicy

from src.common.tools import activity_tool

logger = logging.getLogger(__name__)

TOOL_DELAY_SECONDS = 5.0


class Order(BaseModel):
    order_id: str
    customer: str
    amount: float
    status: str


@activity.defn
async def lookup_order(order_id: str) -> Order:
    """Look up an order by its id and return its details."""
    logger.info("Looking up order %s", order_id)
    await asyncio.sleep(TOOL_DELAY_SECONDS)
    # Synthetic but deterministic order data.
    amount = round(20 + (sum(ord(c) for c in order_id) % 200), 2)
    return Order(order_id=order_id, customer="A. Customer", amount=amount, status="delivered")


@activity.defn
async def issue_refund(order_id: str, amount: float) -> str:
    """Issue a refund for an order. Sensitive: only runs after human approval."""
    logger.info("Issuing refund of %.2f for order %s", amount, order_id)
    await asyncio.sleep(TOOL_DELAY_SECONDS)
    return f"Refund of {amount:.2f} issued for order {order_id}."


ACTIVITIES: list[Callable[..., Any]] = [lookup_order, issue_refund]

TOOL_TIMEOUT = timedelta(seconds=30)
TOOL_RETRY = RetryPolicy(initial_interval=timedelta(seconds=1), maximum_attempts=3)

# Only the non-sensitive tool gets a plain wrapper; the workflow builds the
# gated issue_refund tool itself so it can block on the approval Signal.
LOOKUP_TOOL = activity_tool(
    lookup_order, start_to_close_timeout=TOOL_TIMEOUT, retry_policy=TOOL_RETRY
)
