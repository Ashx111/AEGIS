# test_logistics_runner.py
import logistics_engine

print("Testing logistics_engine.py on New Orleans rescue scenario...")

# 1. Mock Pings (some clustered close together, some isolated, some with medical needs)
mock_pings = [
    # Cluster A (near Superdome)
    {"id": "SOS_NO_01", "latitude": 29.9520, "longitude": -90.0805, "priority": "high", "medical_needs": "none"},
    {"id": "SOS_NO_02", "latitude": 29.9521, "longitude": -90.0808, "priority": "critical", "medical_needs": "oxygen"},
    {"id": "SOS_NO_03", "latitude": 29.9519, "longitude": -90.0803, "priority": "medium", "medical_needs": "none"},
    
    # Cluster B (further away, inside flood bowl)
    {"id": "SOS_NO_04", "latitude": 29.9605, "longitude": -90.0710, "priority": "high", "medical_needs": "none"},
    {"id": "SOS_NO_05", "latitude": 29.9608, "longitude": -90.0713, "priority": "critical", "medical_needs": "injury"},
    
    # Isolated
    {"id": "SOS_NO_06", "latitude": 29.9400, "longitude": -90.0650, "priority": "medium", "medical_needs": "none"}
]

# 2. Define Flood Zone coords (Mid-City / Ninth Ward)
flood_coords = [
    [-90.075, 29.965],
    [-90.065, 29.965],
    [-90.065, 29.955],
    [-90.075, 29.955]
]

# 3. Define Vehicles
vehicles = [
    {"id": "heli_01", "type": "heli", "capacity": 4, "depot_coords": (29.9513, -90.0811)}, # Superdome
    {"id": "boat_01", "type": "boat", "capacity": 15, "depot_coords": (29.9392, -90.0638)}, # Convention Center
    {"id": "boat_02", "type": "boat", "capacity": 10, "depot_coords": (29.9392, -90.0638)}
]

# 4. Cluster pings
clusters = logistics_engine.cluster_pings_dbscan(mock_pings, eps_meters=150.0)
print(f"Calculated {len(clusters)} clusters:")
for c in clusters:
    print(f" - Cluster {c['cluster_id']}: Centroid ({c['latitude']:.4f}, {c['longitude']:.4f}), Size: {c['size']}, Critical Cases: {c['critical_count']}")

# 5. Run Routing
dispatches = logistics_engine.solve_rescue_dispatch(
    clusters=clusters,
    vehicles=vehicles,
    flood_polygon_coords=flood_coords
)

print(f"\nLogistics dispatch calculated successfully!")
print(f"Total Dispatches: {len(dispatches)}")
for d in dispatches:
    print(f" -> Vehicle {d['vehicle_id']} ({d['vehicle_type'].upper()}): Serviced Clusters: {d['serviced_clusters']}, Passengers: {d['passenger_count']}/{vehicles[0]['capacity'] if d['vehicle_type'] == 'heli' else vehicles[1]['capacity']}, Travel + Load Time: {d['duration_minutes']} min")
