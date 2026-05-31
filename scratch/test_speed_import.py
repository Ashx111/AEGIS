# test_speed_import.py
import osmnx as ox
print("OSMnx version:", ox.__version__)

try:
    print("Trying ox.speed.add_edge_speeds...")
    # Try importing speed submodule explicitly first
    import osmnx.speed as ox_speed
    print("Explicit import of osmnx.speed works!")
except Exception as e:
    print("Explicit import failed:", e)

try:
    print("Checking if ox.add_edge_speeds exists directly...")
    if hasattr(ox, 'add_edge_speeds'):
        print("ox.add_edge_speeds exists directly!")
    else:
        print("ox.add_edge_speeds does NOT exist directly.")
except Exception as e:
    print("ox check failed:", e)
