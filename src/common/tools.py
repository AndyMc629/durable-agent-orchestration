"""Wrap a Temporal activity as an ADK tool.

This is a corrected local copy of
``temporalio.contrib.google_adk_agents.workflow.activity_tool``. The shipped
version (temporalio 1.24.0) spreads bound arguments positionally into
``workflow.execute_activity(activity_def, *args, **options)``, which raises
``TypeError`` for any activity with more than one parameter — multi-argument
activities must be passed via the ``args=[...]`` keyword. See NOTES.md.
"""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any

from temporalio import workflow


def activity_tool(activity_def: Callable[..., Any], **options: Any) -> Callable[..., Any]:
    """Expose ``activity_def`` to ADK as a tool that runs as a Temporal Activity.

    ``options`` are passed to ``workflow.execute_activity`` (timeouts, retry
    policy, ...). The activity's signature and docstring are preserved so ADK
    can generate the tool schema.
    """
    signature = inspect.signature(activity_def)

    async def wrapper(*args: Any, **kwargs: Any) -> Any:
        bound = signature.bind(*args, **kwargs)
        bound.apply_defaults()
        return await workflow.execute_activity(
            activity_def, args=list(bound.arguments.values()), **options
        )

    wrapper.__name__ = activity_def.__name__
    wrapper.__doc__ = activity_def.__doc__
    # Real (non-string) annotations: ADK's schema builder cannot resolve
    # deferred annotations through a wrapper whose own __annotations__ differ.
    wrapper.__annotations__ = {
        name: param.annotation
        for name, param in signature.parameters.items()
        if param.annotation is not inspect.Parameter.empty
    }
    wrapper.__signature__ = signature  # type: ignore[attr-defined]
    return wrapper
