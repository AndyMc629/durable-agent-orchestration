"""Unit tests for the tool activities (no Temporal server involved)."""

from __future__ import annotations

from temporalio.testing import ActivityEnvironment

from src.demos.approval.tools import lookup_order
from src.demos.weather.tools import fetch_forecast, geocode_city


async def test_geocode_known_city() -> None:
    coords = await ActivityEnvironment().run(geocode_city, "Glasgow")
    assert coords.city == "Glasgow"
    assert (coords.latitude, coords.longitude) == (55.86, -4.25)


async def test_geocode_unknown_city_is_deterministic() -> None:
    env = ActivityEnvironment()
    first = await env.run(geocode_city, "Nowhereville")
    second = await env.run(geocode_city, "Nowhereville")
    assert (first.latitude, first.longitude) == (second.latitude, second.longitude)
    assert -90 <= first.latitude <= 90
    assert -180 <= first.longitude <= 180


async def test_fetch_forecast_shape() -> None:
    forecast = await ActivityEnvironment().run(fetch_forecast, 55.86, -4.25)
    assert "C, wind" in forecast


async def test_lookup_order() -> None:
    order = await ActivityEnvironment().run(lookup_order, "A123")
    assert order.order_id == "A123"
    assert order.amount > 0
