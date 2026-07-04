"""The single place where the LLM provider is resolved.

``TemporalModel`` only accepts a model *string* (see NOTES.md). Durability is
preserved for every provider because the string is resolved inside the
integration's built-in ``invoke_model`` Temporal Activity via ADK's
``LLMRegistry`` — whose default table already routes ``anthropic/*`` strings
to ADK's ``LiteLlm`` wrapper. No adapter is required.

No other module may branch on the provider.
"""

from __future__ import annotations

from datetime import timedelta

from temporalio.common import RetryPolicy
from temporalio.contrib.google_adk_agents import TemporalModel
from temporalio.workflow import ActivityConfig

from src.config import get_settings


def build_model() -> TemporalModel:
    """Build the workflow-side model handle for the configured provider.

    Every ``generate_content`` call on this model runs as its own Temporal
    Activity (``invoke_model``), so it is retried on failure and never
    re-executed on replay after a worker crash.
    """
    settings = get_settings()
    return TemporalModel(
        settings.model_name,
        activity_config=ActivityConfig(
            start_to_close_timeout=timedelta(minutes=2),
            retry_policy=RetryPolicy(
                initial_interval=timedelta(seconds=2),
                maximum_attempts=5,
            ),
            summary=f"LLM call ({settings.model_name})",
        ),
    )
