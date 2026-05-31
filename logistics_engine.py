# logistics_engine.py
import numpy as np
import json
from sklearn.cluster import DBSCAN
import networkx as nx
from shapely.geometry import Point, Polygon, LineString
import osmnx as ox
from typing import List, Dict, Any, Tuple

# Speed definitions (meters per second)
HELI_SPEED = 40.0 # ~144 km/h
BOAT_SPEED = 5.0  # ~18 km/h

def cluster_pings_dbscan(pings: List[Dict[str, Any]], eps_meters: float = 150.0) -> List[Dict[str, Any]]:
    """
    Groups individual SOS coordinates into rescue clusters using DBSCAN.
    eps_meters: Radius in meters to group victims (default 150m).
    """
    if not pings:
        return []
        
    # Convert meters to approximate decimal degrees for clustering (1m ~ 0.000009 degrees)
    eps_deg = eps_meters * 0.000009
    
    coords = np.array([[p["latitude"], p["longitude"]] for p in pings])
    
    # Run DBSCAN (min_samples=1 so isolated victims are still their own cluster of size 1)
    db = DBSCAN(eps=eps_deg, min_samples=1).fit(coords)
    labels = db.labels_
    
    clusters = []
    unique_labels = set(labels)
    
    for label in unique_labels:
        # Extract indices of pings in this cluster
        indices = np.where(labels == label)[0]
        cluster_pings = [pings[i] for i in indices]
        
        # Calculate centroid coords
        cluster_lat = np.mean([p["latitude"] for p in cluster_pings])
        cluster_lon = np.mean([p["longitude"] for p in cluster_pings])
        
        # Accumulate medical needs
        medical_demands = [p.get("medical_needs", "none") for p in cluster_pings]
        critical_count = len([p for p in cluster_pings if p.get("priority") == "critical"])
        
        clusters.append({
            "cluster_id": int(label),
            "latitude": float(cluster_lat),
            "longitude": float(cluster_lon),
            "size": len(cluster_pings),
            "critical_count": critical_count,
            "ping_ids": [p["id"] for p in cluster_pings],
            "medical_needs": list(set(medical_demands))
        })
        
    print(f"Logistics Clustering: Grouped {len(pings)} SOS pings into {len(clusters)} rescue clusters via DBSCAN.")
    return clusters

