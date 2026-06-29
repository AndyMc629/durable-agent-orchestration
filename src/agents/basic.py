import uuid
import asyncio 

from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm
from google.adk.runners import InMemoryRunner, Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from src.config import APP_NAME, USER_ID

SESSION_ID = str(uuid.uuid4())

agent_claude_basic = LlmAgent(
    model=LiteLlm(model="anthropic/claude-sonnet-4-6"),
    name="basic_claude_agent",
    instruction=" You are basic assistant, just try your best ...",
)

runner = InMemoryRunner(
    agent=agent_claude_basic,
    app_name=APP_NAME
)
# session_service = InMemorySessionService()
# session = asyncio.run(session_service.create_session(
#     app_name=APP_NAME,
#     user_id=USER_ID,
#     session_id=SESSION_ID,
#     ))
# runner = Runner(
#     agent=agent_claude_basic,
#     app_name=APP_NAME,
#     session_service=session_service
# )

# def call_agent(query: str) -> None:
#     content=types.Content(
#         role='user', 
#         parts=[types.Part(text=query)]
#         )
#     events=runner.run(
#         user_id=USER_ID,
#         session_id=SESSION_ID,
#         new_message=content
#         )
#     for event in events:
#         if event.is_final_response() and event.content:
#             final_answer = event.content.parts[0].text.strip()
#             print(f"Final answer: {final_answer}")

async def call_agent(query: str) -> str:
    result = await runner.run_debug(query)
    return result
    
    
if __name__=="__main__":
    #call_agent("Who are you and how can you help me? keep it short ...")
    asyncio.run(call_agent("who are you?"))