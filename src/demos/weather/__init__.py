from src.demos.registry import Demo
from src.demos.weather.client import start
from src.demos.weather.tools import ACTIVITIES
from src.demos.weather.workflow import WeatherWorkflow

DEMO = Demo(
    name="weather",
    workflow=WeatherWorkflow,
    activities=ACTIVITIES,
    start=start,
    description="Durable agent loop: LLM + tool calls as Activities; survives worker crashes.",
)
