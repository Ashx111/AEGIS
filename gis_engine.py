# gis_engine.py
import os
import json
import osmnx as ox
import networkx as nx
import geopandas as gpd
import pandas as pd
import numpy as np
from shapely.geometry import Point, Polygon, LineString
from typing import List, Dict, Any, Tuple

# Default configurations for New Orleans, LA
DEFAULT_CITY = "New Orleans, Louisiana, USA"
DEFAULT_CENTER = (29.9511, -90.0715)
DEFAULT_CACHE_FILE = "new_orleans_louisiana_usa_drive.graphml"

# 4 High-Capacity Relief Camps in New Orleans (High-ground/sturdy structures)
NEW_ORLEANS_CAMPS = [
    {"id": "camp_no_01", "name": "Caesars Superdome (Major Shelter)", "latitude": 29.9513, "longitude": -90.0811, "capacity": 50000},
    {"id": "camp_no_02", "name": "Morial Convention Center Shelter", "latitude": 29.9392, "longitude": -90.0638, "capacity": 20000},
    {"id": "camp_no_03", "name": "UNO Lakefront Arena (North)", "latitude": 30.0264, "longitude": -90.0607, "capacity": 10000},
    {"id": "camp_no_04", "name": "Tad Gormley Stadium Camp", "latitude": 29.9882, "longitude": -90.0934, "capacity": 5000}
]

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

def create_circular_polygon(lat: float, lon: float, radius_meters: float) -> Polygon:
    """Constructs a Shapely Polygon representing a circle of radius_meters at (lat, lon)."""
    # 1 degree of latitude is ~111,139 meters
    dy = radius_meters / 111139.0
    # 1 degree of longitude is ~111,139 meters * cos(latitude)
    dx = radius_meters / (111139.0 * np.cos(np.radians(lat)))
    
    angles = np.linspace(0, 2 * np.pi, 32)
    coords = [(lon + dx * np.cos(a), lat + dy * np.sin(a)) for a in angles]
    return Polygon(coords)

def load_or_download_graph(city_name: str = DEFAULT_CITY, center: Tuple[float, float] = DEFAULT_CENTER) -> nx.MultiDiGraph:
    """
    Loads a city street network graph from disk if cached, otherwise downloads and caches it.
    Uses point radius (3000m) to keep download sizes responsive and reliable.
    """
    slug = city_name.lower().replace(",", "").replace(" ", "_").replace(".", "")
    cache_file = f"{slug}_drive.graphml"
    
    if os.path.exists(cache_file):
        print(f"Loading cached road network graph from {cache_file}...")
        G = ox.load_graphml(cache_file)
    else:
        print(f"Downloading street network graph for {city_name} (radius 3000m)...")
        # Direct download around center point is fast and fits nicely
        G = ox.graph_from_point(center, dist=3000, network_type='drive')
        ox.save_graphml(G, cache_file)
        print(f"Road network graph saved to {cache_file}")
    
    # Ensure edge attributes for lengths and travel times are present
    G = ox.add_edge_speeds(G)
    G = ox.add_edge_travel_times(G)
    return G

def get_relief_camps(G: nx.MultiDiGraph = None, city_name: str = DEFAULT_CITY) -> List[Dict[str, Any]]:
    """
    Returns relief camps. Predefines camps for New Orleans, and provides generic ones for other cities.
    """
    camps = []
    
    if "new orleans" in city_name.lower():
        base_camps = NEW_ORLEANS_CAMPS
    else:
        # Fallback dynamic camp generator for other cities
        if G is not None:
            nodes = list(G.nodes(data=True))
            step = len(nodes) // 4
            base_camps = []
            for idx, c_idx in enumerate([step, 2*step, 3*step]):
                node_id, data = nodes[c_idx]
                base_camps.append({
                    "id": f"camp_dyn_{idx}",
                    "name": f"Dynamic Relief Camp {idx+1}",
                    "latitude": data['y'],
                    "longitude": data['x'],
                    "capacity": 1000
                })
        else:
            base_camps = [
                {"id": "camp_gen_01", "name": "Generic Campus Shelter", "latitude": DEFAULT_CENTER[0]+0.01, "longitude": DEFAULT_CENTER[1]+0.01, "capacity": 1000}
            ]

    if G is not None:
        for camp in base_camps:
            nearest_node = ox.nearest_nodes(G, camp["longitude"], camp["latitude"])
            camp_copy = camp.copy()
            camp_copy["nearest_node"] = nearest_node
            camps.append(camp_copy)
    else:
        camps = base_camps.copy()
        
    return camps

