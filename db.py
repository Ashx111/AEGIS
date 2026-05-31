# db.py
import sqlite3
import json
import os
from typing import Dict, Any, List

DB_PATH = "aegis_operational.db"

def get_connection():
    """Returns a connection to the SQLite database."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db(force: bool = False):
    """Initializes the database schema. Drops tables if force=True."""
    if force and os.path.exists(DB_PATH):
        try:
            os.remove(DB_PATH)
        except Exception as e:
            print(f"Error removing old DB: {e}")

    conn = get_connection()
    cursor = conn.cursor()

    # 1. Pings table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS pings (
        id TEXT PRIMARY KEY,
        text TEXT,
        latitude REAL,
        longitude REAL,
        priority TEXT DEFAULT 'medium',
        medical_needs TEXT DEFAULT 'none',
        status TEXT DEFAULT 'ingested',
        cluster_id INTEGER DEFAULT -1,
        sms_draft TEXT
    )
    """)

    # 2. Relief Camps table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS camps (
        id TEXT PRIMARY KEY,
        name TEXT,
        latitude REAL,
        longitude REAL,
        capacity INTEGER,
        current_occupancy INTEGER DEFAULT 0
    )
    """)

    # 3. Vehicle Routes table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS routes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        vehicle_id TEXT,
        vehicle_type TEXT,
        route_nodes TEXT, -- JSON string of coordinates or node IDs
        status TEXT DEFAULT 'pending',
        passenger_count INTEGER DEFAULT 0
    )
    """)

    # 4. Silent Zones table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS silent_zones (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        latitude REAL,
        longitude REAL,
        radius REAL,
        risk_score REAL
    )
    """)

    conn.commit()
    conn.close()
    print("SQLite Database initialized successfully.")

# Helper CRUD functions
def insert_pings(pings_list: List[Dict[str, Any]]):
    conn = get_connection()
    cursor = conn.cursor()
    for ping in pings_list:
        cursor.execute("""
        INSERT INTO pings (id, text, latitude, longitude, priority, medical_needs, status, cluster_id, sms_draft)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            text = excluded.text,
            latitude = excluded.latitude,
            longitude = excluded.longitude,
            priority = excluded.priority,
            medical_needs = excluded.medical_needs,
            status = excluded.status,
            cluster_id = excluded.cluster_id,
            sms_draft = excluded.sms_draft
        """, (
            ping['id'],
            ping.get('text', ''),
            ping.get('latitude', 0.0),
            ping.get('longitude', 0.0),
            ping.get('priority', 'medium'),
            ping.get('medical_needs', 'none'),
            ping.get('status', 'ingested'),
            ping.get('cluster_id', -1),
            ping.get('sms_draft', '')
        ))
    conn.commit()
    conn.close()

def get_all_pings() -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM pings")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_active_pings() -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM pings WHERE status NOT IN ('ignored', 'dispatched', 'completed')")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def insert_camps(camps_list: List[Dict[str, Any]]):
    conn = get_connection()
    cursor = conn.cursor()
    for camp in camps_list:
        cursor.execute("""
        INSERT INTO camps (id, name, latitude, longitude, capacity, current_occupancy)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            name = excluded.name,
            latitude = excluded.latitude,
            longitude = excluded.longitude,
            capacity = excluded.capacity,
            current_occupancy = excluded.current_occupancy
        """, (
            camp['id'],
            camp['name'],
            camp['latitude'],
            camp['longitude'],
            camp['capacity'],
            camp.get('current_occupancy', 0)
        ))
    conn.commit()
    conn.close()

def get_all_camps() -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM camps")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def insert_routes(routes_list: List[Dict[str, Any]]):
    conn = get_connection()
    cursor = conn.cursor()
    for route in routes_list:
        route_nodes_str = json.dumps(route.get('route_nodes', []))
        cursor.execute("""
        INSERT INTO routes (vehicle_id, vehicle_type, route_nodes, status, passenger_count)
        VALUES (?, ?, ?, ?, ?)
        """, (
            route['vehicle_id'],
            route.get('vehicle_type', 'boat'),
            route_nodes_str,
            route.get('status', 'pending'),
            route.get('passenger_count', 0)
        ))
    conn.commit()
    conn.close()

def get_all_routes() -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM routes")
    rows = cursor.fetchall()
    conn.close()
    routes = []
    for row in rows:
        d = dict(row)
        d['route_nodes'] = json.loads(d['route_nodes']) if d['route_nodes'] else []
        routes.append(d)
    return routes

def clear_routes():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM routes")
    conn.commit()
    conn.close()

def insert_silent_zones(zones_list: List[Dict[str, Any]]):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM silent_zones") # Reset silent zones
    for zone in zones_list:
        cursor.execute("""
        INSERT INTO silent_zones (latitude, longitude, radius, risk_score)
        VALUES (?, ?, ?, ?)
        """, (
            zone['latitude'],
            zone['longitude'],
            zone['radius'],
            zone['risk_score']
        ))
    conn.commit()
    conn.close()

def get_all_silent_zones() -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM silent_zones")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

if __name__ == "__main__":
    init_db(force=True)
