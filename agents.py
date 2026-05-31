# agents.py
import os
import json
from typing import Dict, Any, List, Annotated, Literal
from langchain_openai import ChatOpenAI
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from state import AegisState
from pydantic import BaseModel, Field
from dotenv import load_dotenv
import db
import gis_engine
import logistics_engine

load_dotenv()

llm = ChatOpenAI(
    model="qwen/qwen3-32b",
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1",
    temperature=0.1
)

# ==========================================================
# PYDANTIC STRUCTURED OUTPUT SCHEMAS
# ==========================================================

class PlannerDecision(BaseModel):
    """Schema forcing the Planner to return strict operational delegation rules."""
    intent: str = Field(
        description="Classification of the operational command (e.g., 'ingest_pings', 'route_validation', 'dispatch')"
    )
    next_agent: Literal['intelligence', 'gis', 'logistics', 'visualization', 'END'] = Field(
        description=(
            "Select 'intelligence' if raw pings need processing into the Wiki. "
            "Select 'gis' if spatial overlays and clusters need to be calculated. "
            "Select 'logistics' if route dispatches or vehicle loads need processing. "
            "Select 'visualization' to push the completed routes to the UI. "
            "Select 'END' only when all operational stages are fully completed."
        )
    )
    reasoning: str = Field(
        description="A short explanation of why this agent is selected next."
    )
    confidence_score: float = Field(
        description="Confidence estimation between 0.0 (unreliable) and 1.0 (highly validated)."
    )

class IntelligenceCompilation(BaseModel):
    """Schema forcing the Intelligence Agent to compile unstructured pings strictly."""
    people_markdown: str = Field(
        description="Markdown structure containing a directory of tracked citizens, their phone numbers, locations, and SMS alerts."
    )
    hazard_markdown: str = Field(
        description="Markdown list summarizing the coordinates and levels of detected hazard zones."
    )


# ==========================================================
# 1. PLANNER AGENT (P) - Structurally Forced Execution
# ==========================================================
def planner_agent(state: AegisState) -> Dict[str, Any]:
    print("\n--- [PLANNER AGENT] Triggered ---")
    
    # Check what data is currently loaded in state to guide decision routing
    has_pings = len(state.get("unstructured_pings", [])) > 0
    wiki_compiled = os.path.exists("./wiki/people.md")
    clusters_computed = len(state.get("rescue_clusters", [])) > 0
    routes_computed = len(state.get("vehicle_routes", [])) > 0

    system_prompt = (
        "You are the Commander (Planner Agent) of Project AEGIS.\n"
        "Your task is to review the current situational awareness and delegate the next step.\n\n"
        f"CURRENT SITUATION METRICS:\n"
        f"- Ingested raw pings awaiting compilation: {has_pings}\n"
        f"- Disaster Wiki compiled on disk: {wiki_compiled}\n"
        f"- Active GIS spatial clusters calculated: {clusters_computed}\n"
        f"- Logistics vehicle paths calculated: {routes_computed}\n\n"
        "Follow these structural operational guidelines:\n"
        "1. If raw pings are present but the Wiki is not compiled yet, your NEXT_AGENT MUST be 'intelligence'.\n"
        "2. If the Wiki is compiled but GIS clusters are not calculated, your NEXT_AGENT MUST be 'gis'.\n"
        "3. If clusters exist but vehicle routes are not calculated, your NEXT_AGENT MUST be 'logistics'.\n"
        "4. If vehicle routes are calculated, your NEXT_AGENT MUST be 'visualization'.\n"
        "5. If everything is complete, select 'END'."
    )
    
    messages = [SystemMessage(content=system_prompt)] + state["messages"]
    
    # Native structured binding
    structured_planner = llm.with_structured_output(PlannerDecision, method="function_calling")
    
    try:
        decision = structured_planner.invoke(messages)
        next_agent = decision.next_agent
        confidence_score = decision.confidence_score
        intent = decision.intent
        reasoning = decision.reasoning
    except Exception as e:
        print(f"Structured Parsing failed: {e}. Falling back to dynamic safety routing.")
        # State-aware deterministic fallback routing
        if has_pings and not wiki_compiled:
            next_agent = "intelligence"
        elif wiki_compiled and not clusters_computed:
            next_agent = "gis"
        elif clusters_computed and not routes_computed:
            next_agent = "logistics"
        elif routes_computed:
            next_agent = "visualization"
        else:
            next_agent = "END"
        confidence_score = 0.5
        intent = "dynamic_fallback"
        reasoning = f"Encountered runtime parsing error. Dynamic fallback routed to {next_agent}."

    print(f"Decision: Routing to -> '{next_agent}' | Intent: '{intent}'")
    print(f"Reasoning: {reasoning}")
    
    return {
        "messages": [AIMessage(content=f"Planner: Delegating to {next_agent}. Intent: {intent}. Reasoning: {reasoning}")],
        "next_agent": next_agent,
        "confidence_score": confidence_score
    }


