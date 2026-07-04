"""Temporal client factory shared by the worker, the CLI and the scripts."""

from __future__ import annotations

from temporalio.client import Client
from temporalio.contrib.google_adk_agents import GoogleAdkPlugin

from src.config import Settings, get_settings


async def connect(settings: Settings | None = None) -> Client:
    """Connect to Temporal with the ADK plugin applied.

    The plugin installs the Pydantic payload converter (client side) and, when
    the same client is handed to a Worker, registers the built-in
    ``invoke_model`` activity and the sandbox passthroughs for ``google.adk``.
    """
    settings = settings or get_settings()
    return await Client.connect(
        settings.temporal_address,
        namespace=settings.temporal_namespace,
        plugins=[GoogleAdkPlugin()],
    )