def estimate_edge_capacity(edge_data: Dict[str, Any]) -> float:
    """Estimates the capacity of an edge based on the road highway class."""
    highway = edge_data.get('highway', 'residential')
    if isinstance(highway, list):
        highway = highway[0]
        
    capacities = {
        'motorway': 2000.0,
        'motorway_link': 1500.0,
        'trunk': 1600.0,
        'trunk_link': 1200.0,
        'primary': 1000.0,
        'primary_link': 800.0,
        'secondary': 600.0,
        'secondary_link': 500.0,
        'tertiary': 300.0,
        'tertiary_link': 250.0,
        'residential': 100.0,
        'unclassified': 80.0,
        'living_street': 50.0
    }
    return capacities.get(highway, 100.0)

def block_flooded_elements(G: nx.MultiDiGraph, flood_polygons: List[Polygon]) -> nx.MultiDiGraph:
    """
    Identifies nodes and edges intersecting the active flood polygons
    and sets their travel time and cost to infinity (blocked).
    """
    G_blocked = G.copy()
    
    blocked_nodes = 0
    blocked_edges = 0
    
    if not flood_polygons:
        return G_blocked

    for u, v, key, data in G.edges(keys=True, data=True):
        edge_blocked = False
        if 'geometry' in data:
            edge_geom = data['geometry']
            for flood_poly in flood_polygons:
                if edge_geom.intersects(flood_poly):
                    edge_blocked = True
                    break
        else:
            u_data = G.nodes[u]
            v_data = G.nodes[v]
            edge_geom = LineString([(u_data['x'], u_data['y']), (v_data['x'], v_data['y'])])
            for flood_poly in flood_polygons:
                if edge_geom.intersects(flood_poly):
                    edge_blocked = True
                    break
                    
        if edge_blocked:
            G_blocked[u][v][key]['travel_time'] = 1e9
            G_blocked[u][v][key]['length'] = 1e9
            blocked_edges += 1

    for node, data in G.nodes(data=True):
        node_point = Point(data['x'], data['y'])
        node_blocked = False
        for flood_poly in flood_polygons:
            if node_point.within(flood_poly):
                node_blocked = True
                break
        if node_blocked:
            blocked_nodes += 1
            for neighbor in G_blocked.neighbors(node):
                for k in G_blocked[node][neighbor]:
                    G_blocked[node][neighbor][k]['travel_time'] = 1e9
                    G_blocked[node][neighbor][k]['length'] = 1e9
                if G_blocked.has_edge(neighbor, node):
                    for k in G_blocked[neighbor][node]:
                        G_blocked[neighbor][node][k]['travel_time'] = 1e9
                        G_blocked[neighbor][node][k]['length'] = 1e9

    print(f"GIS Spatial Validation: Blocked {blocked_nodes} intersections and {blocked_edges} streets.")
    return G_blocked

