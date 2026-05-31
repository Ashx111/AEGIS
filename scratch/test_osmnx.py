# test_osmnx.py
import osmnx as ox
import os
import shapely

print("Imported osmnx, shapely successfully!")

# Define Kurla center
center_lat, center_lon = 19.0726, 72.8844
print(f"Downloading street network for Kurla, Mumbai around ({center_lat}, {center_lon})...")

try:
    G = ox.graph_from_point((center_lat, center_lon), dist=1000, network_type='drive')
    print(f"Download successful! Number of nodes: {len(G.nodes)}, edges: {len(G.edges)}")
    ox.save_graphml(G, "test_kurla.graphml")
    print("Saved graph to test_kurla.graphml")
    if os.path.exists("test_kurla.graphml"):
        os.remove("test_kurla.graphml")
except Exception as e:
    print("Error downloading graph:", e)
