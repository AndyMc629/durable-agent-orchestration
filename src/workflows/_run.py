# Run workflow(s)
import asyncio
import traceback
import uuid

from temporalio.client import Client, WorkflowFailureError

from src.config import AGENT_ORCH_TASK_QUEUE_NAME, TEMPORAL_SERVER_URL
from src.workflows.orchestration_workflow import OrchestrationInput, OrchestrationWorkflow


async def main() -> None:
    client: Client = await Client.connect(TEMPORAL_SERVER_URL)
    
    input = OrchestrationInput(
        target='solve the bank',
        budget_limit=500.0
    )
    id = str(uuid.uuid4())
    try:
        result = await client.execute_workflow(
            OrchestrationWorkflow.run,
            input,
            task_queue=AGENT_ORCH_TASK_QUEUE_NAME,  
            id=id
        )
        print(f"Executed, result {result}!")
    except WorkflowFailureError:
        print(f"Expected an exception: {traceback.format_exc()}")
        
if __name__=="__main__":
    asyncio.run(main())