def calculate_evacuation_routes(
    pings: List[Dict[str, Any]], 
    active_hazard_polygons: List[Dict[str, Any]],
    camps: List[Dict[str, Any]],
    city_name: str = DEFAULT_CITY,
    center: Tuple[float, float] = DEFAULT_CENTER,
    hazard_radius: float = 800.0,
    infected_radius: float = 2000.0
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Calculates capacity-constrained routing for citizens to relief camps.
    Filters out pings that do not lie within the active Infected Zone.
    Creates an inner flooded polygon based on the Inner Hazard Zone circle.
    """
    G = load_or_download_graph(city_name=city_name, center=center)
    
    # 1. Filter pings to include ONLY those inside the outer Infected Zone
    zone_lat, zone_lon = center
    filtered_pings = []
    ignored_count = 0
    for ping in pings:
        dist = calculate_haversine_distance(ping["latitude"], ping["longitude"], zone_lat, zone_lon)
        if dist <= infected_radius:
            filtered_pings.append(ping)
        else:
            ignored_count += 1
            
    print(f"GIS Filter: Processing {len(filtered_pings)} pings inside Infected Zone ({infected_radius}m). Ignored {ignored_count} outer pings.")
    pings = filtered_pings

    # 2. Construct flooded polygons (Inner Hazard Zone + any custom inputs)
    flood_polygons = [create_circular_polygon(zone_lat, zone_lon, hazard_radius)]
    
    for hazard in active_hazard_polygons:
        coords = hazard.get("coords", [])
        if len(coords) >= 3:
            flood_polygons.append(Polygon(coords))
            
    # 3. Apply spatial blockages to the street graph
    G_operational = block_flooded_elements(G, flood_polygons)
    
    # 4. Resolve relief camp nodes
    for camp in camps:
        if "nearest_node" not in camp:
            camp["nearest_node"] = ox.nearest_nodes(G, camp["longitude"], camp["latitude"])
            
    # 5. Route Calculation (using BPR congestion formula)
    for u, v, k, data in G_operational.edges(keys=True, data=True):
        G_operational[u][v][k]['flow'] = 0.0
        G_operational[u][v][k]['capacity'] = estimate_edge_capacity(data)
        G_operational[u][v][k]['free_flow_time'] = data.get('travel_time', data.get('length', 10) / 10)
        
    routes_output = []
    edge_flow_chokepoints = {} 
    
    priority_order = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}
    sorted_pings = sorted(pings, key=lambda p: priority_order.get(p.get('priority', 'medium'), 2))
    
    for ping in sorted_pings:
        ping_id = ping['id']
        ping_lat = ping['latitude']
        ping_lon = ping['longitude']
        
        start_node = ox.nearest_nodes(G_operational, ping_lon, ping_lat)
        
        best_camp = None
        best_path = None
        best_cost = 1e12
        
        for camp in camps:
            camp_node = camp['nearest_node']
            try:
                path = nx.shortest_path(G_operational, source=start_node, target=camp_node, weight='travel_time')
                path_time = nx.shortest_path_length(G_operational, source=start_node, target=camp_node, weight='travel_time')
                
                if path_time < 1e8 and path_time < best_cost:
                    best_cost = path_time
                    best_path = path
                    best_camp = camp
            except nx.NetworkXNoPath:
                continue
                
        if best_path and best_camp:
            route_coords = []
            for node_id in best_path:
                node_data = G_operational.nodes[node_id]
                route_coords.append([node_data['x'], node_data['y']])
                
            routes_output.append({
                "ping_id": ping_id,
                "camp_id": best_camp["id"],
                "camp_name": best_camp["name"],
                "path_nodes": best_path,
                "route_coords": route_coords,
                "cost_seconds": best_cost
            })
            
            for i in range(len(best_path) - 1):
                u = best_path[i]
                v = best_path[i+1]
                for k in G_operational[u][v]:
                    G_operational[u][v][k]['flow'] += 1.0
                    flow = G_operational[u][v][k]['flow']
                    capacity = G_operational[u][v][k]['capacity']
                    free_flow_time = G_operational[u][v][k]['free_flow_time']
                    
                    penalty = 1 + 0.15 * ((flow / capacity) ** 4)
                    G_operational[u][v][k]['travel_time'] = free_flow_time * penalty
                    
                    edge_key = (u, v)
                    edge_flow_chokepoints[edge_key] = edge_flow_chokepoints.get(edge_key, 0) + 1
        else:
            print(f"Warning: No path for ping {ping_id} to any relief camp.")
            routes_output.append({
                "ping_id": ping_id,
                "camp_id": "none",
                "camp_name": "No safe path reachable",
                "path_nodes": [],
                "route_coords": [],
                "cost_seconds": 1e9
            })

    chokepoints_output = []
    for (u, v), flow_volume in edge_flow_chokepoints.items():
        if flow_volume >= 2:
            node_data = G_operational.nodes[v]
            sdrf_units = max(1, int(flow_volume / 2))
            chokepoints_output.append({
                "node_id": v,
                "latitude": node_data['y'],
                "longitude": node_data['x'],
                "flow_volume": flow_volume,
                "allocated_reinforcements": sdrf_units
            })
            
    analytics = {
        "chokepoints": chokepoints_output,
        "total_evacuated": len([r for r in routes_output if r["camp_id"] != "none"]),
        "filtered_pings": pings # Return filtered pings for state updates
    }

    return routes_output, analytics

def calculate_silent_zones(
    pings: List[Dict[str, Any]], 
    active_hazard_polygons: List[Dict[str, Any]], 
    city_name: str = DEFAULT_CITY,
    center: Tuple[float, float] = DEFAULT_CENTER,
    hazard_radius: float = 800.0,
    infected_radius: float = 2000.0
) -> List[Dict[str, Any]]:
    """
    Predicts "Silent Zones" (where offline victims might be trapped) by overlaying
    synthetic elevation models, population density estimates, and flood depths.
    Only checks regions inside the Outer Infected Zone.
    """
    lat, lon = center
    
    # Construct inner flooded circle
    flood_circle = create_circular_polygon(lat, lon, hazard_radius)
    
    # Create grid points within the infected radius (e.g. 6x6 grid)
    # 0.015 degrees lat is ~1.6km
    dy = infected_radius / 111139.0
    dx = infected_radius / (111139.0 * np.cos(np.radians(lat)))
    
    lat_range = np.linspace(lat - dy, lat + dy, 6)
    lon_range = np.linspace(lon - dx, lon + dx, 6)
    
    predicted_zones = []
    zone_id = 1
    
    # Iterate grid cells
    for i in range(len(lat_range)-1):
        cell_lat = (lat_range[i] + lat_range[i+1]) / 2.0
        for j in range(len(lon_range)-1):
            cell_lon = (lon_range[j] + lon_range[j+1]) / 2.0
            
            cell_point = Point(cell_lon, cell_lat)
            
            # Check if cell center is inside the active flooded circle
            if not cell_point.within(flood_circle):
                continue
                
            # Synthetic elevation model (center is low-lying bowl)
            dist_to_center = calculate_haversine_distance(cell_lat, cell_lon, lat, lon)
            elevation = -3.0 + (dist_to_center / 500.0) # -3m at center, increasing outwards
            
            # Synthetic population density (denser near center)
            population_density = max(10, int(300 - (dist_to_center * 0.1)))
            
            # Check if there are any active SOS pings inside this cell
            min_lat, max_lat = min(lat_range[i], lat_range[i+1]), max(lat_range[i], lat_range[i+1])
            min_lon, max_lon = min(lon_range[j], lon_range[j+1]), max(lon_range[j], lon_range[j+1])
            
            pings_in_cell = 0
            for ping in pings:
                p_lat = ping["latitude"]
                p_lon = ping["longitude"]
                if min_lat <= p_lat <= max_lat and min_lon <= p_lon <= max_lon:
                    pings_in_cell += 1
            
            # If flooded, low-lying, has high population density, but ZERO pings (Silent Zone!)
            if pings_in_cell == 0 and elevation < 0.0 and population_density > 50:
                risk_score = population_density * (1.0 - (elevation / -3.0))
                
                predicted_zones.append({
                    "id": zone_id,
                    "latitude": cell_lat,
                    "longitude": cell_lon,
                    "radius": 200.0,
                    "risk_score": float(round(risk_score, 1))
                })
                zone_id += 1
                
    # Save to SQLite
    import db
    db.insert_silent_zones(predicted_zones)
    print(f"GIS Silent Zones: Predicted {len(predicted_zones)} High-Risk Silent Zones within Infected Zone.")
    
    return predicted_zones
