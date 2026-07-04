"""Drive an ADK agent to completion from inside a Temporal workflow.

This is the deterministic heart of every demo: the ADK event loop runs *inside*
the workflow, while every LLM call (via ``TemporalModel``) and every tool call
(via ``activity_tool``) is executed as a Temporal Activity.
"""

from __future__ import annotations

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from google.adk.agents import Agent
    from google.adk.runners import InMemoryRunner
    from google.genai import types


async def run_agent(agent: Agent, prompt: str, *, user_id: str = "demo-user") -> str:
    """Run ``prompt`` through ``agent`` and return the final text response.

    The in-memory session lives in workflow state, so it is reconstructed
    deterministically on replay — the durable record of the conversation is
    the workflow's event history, not the session object.
    """
    runner = InMemoryRunner(agent=agent, app_name=agent.name)
    session = await runner.session_service.create_session(app_name=agent.name, user_id=user_id)
    message = types.Content(role="user", parts=[types.Part(text=prompt)])

    final_response = ""
    async for event in runner.run_async(
        user_id=user_id, session_id=session.id, new_message=message
    ):
        if event.is_final_response() and event.content and event.content.parts:
            text = event.content.parts[0].text
            if text:
                final_response = text.strip()
    return final_response