def calculate_haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculates geodesic distance in meters between two coordinates."""
    R = 6371000.0 # Earth radius in meters
    phi1 = np.radians(lat1)
    phi2 = np.radians(lat2)
    delta_phi = np.radians(lat2 - lat1)
    delta_lambda = np.radians(lon2 - lon1)
    
    a = np.sin(delta_phi/2.0)**2 + np.cos(phi1) * np.cos(phi2) * np.sin(delta_lambda/2.0)**2
    c = 2.0 * np.arctan2(np.sqrt(a), np.sqrt(1.0-a))
    return R * c

def solve_rescue_dispatch(
    clusters: List[Dict[str, Any]],
    vehicles: List[Dict[str, Any]],
    G: nx.MultiDiGraph = None,
    flood_polygon_coords: List[List[float]] = None
) -> List[Dict[str, Any]]:
    """
    Trip-based Rescue Dispatcher:
    - Vehicles make direct trips: Depot/Camp -> Cluster -> Nearest Camp.
    - If a cluster is larger than a vehicle's capacity, the vehicle takes as many as it can,
      leaving the remaining victims for subsequent trips.
    - A vehicle can perform multiple trips sequentially.
    - Boats travel along streets (using graph G), Helicopters fly direct.
    """
    if not clusters or not vehicles:
        return []

    # Get all relief camps from DB or defaults to find the nearest camp for drop-off
    import db
    camps = db.get_all_camps()
    if not camps:
        # Fallback default camps
        camps = [
            {"id": "camp_no_01", "name": "Caesars Superdome", "latitude": 29.9513, "longitude": -90.0811},
            {"id": "camp_no_02", "name": "Morial Convention Center", "latitude": 29.9392, "longitude": -90.0638}
        ]

    # Establish flood polygon for boat accessibility check
    flood_poly = None
    if flood_polygon_coords and len(flood_polygon_coords) >= 3:
        from shapely.geometry import Polygon
        flood_poly = Polygon(flood_polygon_coords)

    # Initialize active clusters with remaining sizes
    active_clusters = []
    for c in clusters:
        active_clusters.append({
            "cluster_id": c["cluster_id"],
            "latitude": c["latitude"],
            "longitude": c["longitude"],
            "remaining_size": c["size"],
            "medical_needs": c.get("medical_needs", []),
            "critical_count": c.get("critical_count", 0)
        })

    # Track vehicle states: current position, total duration, list of trips
    vehicle_states = {}
    for v in vehicles:
        vehicle_states[v["id"]] = {
            "id": v["id"],
            "type": v["type"],
            "capacity": v["capacity"],
            "speed": HELI_SPEED if v["type"] == "heli" else BOAT_SPEED,
            "curr_lat": v["depot_coords"][0],
            "curr_lon": v["depot_coords"][1],
            "total_time_seconds": 0.0,
            "trips": []
        }

    # Max trips per vehicle to prevent infinite loops (e.g. 5 trips)
    max_trips = 5
    trip_id = 1
    dispatches = []

    # We run in rounds. In each round, we find the best vehicle-trip to perform next.
    while any(c["remaining_size"] > 0 for c in active_clusters):
        best_trip = None
        best_score = -1e12 # We want to minimize distance/time, so maximize negative time
        best_vehicle_id = None
        best_cluster_idx = -1
        
        # Iterate over all vehicles to find the best next trip
        for v_id, v in vehicle_states.items():
            if len(v["trips"]) >= max_trips:
                continue
                
            for idx, c in enumerate(active_clusters):
                if c["remaining_size"] <= 0:
                    continue
                    
                # Accessibility check for boat
                if v["type"] == "boat" and flood_poly:
                    from shapely.geometry import Point
                    c_point = Point(c["longitude"], c["latitude"])
                    if not c_point.within(flood_poly):
                        continue
                        
                # Calculate travel time from vehicle's current position to cluster
                travel_dist = calculate_haversine_distance(v["curr_lat"], v["curr_lon"], c["latitude"], c["longitude"])
                travel_time = travel_dist / v["speed"]
                
                # Prioritize based on criticality and distance
                # Helicopter prioritizes critical medical needs
                priority_weight = 1.0
                if v["type"] == "heli" and c["critical_count"] > 0:
                    priority_weight = 5.0 # High priority
                    
                score = -travel_time * (1.0 / priority_weight)
                
                if score > best_score:
                    best_score = score
                    best_trip = {
                        "cluster": c,
                        "travel_dist": travel_dist,
                        "travel_time": travel_time
                    }
                    best_vehicle_id = v_id
                    best_cluster_idx = idx
                    
        if best_trip is None:
            # No more reachable clusters or vehicle trips possible
            break
            
        # Execute the best trip
        v = vehicle_states[best_vehicle_id]
        c = best_trip["cluster"]
        
        # Determine passenger count for this trip
        passengers_to_pickup = min(v["capacity"], c["remaining_size"])
        c["remaining_size"] -= passengers_to_pickup
        
        # Find the nearest camp to drop off passengers
        best_camp = None
        min_camp_dist = 1e12
        for camp in camps:
            d = calculate_haversine_distance(c["latitude"], c["longitude"], camp["latitude"], camp["longitude"])
            if d < min_camp_dist:
                min_camp_dist = d
                best_camp = camp
                
        # Calculate travel time from cluster to nearest camp
        return_dist = calculate_haversine_distance(c["latitude"], c["longitude"], best_camp["latitude"], best_camp["longitude"])
        return_time = return_dist / v["speed"]
        
        # Calculate trip node coordinates
        route_nodes = [[v["curr_lon"], v["curr_lat"]]]
        
        # Calculate paths (street routing for boat)
        if v["type"] == "boat" and G is not None:
            # Trip to cluster
            try:
                start_n = ox.nearest_nodes(G, v["curr_lon"], v["curr_lat"])
                cluster_n = ox.nearest_nodes(G, c["longitude"], c["latitude"])
                path_to = nx.shortest_path(G, source=start_n, target=cluster_n, weight='length')
                for node_id in path_to[1:]:
                    node_data = G.nodes[node_id]
                    route_nodes.append([node_data['x'], node_data['y']])
            except Exception:
                route_nodes.append([c["longitude"], c["latitude"]])
                
            # Trip to camp
            try:
                cluster_n = ox.nearest_nodes(G, c["longitude"], c["latitude"])
                camp_n = ox.nearest_nodes(G, best_camp["longitude"], best_camp["latitude"])
                path_ret = nx.shortest_path(G, source=cluster_n, target=camp_n, weight='length')
                for node_id in path_ret[1:]:
                    node_data = G.nodes[node_id]
                    route_nodes.append([node_data['x'], node_data['y']])
            except Exception:
                route_nodes.append([best_camp["longitude"], best_camp["latitude"]])
        else:
            # Straight lines for helicopter
            route_nodes.append([c["longitude"], c["latitude"]])
            route_nodes.append([best_camp["longitude"], best_camp["latitude"]])
            
        # Loading/unloading times
        load_time = passengers_to_pickup * 30.0 # 30s per passenger
        trip_time_seconds = best_trip["travel_time"] + return_time + load_time
        
        # Record the trip
        trip_info = {
            "vehicle_id": v["id"],
            "vehicle_type": v["type"],
            "route_nodes": route_nodes,
            "serviced_clusters": [c["cluster_id"]],
            "passenger_count": passengers_to_pickup,
            "duration_minutes": round(trip_time_seconds / 60.0, 1),
            "status": "active"
        }
        dispatches.append(trip_info)
        
        # Update vehicle state
        v["curr_lat"] = best_camp["latitude"]
        v["curr_lon"] = best_camp["longitude"]
        v["total_time_seconds"] += trip_time_seconds
        v["trips"].append(trip_info)
        
        trip_id += 1

    print(f"Logistics Solver: Scheduled {len(dispatches)} trips for vehicles.")
    return dispatches
