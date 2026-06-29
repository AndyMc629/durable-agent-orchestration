from __future__ import annotations
from typing import Any
import asyncio

from temporalio import activity


                    
class OrchestrationActivities:
    def __init__(self):
        self.state = None
    
    @activity.defn
    async def decompose_goals(target: str) -> list[str]:
        return [""]
    
    @activity.defn
    async def assemble_context(query: str) -> list[dict[str, Any]]:
        return [{"context":""}]
    
    @activity.defn
    async def plan(goals: list[str], context: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [{"plan":""}]
    
    @activity.defn
    async def execute(plan: list[dict[str, Any]]) -> dict[str, Any]:
        return {"result": ""}

    @activity.defn
    async def review(result: dict[str, Any]) -> dict[str, Any]:
        return {"review": ""}
    
    @activity.defn
    async def output(review: dict[str, Any]) -> list[dict[str, Any]]:
        return [{"final_output": ""}]
            
# class OrchestrationActivities:
#     def __init__(self):
#         pass
    
#     @activity.defn
#     async def decompose_goals(target: str) -> list[str]:
#         """Take an inital target statement and break into a set of sub-goals
        
#         TODO: this should call a planner agent.
        
#         Returns:
#             list[str]: list of goals
#         """
#         return [f"sub_goals_from_{target}"]
        
#     @activity.defn
#     async def assemble_context(query: str) -> list[dict[str, Any]]:
#         """Retrieve relevant context from memory or other sources
        
#         TODO: this should call retrieval agent.

#         Args:
#             query (str): initial query
#         Returns:
#             dict[str, any]: formatted context
#         """
#         return [{"description": "", "context": "", "metadata": ""}]
    
#     @activity.defn
#     async def plan(goals: list[str], context: list[dict[str, Any]]) -> list[dict[str, Any]]:
#         """
#         Takes goals and context and creates an execution plan
#         Args:
#             goals (list[str]): _description_
#             context (list[dict[str, Any]]): _description_

#         Returns:
#             list[dict[srt, Any]]: _description_
#         """
#         return [{"step_description": "", "execution_config": {}}]
    
#     @activity.defn
#     async