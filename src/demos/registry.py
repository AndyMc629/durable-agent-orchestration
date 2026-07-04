"""The demo contract: what a demo package must expose to be runnable.

Each package under ``src/demos/`` defines a module-level ``DEMO: Demo`` in its
``__init__.py``. Discovery in ``src/demos/__init__.py`` picks it up
automatically — the worker and the CLI never need editing for a new demo.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from temporalio.client import Client, WorkflowHandle

StartFn = Callable[[Client, str], Any]


@dataclass(frozen=True)
class Demo:
    """Everything the worker and CLI need to know about one demo."""

    name: str
    workflow: type
    activities: Sequence[Callable[..., Any]]
    start: Callable[[Client, str], Any]
    description: str = ""

    async def start_workflow(self, client: Client, prompt: str) -> WorkflowHandle[Any, str]:
        handle: WorkflowHandle[Any, str] = await self.start(client, prompt)
        return handle
