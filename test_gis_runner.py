# test_gis_runner.py
import gis_engine
from shapely.geometry import Polygon
import os

print("Testing gis_engine.py on New Orleans, LA...")

# 1. Setup mock pings near Caesars Superdome / French Quarter
mock_pings = [
    {
        "id": "SOS_NO_101",
        "latitude": 29.9540,
        "longitude": -90.0720,
        "priority": "critical"
    },
    {
        "id": "SOS_NO_102",
        "latitude": 29.9480,
        "longitude": -90.0790,
        "priority": "high"
    }
]

# 2. Setup mock flood polygon representing Mid-City levee breach
flood_polygon_coords = [
    [-90.075, 29.965],
    [-90.065, 29.965],
    [-90.065, 29.955],
    [-90.075, 29.955]
]
mock_hazards = [{"id": "levee_breach_01", "coords": flood_polygon_coords}]

# 3. Load graph and resolve camps
G = gis_engine.load_or_download_graph(city_name="New Orleans, Louisiana, USA")
camps = gis_engine.get_relief_camps(G=G, city_name="New Orleans, Louisiana, USA")
print(f"Loaded {len(camps)} camps in New Orleans:")
for camp in camps:
    print(f" - {camp['name']} (Capacity: {camp['capacity']})")

# 4. Run Routing
routes, analytics = gis_engine.calculate_evacuation_routes(
    pings=mock_pings, 
    active_hazard_polygons=mock_hazards, 
    camps=camps, 
    city_name="New Orleans, Louisiana, USA"
)

print(f"\nRouting calculation complete!")
print(f"Total Evacuated: {analytics['total_evacuated']}")
print(f"Number of calculated routes: {len(routes)}")

for r in routes:
    print(f"Ping: {r['ping_id']} -> Camp: {r['camp_name']} (Reachable nodes: {len(r['path_nodes'])}, Time cost: {r['cost_seconds']:.2f}s)")

print(f"Detected Chokepoints (SDRF allocation): {len(analytics['chokepoints'])}")
for chk in analytics['chokepoints'][:3]:
    print(f" - Lat: {chk['latitude']}, Lon: {chk['longitude']}, Flow: {chk['flow_volume']} routes, SDRF Units: {chk['allocated_reinforcements']}")