# ==========================================================
# 2. INTELLIGENCE AGENT (I) - Structurally Forced Wiki Compiler
# ==========================================================
def intelligence_agent(state: AegisState) -> Dict[str, Any]:
    print("\n--- [INTELLIGENCE AGENT - KARPATHY WIKI COMPILER] Triggered ---")
    
    wiki_dir = state.get("wiki_filepath", "./wiki")
    os.makedirs(wiki_dir, exist_ok=True)
    
    raw_pings = state.get("unstructured_pings", [])
    
    # Ingest into SQLite for fast operational queries
    import db
    if raw_pings:
        db.insert_pings(raw_pings)
        print(f"-> SQLite: Ingested {len(raw_pings)} raw SOS pings into database.")
    
    system_prompt = (
        "You are the Intelligence Agent running Karpathy's LLM Wiki Compilation Engine.\n"
        "Your role is to read raw incoming hazard data and translate it into strict Markdown "
        "entity files inside our Obsidian database directory.\n\n"
        "Parse coordinates, names, and status information. For each person, construct "
        "a customized SMS notifications string that maps out their evacuation instructions."
    )
    
    ping_payload = f"Raw Unstructured Pings to Ingest: {json.dumps(raw_pings)}"
    
    # Native structured binding
    structured_intelligence = llm.with_structured_output(IntelligenceCompilation, method="function_calling")
    
    try:
        compiled = structured_intelligence.invoke([
            SystemMessage(content=system_prompt), 
            HumanMessage(content=ping_payload)
        ])
        people_md = compiled.people_markdown
        hazard_md = compiled.hazard_markdown
    except Exception as e:
        print(f"Intelligence structured invocation failed: {e}. Running raw string fallback.")
        people_md = "### Operational Ingestion Notes\nIngested raw stream."
        hazard_md = "### Hazard Warnings\nOuter levee breach warning."
        
    # Programmatically compile the complete pings database to ensure 100% data integrity
    db_pings = db.get_all_pings()
    table_people = "\n\n### Compiled SOS Distress Registry\n\n"
    table_people += "| Ping ID | Priority | Medical Needs | Coordinates | Status | Distress Message |\n"
    table_people += "| --- | --- | --- | --- | --- | --- |\n"
    for p in db_pings:
        table_people += f"| {p['id']} | {p['priority'].upper()} | {p.get('medical_needs', 'none')} | {p['latitude']:.4f}, {p['longitude']:.4f} | {p['status']} | {p['text']} |\n"
        
    people_md = people_md + table_people

    # Programmatically compile hazard zones
    table_hazard = "\n\n### Monitored Hazard Sectors\n\n"
    table_hazard += "| Sector ID | Center Coordinate | Danger Level | Status |\n"
    table_hazard += "| --- | --- | --- | --- |\n"
    table_hazard += f"| Inner Hazard Circle | {state.get('center_coords', (29.9511, -90.0715))} | CRITICAL (Flooded) | ACTIVE |\n"
    for hz in state.get("active_hazard_polygons", []):
        table_hazard += f"| {hz['id']} | Polygon | HIGH | ACTIVE |\n"
        
    hazard_md = hazard_md + table_hazard
    
    # Write to Disk
    people_file = os.path.join(wiki_dir, "people.md")
    hazard_file = os.path.join(wiki_dir, "hazards.md")
    changelog_file = os.path.join(wiki_dir, "changelog.md")
    
    with open(people_file, "w") as f:
        f.write("# [[People Tracker]]\n\n" + people_md)
        
    with open(hazard_file, "w") as f:
        f.write("# [[Hazard Zones]]\n\n" + hazard_md)
        
    with open(changelog_file, "a") as f:
        f.write(f"\n- **Ingestion Log**: Ingested {len(raw_pings)} raw SOS pings into [[People Tracker]] and [[Hazard Zones]].")
        
    print(f"-> Successfully compiled and updated Wiki folder: {wiki_dir}/")
    
    return {
        "messages": [AIMessage(content="Intelligence: Parse completed. Disaster Wiki has been dynamically synchronized.")],
        "next_agent": "planner"
    }


