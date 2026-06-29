import asyncio

from temporalio.client import Client
from temporalio.worker import Worker

from src.activities.orchestration import OrchestrationActivities
from src.config import AGENT_ORCH_TASK_QUEUE_NAME
from src.workflows.orchestration_workflow import OrchestrationWorkflow
from src.config import TEMPORAL_SERVER_URL

async def main() -> None:
    client: Client = await Client.connect(TEMPORAL_SERVER_URL, namespace="default")
    # Run the worker
    activities = OrchestrationActivities()
    worker: Worker = Worker(
        client,
        task_queue=AGENT_ORCH_TASK_QUEUE_NAME,
        workflows=[OrchestrationWorkflow],
        activities=[
            activities.decompose_goals, 
            activities.assemble_context, 
            activities.plan, 
            activities.execute, 
            activities.review, 
            activities.output],
    )
    await worker.run()

if __name__ == "__main__":
    asyncio.run(main())