# AEGIS - Autonomous Emergency GIS & Logistics Command Center

AEGIS is an autonomous command center application that manages emergency SOS signals, performs spatial clustering, determines hazard areas, plans vehicle routing, and optimizes resource dispatch during crisis scenarios.

## Features

- **Multi-Agent Orchestration**: Agent-based routing and planning workflows.
- **GIS Engine**: Advanced spatial analysis, DBSCAN clustering, and hazard zone evaluation.
- **Logistics & Pathfinding**: Network routing using OpenStreetMap network graphs (e.g., New Orleans area drive graph).
- **Interactive UI/Dashboard**: Map interface to add SOS signals, position safe houses, visualize active routing, and approve dispatch actions.
- **Wiki Integration**: Automatic logging and generation of human-readable documentation for people, hazards, routing, logistics, and changelogs.

## Getting Started

1. Set up your environment variables (e.g., Groq/OpenAI keys) in a `.env` file.
2. Install the requirements:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the development server or command center:
   ```bash
   python app.py
   ```