# ==========================================================
# 3. GIS AGENT (G) - Deterministic Execution
# ==========================================================
def gis_agent(state: AegisState) -> Dict[str, Any]:
    print("\n--- [GIS AGENT] Triggered ---")
    
    # 1. Fetch active pings from SQLite DB, fallback to state
    active_pings = db.get_all_pings()
    if not active_pings:
        active_pings = state.get("unstructured_pings", [])
        
    # 2. Get active flood polygons
    hazards = state.get("active_hazard_polygons", [])
    
    # 3. Read zone radius and center settings from state
    hazard_radius = state.get("hazard_radius", 800.0)
    infected_radius = state.get("infected_radius", 2000.0)
    center = state.get("center_coords", (29.9511, -90.0715))
    
    # 4. Load street graph and camps (New Orleans)
    city_name = "New Orleans, Louisiana, USA"
    G = gis_engine.load_or_download_graph(city_name=city_name, center=center)
    camps = gis_engine.get_relief_camps(G=G, city_name=city_name)
    db.insert_camps(camps) # Sync camps to SQLite
    
    # 5. Calculate capacity-constrained routing (filtered by Infected Zone, blocked by Hazard Zone)
    routes, analytics = gis_engine.calculate_evacuation_routes(
        pings=active_pings,
        active_hazard_polygons=hazards,
        camps=camps,
        city_name=city_name,
        center=center,
        hazard_radius=hazard_radius,
        infected_radius=infected_radius
    )
    
    # 6. Mark out-of-bounds pings as ignored in SQLite, reset active ones
    filtered_pings = analytics.get("filtered_pings", active_pings)
    filtered_ids = {p["id"] for p in filtered_pings}
    conn = db.get_connection()
    cursor = conn.cursor()
    for ping in active_pings:
        if ping["id"] not in filtered_ids:
            cursor.execute("UPDATE pings SET status = 'ignored' WHERE id = ?", (ping["id"],))
        else:
            cursor.execute("UPDATE pings SET status = 'routed' WHERE id = ?", (ping["id"],))
    conn.commit()
    conn.close()
    
    # 7. Predict silent zones (offline victims)
    silent_zones = gis_engine.calculate_silent_zones(
        pings=filtered_pings,
        active_hazard_polygons=hazards,
        city_name=city_name,
        center=center,
        hazard_radius=hazard_radius,
        infected_radius=infected_radius
    )
    
    # 7.5. Calculate active pings rescue clusters via DBSCAN (shifted from Logistics)
    clusters = logistics_engine.cluster_pings_dbscan(filtered_pings, eps_meters=150.0)
    
    # 8. Write routing summary to LLM Wiki (Karpathy-style Obsidian vault)
    wiki_dir = state.get("wiki_filepath", "./wiki")
    routing_file = os.path.join(wiki_dir, "routing.md")
    os.makedirs(wiki_dir, exist_ok=True)
    
    with open(routing_file, "w") as f:
        f.write("# [[Evacuation Routing Directory]]\n\n")
        f.write(f"- **Total Citizens Inside Zone**: {len(filtered_pings)}\n")
        f.write(f"- **Total Citizens Routed**: {analytics['total_evacuated']}\n")
        f.write(f"- **Chokepoints Identified**: {len(analytics['chokepoints'])}\n")
        f.write(f"- **Silent Zones Discovered**: {len(silent_zones)}\n\n")
        f.write("## Safe Evacuation Paths\n")
        for r in routes:
            f.write(f"- **Victim {r['ping_id']}** -> Camp: *{r['camp_name']}* | Time Cost: {r['cost_seconds']:.1f}s\n")
            
    # Record to changelog
    changelog_file = os.path.join(wiki_dir, "changelog.md")
    with open(changelog_file, "a") as f:
        f.write(f"\n- **GIS Validation Log**: Filtered {len(filtered_pings)} active pings, computed paths for {len(routes)} targets and identified {len(analytics['chokepoints'])} chokepoints.")

    print(f"-> GIS Agent complete. Evacuation paths and Silent Zones saved.")
    
    return {
        "messages": [AIMessage(content=f"GIS: Evacuation routes resolved. {analytics['total_evacuated']} people routed. {len(silent_zones)} Silent Zones flagged.")],
        "proposed_routes": routes,
        "allocated_evacuation_flows": analytics["chokepoints"],
        "rescue_clusters": clusters,
        "next_agent": "planner"
    }


