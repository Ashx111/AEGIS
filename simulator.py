# simulator.py
import random
import time
import uuid
import db

# Core coordinates for New Orleans, LA
NO_CENTER_LAT = 29.9511
NO_CENTER_LON = -90.0715

# Templates for simulated SOS text messages
SOS_TEMPLATES = [
    {"text": "Trapped in house with high water. Need immediate evacuation. Location: near Caesars Superdome.", "medical": "none", "priority": "high"},
    {"text": "Severe flooding on ground floor. Elderly grandmother needs oxygen support. Please help!", "medical": "oxygen", "priority": "critical"},
    {"text": "Water rising rapidly. Trapped on the roof of our home. Three kids here.", "medical": "none", "priority": "high"},
    {"text": "Injured leg, cannot walk. House flooded. Near the Convention Center.", "medical": "injury", "priority": "critical"},
    {"text": "Stuck in building. Water is waist-deep. No power or clean water.", "medical": "none", "priority": "medium"},
    {"text": "Need extraction. Flooded roads, car submerged. St. Charles Ave.", "medical": "none", "priority": "medium"}
]

def generate_single_ping() -> dict:
    """Generates a single randomized SOS ping around New Orleans center."""
    template = random.choice(SOS_TEMPLATES)
    # Add minor random offset to center coords (within ~2km)
    lat_offset = random.uniform(-0.015, 0.015)
    lon_offset = random.uniform(-0.015, 0.015)
    
    ping_id = f"SOS_{uuid.uuid4().hex[:6].upper()}"
    
    return {
        "id": ping_id,
        "text": template["text"],
        "latitude": NO_CENTER_LAT + lat_offset,
        "longitude": NO_CENTER_LON + lon_offset,
        "priority": template["priority"],
        "medical_needs": template["medical"],
        "status": "ingested"
    }

def simulate_ping_stream(count: int = 5, delay: float = 1.0):
    """Generates a stream of pings, printing and inserting them into the database."""
    print(f"Simulating ping ingestion stream: generating {count} pings...")
    pings = []
    for _ in range(count):
        ping = generate_single_ping()
        pings.append(ping)
        print(f"-> Generated [{ping['priority'].upper()}] {ping['id']}: '{ping['text'][:40]}...' at ({ping['latitude']:.4f}, {ping['longitude']:.4f})")
        if delay > 0:
            time.sleep(delay)
            
    # Ingest into SQLite database
    db.insert_pings(pings)
    print(f"Ingested {count} pings into database: aegis_operational.db")
    return pings

if __name__ == "__main__":
    db.init_db(force=True)
    simulate_ping_stream(count=5, delay=0.5)
