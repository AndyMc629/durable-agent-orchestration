"""Shared fixtures for the offline test suite."""

from __future__ import annotations

import pytest

import src.demos.approval.tools as approval_tools
import src.demos.weather.tools as weather_tools


@pytest.fixture(autouse=True)
def fast_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove the deliberate crash-window sleeps so tests are fast."""
    monkeypatch.setattr(weather_tools, "TOOL_DELAY_SECONDS", 0.0)
    monkeypatch.setattr(approval_tools, "TOOL_DELAY_SECONDS", 0.0)