# ==========================================================
# 4. LOGISTICS AGENT (L) - Deterministic Execution
# ==========================================================
def logistics_agent(state: AegisState) -> Dict[str, Any]:
    print("\n--- [LOGISTICS AGENT] Triggered ---")
    
    # 1. Fetch only active (non-ignored) pings from SQLite DB
    active_pings = db.get_active_pings()
    if not active_pings:
        active_pings = state.get("unstructured_pings", [])
        
    # 2. Group pings using DBSCAN clustering (or retrieve pre-calculated)
    clusters = state.get("rescue_clusters", [])
    if not clusters:
        clusters = logistics_engine.cluster_pings_dbscan(active_pings, eps_meters=150.0)
    
    # 3. Define New Orleans rescue vehicle assets
    vehicles = [
        {"id": "heli_01", "type": "heli", "capacity": 4, "depot_coords": (29.9513, -90.0811)}, # Superdome
        {"id": "boat_01", "type": "boat", "capacity": 15, "depot_coords": (29.9392, -90.0638)}, # Convention Center
        {"id": "boat_02", "type": "boat", "capacity": 10, "depot_coords": (29.9392, -90.0638)}
    ]
    
    # 4. Load street graph
    city_name = "New Orleans, Louisiana, USA"
    center = state.get("center_coords", (29.9511, -90.0715))
    G = gis_engine.load_or_download_graph(city_name=city_name, center=center)

    # 4.5. Extract flood coords from active_hazard_polygons
    flood_coords = []
    hazards = state.get("active_hazard_polygons", [])
    if hazards:
        flood_coords = hazards[0].get("coords", [])
        
    # 5. Solve Capacitated Vehicle Routing Problem
    dispatches = logistics_engine.solve_rescue_dispatch(
        clusters=clusters,
        vehicles=vehicles,
        G=G,
        flood_polygon_coords=flood_coords
    )
    
    # 6. Save dispatches to SQLite
    db.clear_routes()
    db.insert_routes(dispatches)
    
    # 7. Write routing plans to LLM Wiki (Karpathy-style Obsidian vault)
    wiki_dir = state.get("wiki_filepath", "./wiki")
    logistics_file = os.path.join(wiki_dir, "logistics.md")
    os.makedirs(wiki_dir, exist_ok=True)
    
    with open(logistics_file, "w") as f:
        f.write("# [[Logistics Dispatch Registry]]\n\n")
        f.write(f"- **Total Active Dispatches**: {len(dispatches)}\n")
        f.write(f"- **Total Clusters Found**: {len(clusters)}\n\n")
        f.write("## Active Vehicle Rescue Tours\n")
        for d in dispatches:
            f.write(f"- **Vehicle {d['vehicle_id']}** ({d['vehicle_type'].upper()}) -> Serviced Clusters: {d['serviced_clusters']} | Load: {d['passenger_count']} passengers | Duration: {d['duration_minutes']} min\n")
            
    # Record to changelog
    changelog_file = os.path.join(wiki_dir, "changelog.md")
    with open(changelog_file, "a") as f:
        f.write(f"\n- **Logistics Dispatch Log**: Scheduled {len(dispatches)} vehicle routes using VRP optimizer.")

    print(f"-> Logistics Agent complete. Scheduled {len(dispatches)} routes.")
    
    return {
        "messages": [AIMessage(content=f"Logistics: OR-Tools/CVRP solver minimized graph costs. {len(dispatches)} rescue dispatches locked in.")],
        "vehicle_routes": dispatches,
        "rescue_clusters": clusters,
        "next_agent": "planner"
    }


# ==========================================================
# 5. VISUALIZATION AGENT (V) - Event Loop
# ==========================================================
def visualization_agent(state: AegisState) -> Dict[str, Any]:
    print("\n--- [VISUALIZATION AGENT] Triggered ---")
    
    # All data resides in SQLite and Wiki. Streams UI notifications.
    wiki_dir = state.get("wiki_filepath", "./wiki")
    changelog_file = os.path.join(wiki_dir, "changelog.md")
    with open(changelog_file, "a") as f:
        f.write(f"\n- **Visualization Log**: Map layers synchronized and pushed to Dashboard.")
        
    print("-> Visualization Agent complete. Map layers synchronized.")
    
    return {
        "messages": [AIMessage(content="Visualization: Dynamic GeoJSON and layers generated for the mapping pipeline.")],
        "next_agent": "END"
    }