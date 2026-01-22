from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"

GRAPH_WALK_PATH = Path(
    os.getenv("GRAPH_WALK_PATH", DATA_DIR / "shanghai_walk_graph.gpickle")
)
GRAPH_DRIVE_PATH = Path(
    os.getenv("GRAPH_DRIVE_PATH", DATA_DIR / "shanghai_drive_graph.gpickle")
)

CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "900"))
CACHE_MAX_ITEMS = int(os.getenv("CACHE_MAX_ITEMS", "256"))

DEFAULT_RUNS = int(os.getenv("DEFAULT_RUNS", "3000"))
MAX_RUNS = int(os.getenv("MAX_RUNS", "20000"))

SPEED_WALK_M_PER_MIN = float(os.getenv("SPEED_WALK_M_PER_MIN", "80"))
SPEED_DRIVE_M_PER_MIN = float(os.getenv("SPEED_DRIVE_M_PER_MIN", "400"))
SPEED_TRANSIT_M_PER_MIN = float(os.getenv("SPEED_TRANSIT_M_PER_MIN", "300"))
MAX_MINUTES = int(os.getenv("MAX_MINUTES", "480"))
MEET_DISTANCE_M = float(os.getenv("MEET_DISTANCE_M", "100"))

POI_LAT = float(os.getenv("POI_LAT", "31.2234"))
POI_LNG = float(os.getenv("POI_LNG", "121.4450"))

EAGER_LOAD_GRAPHS = os.getenv("EAGER_LOAD_GRAPHS", "0") == "1"
