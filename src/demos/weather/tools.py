"""Weather tools: plain Temporal activities plus their ADK tool wrappers.

Each tool sleeps for ``TOOL_DELAY_SECONDS`` to open a window in which the
worker can be hard-killed mid-activity (see scripts/crash_and_resume.py).
The data is synthetic so the demo is reliable and needs no weather API.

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

# Deliberate latency so a crash window exists; tests patch this to ~0.
TOOL_DELAY_SECONDS = 5.0

_CITIES: dict[str, tuple[float, float]] = {
    "glasgow": (55.86, -4.25),
    "london": (51.51, -0.13),
    "edinburgh": (55.95, -3.19),
    "new york": (40.71, -74.01),
    "tokyo": (35.68, 139.69),
}

_CONDITIONS = ["heavy drizzle", "light rain", "low cloud", "occasional sun", "clear skies"]


class Coordinates(BaseModel):
    city: str
    latitude: float
    longitude: float


@activity.defn
async def geocode_city(city: str) -> Coordinates:
    """Resolve a city name to latitude/longitude coordinates."""
    logger.info("Geocoding %s (sleeping %ss to open a crash window)", city, TOOL_DELAY_SECONDS)
    await asyncio.sleep(TOOL_DELAY_SECONDS)
    key = city.strip().lower()
    if key in _CITIES:
        lat, lon = _CITIES[key]
    else:
        # Deterministic pseudo-coordinates for unknown cities.
        lat = (hash(key) % 18000) / 100 - 90
        lon = (hash(key[::-1]) % 36000) / 100 - 180
    return Coordinates(city=city, latitude=lat, longitude=lon)


@activity.defn
async def fetch_forecast(latitude: float, longitude: float) -> str:
    """Fetch the current weather forecast for the given coordinates."""
    logger.info(
        "Fetching forecast for (%s, %s) (sleeping %ss)", latitude, longitude, TOOL_DELAY_SECONDS
    )
    await asyncio.sleep(TOOL_DELAY_SECONDS)
    condition = _CONDITIONS[int(abs(latitude * 100)) % len(_CONDITIONS)]
    temperature = round(8 + (abs(longitude) % 15), 1)
    return f"{condition}, {temperature}C, wind 20 km/h"


# Registered on the worker (via the demo registry).
ACTIVITIES: list[Callable[..., Any]] = [geocode_city, fetch_forecast]

_TOOL_OPTIONS = {
    "start_to_close_timeout": timedelta(seconds=30),
    "retry_policy": RetryPolicy(initial_interval=timedelta(seconds=1), maximum_attempts=3),
}

# Given to the ADK Agent: each call becomes a durable Temporal Activity.
TOOLS = [
    activity_tool(geocode_city, **_TOOL_OPTIONS),
    activity_tool(fetch_forecast, **_TOOL_OPTIONS),
]
