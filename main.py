# main.py
from langchain_core.messages import HumanMessage
from graph import aegis_command_center

def run_simulation():
    print("=" * 60)
    print("        PROJECT AEGIS: AUTONOMOUS COMMAND CENTER TRACE")
    print("=" * 60)
    
    # 1. Initialize our mock disaster inputs
    initial_unstructured_pings = [
        {
            "id": "SOS_NO_991", 
            "text": "Help! Trapped on roof in Mid-City, New Orleans. Two elderly relatives need medical assistance. Coordinates: 29.9540, -90.0720",
            "latitude": 29.9540,
            "longitude": -90.0720,
            "priority": "critical",
            "medical_needs": "oxygen",
            "status": "ingested"
        },
        {
            "id": "SOS_NO_992", 
            "text": "Severe flooding on Main St near coordinates 29.9480, -90.0790. Safe paths are blocked by fallen power lines.",
            "latitude": 29.9480,
            "longitude": -90.0790,
            "priority": "high",
            "medical_needs": "none",
            "status": "ingested"
        }
    ]
    
    # 2. Construct the starting state
    starting_state = {
        "messages": [HumanMessage(content="Command Center Alert: New emergency SOS pings detected. Update memory, validate threat zones, and calculate rescue dispatch immediately.")],
        "current_mode": "RESCUE",
        "next_agent": "planner",
        "unstructured_pings": initial_unstructured_pings,
        "active_hazard_polygons": [{"id": "levee_breach_A", "coords": [[-90.075, 29.965], [-90.065, 29.965], [-90.065, 29.955], [-90.075, 29.955]]}],
        "proposed_routes": [],
        "rescue_clusters": [],
        "vehicle_routes": [],
        "wiki_filepath": "./wiki",
        "confidence_score": 1.0,
        "human_approved": False,
        "feedback": "",
        "hazard_radius": 800.0,
        "infected_radius": 2000.0,
        "center_coords": (29.9511, -90.0715)
    }
    
    # Clear wiki files before running trace to force compiler to sync fresh pings
    import os
    wiki_dir = "./wiki"
    if os.path.exists(wiki_dir):
        for f in os.listdir(wiki_dir):
            if f in ["people.md", "hazards.md", "routing.md", "logistics.md", "changelog.md"]:
                try:
                    os.remove(os.path.join(wiki_dir, f))
                except Exception:
                    pass

    # 3. Execute the graph run-through
    final_output = aegis_command_center.invoke(starting_state)
    
    print("\n" + "=" * 60)
    print("Simulation Complete. Final State Metrics:")
    print(f"Operational Mode: {final_output.get('current_mode')}")
    print(f"Confidence Level: {final_output.get('confidence_score')}")
    print(f"Calculated Vehicles Routes: {final_output.get('vehicle_routes')}")
    print("=" * 60)

if __name__ == "__main__":
    run_simulation()