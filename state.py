# state.py
from typing import TypedDict, List, Dict, Any, Annotated
import operator
from langchain_core.messages import BaseMessage

class AegisState(TypedDict):
    """
    Unified global state representing the operational memory of the AEGIS command center.
    Tracks dialogue, telemetry, spatial routing results, compiled wiki states, and 
    Human-in-the-Loop verification flags.
    """
    # 1. Dialogue Context
    messages: Annotated[List[BaseMessage], operator.add]
    
    # 2. Orchestration Controls
    current_mode: str  # "EVACUATION" or "RESCUE"
    next_agent: str    # Dynamic routing target (e.g., "planner", "intelligence", etc.)
    
    # 3. Telemetry Ingestion Databases
    unstructured_pings: List[Dict[str, Any]]      # Live incoming SOS text queue
    active_hazard_polygons: List[Dict[str, Any]]  # Geometries of hazard zones (e.g., floods)
    
    # 4. Compounding State Memory (Andrej Karpathy-style Wiki)
    wiki_filepath: str                   # Points to the local wiki folder structure (e.g., './wiki')
    people_nearby: List[Dict[str, Any]]  # Registry matching people, coordinates, and contact details
    
    # 5. Spatial Routing & Logistics Analytics
    proposed_routes: List[Dict[str, Any]]            # Chosen operational paths
    rescue_clusters: List[Dict[str, Any]]            # Groupings calculated via DBSCAN
    vehicle_routes: List[Dict[str, Any]]             # Logistics routing calculated via CVRP
    candidate_routes: List[Dict[str, Any]]           # Alternative paths calculated via K-Shortest Paths
    allocated_evacuation_flows: List[Dict[str, Any]]  # Density-balanced traffic distributions
    
    # 6. Human-In-The-Loop (HITL) Trust Protocols
    confidence_score: float  # AI-generated confidence index (Action requires > 0.90)
    human_approved: bool     # True/False verification flag from visual map dashboard
    feedback: str            # Human operator override notes and instruction corrections