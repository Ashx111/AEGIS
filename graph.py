# graph.py

from langgraph.graph import StateGraph, END, START
from state import AegisState
from agents import (
    planner_agent,
    intelligence_agent,
    gis_agent,
    logistics_agent,
    visualization_agent
)

# Initialize the StateGraph
workflow = StateGraph(AegisState)

# 1. Register operational nodes
workflow.add_node("planner", planner_agent)
workflow.add_node("intelligence", intelligence_agent)
workflow.add_node("gis", gis_agent)
workflow.add_node("logistics", logistics_agent)
workflow.add_node("visualization", visualization_agent)

# 2. Dynamic Router based on system state
def routing_router(state: AegisState) -> str:
    """
    Evaluates the 'next_agent' flag in the shared state to determine the transition.
    """
    next_node = state.get("next_agent", "planner")
    # If the LLM returned "END" as a string, return the actual END constant ("__end__")
    if next_node == "END" or not next_node:
        return END  
    return next_node

# 3. Define control connections
workflow.add_edge(START, "planner")

# Add conditional routing edges out of the Planner
workflow.add_conditional_edges(
    "planner",
    routing_router,
    {
        "intelligence": "intelligence",
        "gis": "gis",
        "logistics": "logistics",
        "visualization": "visualization",
        END: END  # <-- FIXED: Using the constant END ("__end__") as both key and value
    }
)

# Connect task execution agents back to the Planner for cyclic negotiation
workflow.add_edge("intelligence", "planner")
workflow.add_edge("gis", "planner")
workflow.add_edge("logistics", "planner")
workflow.add_edge("visualization", "planner")

# Compile the workflow
aegis_command_center = workflow.compile()