# test_gis.py
import gis_engine
from shapely.geometry import Polygon
import os

print("Testing gis_engine.py...")

# 1. Setup mock pings near Kurla
mock_pings = [
    {
        "id": "SOS_101",
        "latitude": 19.0712,  # Inside potential flood zone near Kurla Station
        "longitude": 72.8824,
        "priority": "critical"
    },
    {
        "id": "SOS_102",
        "latitude": 19.0735,
        "longitude": 72.8805,
        "priority": "high"
    }
]

# 2. Setup mock flood polygon representing Mithi River
# Kurla Mithi River area
flood_polygon_coords = [
    [72.879, 19.074],
    [72.884, 19.074],
    [72.884, 19.069],
    [72.879, 19.069]
]
mock_hazards = [{"id": "mithi_flood", "coords": flood_polygon_coords}]

# 3. Resolve camps
camps = gis_engine.get_relief_camps(G=gis_engine.load_or_download_graph())
print(f"Loaded {len(camps)} camps.")

# 4. Run Routing
routes, analytics = gis_engine.calculate_evacuation_routes(mock_pings, mock_hazards, camps)

print(f"\nRouting calculation complete!")
print(f"Total Evacuated: {analytics['total_evacuated']}")
print(f"Number of calculated routes: {len(routes)}")

for r in routes:
    print(f"Ping: {r['ping_id']} -> Camp: {r['camp_name']} (Reachable nodes: {len(r['path_nodes'])}, Time cost: {r['cost_seconds']:.2f}s)")

print(f"Detected Chokepoints (SDRF allocation): {analytics['chokepoints']}")
