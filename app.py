# app.py
import streamlit as st
import folium
from streamlit_folium import st_folium
from folium.plugins import MousePosition
import db
import simulator
import os
import json
import uuid
import numpy as np
from graph import aegis_command_center
from langchain_core.messages import HumanMessage

# Set page configurations
st.set_page_config(
    page_title="AEGIS Autonomous Command Center",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 1. Initialize session states for interactive clicks
if "last_processed_click" not in st.session_state:
    st.session_state.last_processed_click = None
if "show_add_ping_form" not in st.session_state:
    st.session_state.show_add_ping_form = False
if "clicked_lat" not in st.session_state:
    st.session_state.clicked_lat = 0.0
if "clicked_lon" not in st.session_state:
    st.session_state.clicked_lon = 0.0

# Ensure database exists
if not os.path.exists("aegis_operational.db"):
    db.init_db()

# 2. Sidebar Configuration Panel
st.sidebar.image("https://img.icons8.com/color/96/000000/shield.png", width=70)
st.sidebar.title("AEGIS Settings")

# Theme Selection
theme = st.sidebar.selectbox(
    "UI Design Theme",
    ["Light (Uber style)", "Dark Command Center"]
)

# Map Style Selection
map_style = st.sidebar.selectbox(
    "Base Map Style",
    ["Light (Uber style)", "Dark Matter", "Satellite", "Terrain"]
)

# Zone Configuration
st.sidebar.write("---")
st.sidebar.subheader("Disaster Zone Boundaries")

# Default New Orleans coordinates
NO_CENTER_LAT = 29.9511
NO_CENTER_LON = -90.0715

center_lat = st.sidebar.number_input("Zone Center Latitude", value=NO_CENTER_LAT, format="%.4f")
center_lon = st.sidebar.number_input("Zone Center Longitude", value=NO_CENTER_LON, format="%.4f")
zone_center = (center_lat, center_lon)

# Radius sliders
hazard_radius = st.sidebar.slider(
    "Inner Hazard Zone (Red - Blocked Roads)",
    min_value=200,
    max_value=3000,
    value=800,
    step=100,
    help="Area representing deep flooding or severe damage. Normal streets are blocked here."
)

infected_radius = st.sidebar.slider(
    "Outer Infected/Impact Zone (Orange - Active SOS)",
    min_value=500,
    max_value=6000,
    value=2000,
    step=100,
    help="Outer boundary of the disaster zone. Pings outside this boundary are ignored."
)

# Enforce logic: infected_radius must be larger than hazard_radius
if infected_radius < hazard_radius:
    infected_radius = hazard_radius + 200

# Radio Pallet for map interaction modes (Safe house pallet)
click_action = st.sidebar.radio(
    "Map Click Mode (Pallet)",
    options=["None (Default / Inspect)", "Add SOS Ping", "Add Safe House (Camp)", "Delete Element"],
    index=0, # Default to Inspect
    help="Select what happens when you click on the map. 'None' is the default behavior."
)

# CSS theme injection based on selection
if theme == "Light (Uber style)":
    st.markdown("""
    <style>
        .main {
            background-color: #F8F9FA;
            color: #212529;
        }
        .kpi-card {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 8px;
            padding: 15px;
            margin: 5px;
            text-align: center;
            box-shadow: 0 1px 3px rgba(0,0,0,0.05);
        }
        .kpi-val {
            font-size: 28px;
            font-weight: bold;
            color: #007BFF;
            margin-top: 5px;
        }
        .kpi-title {
            font-size: 13px;
            color: #4A5568;
            text-transform: uppercase;
            letter-spacing: 1px;
            font-weight: 600;
        }
        h1, h2, h3, h4, h5, h6 {
            color: #1A202C !important;
            font-family: 'Inter', sans-serif;
        }
        .stButton>button {
            background-color: #FFFFFF;
            color: #4A5568;
            border: 1px solid #CBD5E1;
            border-radius: 6px;
            box-shadow: 0 1px 2px rgba(0,0,0,0.05);
        }
        .stButton>button:hover {
            border-color: #007BFF;
            color: #007BFF;
            box-shadow: 0 0 8px rgba(0, 123, 255, 0.2);
        }
    </style>
    """, unsafe_allow_html=True)
else:
    st.markdown("""
    <style>
        .main {
            background-color: #0E1117;
            color: #E0E2E6;
        }
        .kpi-card {
            background-color: #171A21;
            border: 1px solid #2A2F3D;
            border-radius: 8px;
            padding: 15px;
            margin: 5px;
            text-align: center;
        }
        .kpi-val {
            font-size: 28px;
            font-weight: bold;
            color: #00D2FF;
            margin-top: 5px;
        }
        .kpi-title {
            font-size: 13px;
            color: #8C96A8;
            text-transform: uppercase;
            letter-spacing: 1px;
        }
        h1, h2, h3, h4, h5, h6 {
            color: #FFFFFF !important;
            font-family: 'Outfit', sans-serif;
        }
        .stButton>button {
            background-color: #242936;
            color: white;
            border: 1px solid #3F475A;
            border-radius: 4px;
        }
        .stButton>button:hover {
            background-color: #00D2FF;
            border-color: #00D2FF;
            color: #0E1117;
            box-shadow: 0 0 10px rgba(0, 210, 255, 0.4);
        }
    </style>
    """, unsafe_allow_html=True)

# Click-to-add SOS state handler (form moved to main layout under the map)

# 3.5. Permanent manual add ping form in sidebar
st.sidebar.write("---")
with st.sidebar.expander("📍 Add SOS Ping Manually", expanded=False):
    manual_lat = st.number_input("Latitude", value=zone_center[0], format="%.4f", key="manual_lat")
    manual_lon = st.number_input("Longitude", value=zone_center[1], format="%.4f", key="manual_lon")
    manual_text = st.text_input("Distress Message Text", "Help needed! Water rising at our location.", key="manual_text")
    manual_priority = st.selectbox("Priority Level", ["high", "critical", "medium", "low"], key="manual_priority")
    manual_med = st.selectbox("Medical Urgency", ["none", "oxygen", "injury"], key="manual_med")
    
    if st.button("Insert SOS Ping Manually", key="insert_manual_ping"):
        import gis_engine
        dist = gis_engine.calculate_haversine_distance(
            manual_lat, 
            manual_lon, 
            zone_center[0], 
            zone_center[1]
        )
        status = "ingested" if dist <= infected_radius else "ignored"
        
        db.insert_pings([{
            "id": f"SOS_{uuid.uuid4().hex[:6].upper()}",
            "text": manual_text,
            "latitude": manual_lat,
            "longitude": manual_lon,
            "priority": manual_priority,
            "medical_needs": manual_med,
            "status": status
        }])
        
        if status == "ignored":
            st.success("SOS Ping added but ignored (outside Infected Zone).")
        else:
            st.success("SOS Ingested successfully inside active zones!")
        st.rerun()

# Map Style configurations
if map_style == "Light (Uber style)":
    map_tiles = "cartodb positron"
    map_attr = "CartoDB Positron"
elif map_style == "Dark Matter":
    map_tiles = "cartodb dark_matter"
    map_attr = "CartoDB Dark Matter"
elif map_style == "Satellite":
    map_tiles = "https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}"
    map_attr = "Google Satellite"
else: # Terrain
    map_tiles = "https://mt1.google.com/vt/lyrs=p&x={x}&y={y}&z={z}"
    map_attr = "Google Terrain"

# Fetch database states
pings = db.get_all_pings()
camps = db.get_all_camps()
routes = db.get_all_routes()
silent_zones = db.get_all_silent_zones()

# Group active pings into DBSCAN clusters dynamically for UI display
active_pings_list = [p for p in pings if p["status"] not in ["ignored", "dispatched", "completed"]]
import logistics_engine
rescue_clusters = logistics_engine.cluster_pings_dbscan(active_pings_list, eps_meters=300.0)

# Filter active pings to display counts accurately
active_pings_count = len([p for p in pings if p["status"] not in ["ignored", "dispatched", "completed"]])
critical_count = len([p for p in pings if p["status"] not in ["ignored", "dispatched", "completed"] and p["priority"] == "critical"])
high_count = len([p for p in pings if p["status"] not in ["ignored", "dispatched", "completed"] and p["priority"] == "high"])
ignored_count = len([p for p in pings if p["status"] == "ignored"])

# Main Header
st.title("🛡️ PROJECT AEGIS: AUTONOMOUS COMMAND CENTER")
st.markdown("##### Real-Time Neuro-Symbolic Disaster Orchestration & Spatial Routing Engine")
st.write("---")

# Layout KPI Cards
kpi_cols = st.columns(5)
with kpi_cols[0]:
    st.markdown(f'<div class="kpi-card"><div class="kpi-title">Active SOS Calls</div><div class="kpi-val">{active_pings_count}</div></div>', unsafe_allow_html=True)
with kpi_cols[1]:
    st.markdown(f'<div class="kpi-card"><div class="kpi-title" style="color: #FF4B4B;">Critical Medical</div><div class="kpi-val" style="color: #FF4B4B;">{critical_count}</div></div>', unsafe_allow_html=True)
with kpi_cols[2]:
    st.markdown(f'<div class="kpi-card"><div class="kpi-title" style="color: #FFA500;">High Evacuation</div><div class="kpi-val" style="color: #FFA500;">{high_count}</div></div>', unsafe_allow_html=True)
with kpi_cols[3]:
    st.markdown(f'<div class="kpi-card"><div class="kpi-title" style="color: #00E676;">Active Dispatches</div><div class="kpi-val" style="color: #00E676;">{len(routes)}</div></div>', unsafe_allow_html=True)
with kpi_cols[4]:
    st.markdown(f'<div class="kpi-card"><div class="kpi-title" style="color: #94A3B8;">Ignored (Out of bounds)</div><div class="kpi-val" style="color: #94A3B8;">{ignored_count}</div></div>', unsafe_allow_html=True)

st.write("")

# Layout columns for Map & Console
main_cols = st.columns([7, 3])

with main_cols[0]:
    st.subheader("🗺️ Live Situational Tactical Map")
    st.markdown("*Click anywhere on the map to manually add a citizen SOS distress ping at those coordinates.*")
    
    # Initialize Folium Map with hover and popup plugins
    m = folium.Map(location=zone_center, zoom_start=13, tiles=map_tiles, attr=map_attr)
    MousePosition(position="topright", separator=" | ", prefix="Hover: ").add_to(m)
    folium.LatLngPopup().add_to(m)
    
    # 1. Draw Outer Infected Impact Zone (Orange Dashed Circle)
    folium.Circle(
        location=zone_center,
        radius=infected_radius,
        color="#E67E22",
        weight=2,
        dash_array="5, 10",
        fill=True,
        fill_color="#E67E22",
        fill_opacity=0.08,
        tooltip="Outer Infected / Affected Zone boundary"
    ).add_to(m)
    
    # 2. Draw Inner Hazard Blockage Zone (Red Solid Circle)
    folium.Circle(
        location=zone_center,
        radius=hazard_radius,
        color="#E74C3C",
        weight=2,
        fill=True,
        fill_color="#E74C3C",
        fill_opacity=0.2,
        tooltip="Inner Hazard Zone (Flooded Roads / Impassable)"
    ).add_to(m)
    
    # 3. Draw Relief Camps (Green House Markers)
    for camp in camps:
        folium.Marker(
            location=[camp["latitude"], camp["longitude"]],
            popup=f"<b>{camp['name']}</b><br>Capacity: {camp['capacity']}<br>Occupancy: {camp.get('current_occupancy', 0)}",
            tooltip=f"Relief Camp: {camp['name']}",
            icon=folium.Icon(color="green", icon="home")
        ).add_to(m)
        
    # 4. Draw SOS Pings (Red/Orange if active, Grey if ignored/out-of-bounds)
    for ping in pings:
        if ping["status"] in ["dispatched", "completed"]:
            continue
        elif ping["status"] == "ignored":
            # Out of bounds ignored pings
            folium.Marker(
                location=[ping["latitude"], ping["longitude"]],
                popup=f"<b>Ping {ping['id']} [IGNORED]</b><br>Reason: Outside active Infected Zone.<br>Text: {ping['text']}",
                tooltip=f"Ignored SOS {ping['id']}",
                icon=folium.Icon(color="lightgray", icon="ban-circle")
            ).add_to(m)
        else:
            # Active pings
            color = "red" if ping["priority"] in ["critical", "high"] else "orange"
            folium.Marker(
                location=[ping["latitude"], ping["longitude"]],
                popup=f"<b>Ping {ping['id']}</b> ({ping['priority'].upper()})<br>Medical: {ping.get('medical_needs', 'none')}<br>Text: {ping['text']}",
                tooltip=f"Active SOS {ping['id']}",
                icon=folium.Icon(color=color, icon="exclamation-sign")
            ).add_to(m)
            
    # 5. Draw Predicted Silent Zones (Yellow Shaded Circles)
    for zone in silent_zones:
        folium.Circle(
            location=[zone["latitude"], zone["longitude"]],
            radius=zone["radius"],
            color="#FFD54F",
            fill=True,
            fill_color="#FFD54F",
            fill_opacity=0.3,
            popup=f"<b>Predicted Silent Zone {zone['id']}</b><br>No cellphone signals received.<br>Risk Score: {zone['risk_score']}<br>Action: Dispatch boat/drone.",
            tooltip=f"Predicted Silent Zone {zone['id']}"
        ).add_to(m)
        
    # 5.5. Grouping/clustering calculated in background (DBSCAN circles removed for map clarity)
        
    # 6. Draw Rescue Vehicle Paths (Purple for Helis, Yellow for Boats - skip approved)
    for route in routes:
        if route["status"] == "approved":
            continue
        nodes = route["route_nodes"]
        if len(nodes) >= 2:
            coords_line = [[n[1], n[0]] for n in nodes]
            color = "#8A2BE2" if route["vehicle_type"] == "heli" else "#FFD700"
            dash = "5, 5" if route["vehicle_type"] == "heli" else None
            
            folium.PolyLine(
                locations=coords_line,
                color=color,
                weight=4,
                dash_array=dash,
                popup=f"Vehicle {route['vehicle_id']} ({route['vehicle_type'].upper()}) Rescue Tour",
                tooltip=route["vehicle_id"]
            ).add_to(m)
            
    # Render map using streamlit-folium
    map_data = st_folium(m, key="tactical_map", width=900, height=550)
    
    # 7. Process clicks to trigger add/remove ping/camp or open manual form based on pallet
    if map_data and map_data.get("last_clicked"):
        click_coords = map_data["last_clicked"]
        click_key = f"{click_coords['lat']:.6f}_{click_coords['lng']:.6f}"
        
        # Check if this click has already been processed
        if st.session_state.last_processed_click != click_key:
            st.session_state.last_processed_click = click_key
            
            if click_action == "Add SOS Ping":
                import gis_engine
                dist_to_center = gis_engine.calculate_haversine_distance(
                    click_coords["lat"], click_coords["lng"],
                    zone_center[0], zone_center[1]
                )
                status = "ingested" if dist_to_center <= infected_radius else "ignored"
                new_id = f"SOS_{uuid.uuid4().hex[:6].upper()}"
                
                db.insert_pings([{
                    "id": new_id,
                    "text": f"Emergency distress request ping at Lat {click_coords['lat']:.4f}, Lon {click_coords['lng']:.4f}",
                    "latitude": click_coords["lat"],
                    "longitude": click_coords["lng"],
                    "priority": "medium",
                    "medical_needs": "none",
                    "status": status
                }])
                if status == "ignored":
                    st.toast(f"⚠️ Added ignored SOS (outside zone): {new_id}", icon="⚠️")
                else:
                    st.toast(f"📍 Ingested active SOS: {new_id}", icon="✅")
                st.rerun()
                
            elif click_action == "Add Safe House (Camp)":
                camp_id = f"camp_{uuid.uuid4().hex[:6].upper()}"
                db.insert_camps([{
                    "id": camp_id,
                    "name": f"Manual Safe House ({camp_id[-4:]})",
                    "latitude": click_coords["lat"],
                    "longitude": click_coords["lng"],
                    "capacity": 1000,
                    "current_occupancy": 0
                }])
                st.toast(f"⛺ Added Safe House: {camp_id}", icon="⛺")
                st.rerun()
                
            elif click_action == "Delete Element":
                import gis_engine
                pings_list = db.get_all_pings()
                camps_list = db.get_all_camps()
                threshold_meters = 80.0
                
                clicked_existing_ping = None
                for p in pings_list:
                    if p["status"] in ["dispatched", "completed"]:
                        continue
                    dist = gis_engine.calculate_haversine_distance(
                        click_coords["lat"], click_coords["lng"],
                        p["latitude"], p["longitude"]
                    )
                    if dist <= threshold_meters:
                        clicked_existing_ping = p
                        break
                        
                clicked_existing_camp = None
                for c in camps_list:
                    dist = gis_engine.calculate_haversine_distance(
                        click_coords["lat"], click_coords["lng"],
                        c["latitude"], c["longitude"]
                    )
                    if dist <= threshold_meters:
                        clicked_existing_camp = c
                        break
                        
                if clicked_existing_ping:
                    conn = db.get_connection()
                    cursor = conn.cursor()
                    cursor.execute("DELETE FROM pings WHERE id = ?", (clicked_existing_ping["id"],))
                    conn.commit()
                    conn.close()
                    st.toast(f"🗑️ Deleted SOS Ping: {clicked_existing_ping['id']}", icon="ℹ️")
                elif clicked_existing_camp:
                    conn = db.get_connection()
                    cursor = conn.cursor()
                    cursor.execute("DELETE FROM camps WHERE id = ?", (clicked_existing_camp["id"],))
                    conn.commit()
                    conn.close()
                    st.toast(f"🗑️ Deleted Safe House: {clicked_existing_camp['id']}", icon="ℹ️")
                else:
                    st.toast("ℹ️ No ping or camp found near click to delete.", icon="ℹ️")
                st.rerun()
                
            else: # None (Default / Inspect)
                # Open manual entry form
                st.session_state.clicked_lat = click_coords["lat"]
                st.session_state.clicked_lon = click_coords["lng"]
                st.session_state.show_add_ping_form = True
                st.rerun()

    # Form to add ping directly under the map in main layout
    if st.session_state.show_add_ping_form:
        st.write("---")
        st.warning(f"📍 New SOS Location Selected: **Lat {st.session_state.clicked_lat:.4f}, Lon {st.session_state.clicked_lon:.4f}**")
        
        col_f1, col_f2 = st.columns(2)
        with col_f1:
            ping_text = st.text_input("Distress Message Text", "Help needed! Water rising at our location.", key="click_ping_text")
        with col_f2:
            ping_priority = st.selectbox("Priority Level", ["high", "critical", "medium", "low"], key="click_ping_priority")
            ping_med = st.selectbox("Medical Urgency", ["none", "oxygen", "injury"], key="click_ping_med")
        
        col_btn1, col_btn2 = st.columns([2, 8])
        with col_btn1:
            if st.button("Insert SOS Ping", key="click_add_ping"):
                import gis_engine
                # Compute distance to center to set initial status
                dist = gis_engine.calculate_haversine_distance(
                    st.session_state.clicked_lat, 
                    st.session_state.clicked_lon, 
                    zone_center[0], 
                    zone_center[1]
                )
                status = "ingested" if dist <= infected_radius else "ignored"
                
                db.insert_pings([{
                    "id": f"SOS_{uuid.uuid4().hex[:6].upper()}",
                    "text": ping_text,
                    "latitude": st.session_state.clicked_lat,
                    "longitude": st.session_state.clicked_lon,
                    "priority": ping_priority,
                    "medical_needs": ping_med,
                    "status": status
                }])
                
                st.session_state.show_add_ping_form = False
                if status == "ignored":
                    st.success("Ping inserted but ignored (outside Infected Zone).")
                else:
                    st.success("SOS Ingested successfully inside active zones!")
                st.rerun()
                
        with col_btn2:
            if st.button("Cancel Addition", key="click_cancel_ping"):
                st.session_state.show_add_ping_form = False
                st.rerun()

with main_cols[1]:
    st.subheader("🕹️ Simulation Control Console")
    
    # Action Button 1: Ingest Live Pings
    if st.button("📡 Ingest Live Pings (Simulator)", use_container_width=True):
        # We simulate pings within the infected zone center
        # Let's override simulator center to our dynamic center
        simulator.NO_CENTER_LAT = center_lat
        simulator.NO_CENTER_LON = center_lon
        new_pings = simulator.simulate_ping_stream(count=3, delay=0.0)
        
        # GIS filter check for newly simulated pings
        import gis_engine
        for ping in new_pings:
            dist = gis_engine.calculate_haversine_distance(
                ping["latitude"], ping["longitude"], center_lat, center_lon
            )
            if dist > infected_radius:
                # Mark as ignored in DB immediately
                conn = db.get_connection()
                cursor = conn.cursor()
                cursor.execute("UPDATE pings SET status = 'ignored' WHERE id = ?", (ping["id"],))
                conn.commit()
                conn.close()
                
        st.success(f"Generated and ingested {len(new_pings)} live emergency pings into SQLite!")
        st.rerun()
        
    # Action Button 2: Run Command Center (LangGraph)
    if st.button("🤖 Trigger Command Center Node Trace (LangGraph)", use_container_width=True):
        with st.spinner("Executing State Machine Loops..."):
            try:
                # Fetch all pings to pass
                current_sqlite_pings = db.get_all_pings()
                
                # Construct starting state dynamically
                starting_state = {
                    "messages": [HumanMessage(content="Command Center Alert: Update memory, validate threat zones, and calculate rescue dispatch immediately.")],
                    "current_mode": "RESCUE",
                    "next_agent": "planner",
                    "unstructured_pings": current_sqlite_pings,
                    "active_hazard_polygons": [], # Determined dynamically by inner radius
                    "proposed_routes": [],
                    "rescue_clusters": [],
                    "vehicle_routes": [],
                    "wiki_filepath": "./wiki",
                    "confidence_score": 1.0,
                    "human_approved": False,
                    "feedback": "",
                    "hazard_radius": float(hazard_radius),
                    "infected_radius": float(infected_radius),
                    "center_coords": (float(center_lat), float(center_lon))
                }
                
                # Clear wiki files before running trace to force compiler to sync fresh pings
                wiki_dir = "./wiki"
                if os.path.exists(wiki_dir):
                    for f in os.listdir(wiki_dir):
                        if f in ["people.md", "hazards.md", "routing.md", "logistics.md", "changelog.md"]:
                            try:
                                os.remove(os.path.join(wiki_dir, f))
                            except Exception:
                                pass

                # Execute LangGraph engine in-process
                final_output = aegis_command_center.invoke(starting_state)
                st.success("LangGraph Workflow Completed successfully! State memory synchronized.")
                st.rerun()
            except Exception as e:
                st.error(f"Execution Error: {e}")
                
    st.write("---")
    
    # Human-In-The-Loop Approval console
    st.subheader("🤝 HITL Verification Protocols")
    if routes:
        st.info("System Routing calculated. Confidence Score: **1.0**.")
        routes_data = []
        for r in routes:
            routes_data.append({
                "Vehicle": r["vehicle_id"],
                "Type": r["vehicle_type"].upper(),
                "Rescue Capacity": r["passenger_count"],
                "Status": r["status"]
            })
        st.table(routes_data)
        
        col_approve, col_reject = st.columns(2)
        with col_approve:
            if st.button("✔️ Approve Dispatch", use_container_width=True):
                conn = db.get_connection()
                cursor = conn.cursor()
                cursor.execute("UPDATE routes SET status = 'approved'")
                cursor.execute("UPDATE pings SET status = 'dispatched' WHERE status = 'routed'")
                conn.commit()
                conn.close()
                st.success("Rescue dispatches approved! Deploying SDRF.")
                st.rerun()
        with col_reject:
            if st.button("❌ Reject / Reroute", use_container_width=True):
                db.clear_routes()
                st.warning("Dispatches rejected. Recalculating graphs...")
                st.rerun()
    else:
        st.write("No active vehicle rescue paths awaiting verification.")

    st.write("---")
    
    if st.button("🧹 Reset System Databases", use_container_width=True):
        db.init_db(force=True)
        # Clear wiki files
        wiki_dir = "./wiki"
        if os.path.exists(wiki_dir):
            for f in os.listdir(wiki_dir):
                os.remove(os.path.join(wiki_dir, f))
        st.success("All operational databases and Obsidian Wiki directories purged.")
        st.rerun()

st.write("---")

# Karpathy-style Obsidian Markdown Wiki Reader Panel
st.subheader("📚 Live State Memory: Andrej Karpathy LLM Wiki")
wiki_tabs = st.tabs(["People Directory", "Hazard Zones Tracker", "Logistics Registry", "System Changelog"])

wiki_dir = "./wiki"

def load_wiki_file(filename: str) -> str:
    path = os.path.join(wiki_dir, filename)
    if os.path.exists(path):
        with open(path, "r") as f:
            return f.read()
    return f"Wiki file `{filename}` does not exist yet. Run the LangGraph simulation to compile."

with wiki_tabs[0]:
    st.markdown(load_wiki_file("people.md"))
with wiki_tabs[1]:
    st.markdown(load_wiki_file("hazards.md"))
with wiki_tabs[2]:
    st.markdown(load_wiki_file("logistics.md"))
with wiki_tabs[3]:
    st.markdown(load_wiki_file("changelog.md"))
