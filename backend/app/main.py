from __future__ import annotations

from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .cache import TTLCache
from .config import (
    CACHE_MAX_ITEMS,
    CACHE_TTL_SECONDS,
    DEFAULT_RUNS,
    GRAPH_DRIVE_PATH,
    GRAPH_WALK_PATH,
    MAX_RUNS,
    SPEED_DRIVE_M_PER_MIN,
    SPEED_TRANSIT_M_PER_MIN,
    SPEED_WALK_M_PER_MIN,
    EAGER_LOAD_GRAPHS,
)
from .graph import GraphData, load_graph, snap_to_node
from .simulate import simulate_walks

app = FastAPI(title="Shanghai Encounter Simulator")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

graph_data_by_transport: dict[str, GraphData] = {}
cache = TTLCache(ttl_seconds=CACHE_TTL_SECONDS, max_items=CACHE_MAX_ITEMS)


class Point(BaseModel):
    lat: float
    lng: float


class SimRequest(BaseModel):
    a: Point
    b: Point
    transport: Literal["walk", "drive", "transit"] = "walk"
    mode: Literal["random", "toward_each_other", "toward_poi"] = "random"
    runs: int = Field(default=DEFAULT_RUNS, ge=1, le=MAX_RUNS)
    seed: int | None = None


@app.on_event("startup")
def _load_graph() -> None:
    if not EAGER_LOAD_GRAPHS:
        return
    if GRAPH_WALK_PATH.exists():
        graph_data_by_transport["walk"] = load_graph(GRAPH_WALK_PATH)
    if GRAPH_DRIVE_PATH.exists():
        graph_data_by_transport["drive"] = load_graph(GRAPH_DRIVE_PATH)
        graph_data_by_transport["transit"] = graph_data_by_transport["drive"]


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def _round_point(point: Point) -> tuple[float, float]:
    return (round(point.lat, 4), round(point.lng, 4))


def _cache_key(request: SimRequest) -> str:
    a_key = _round_point(request.a)
    b_key = _round_point(request.b)
    seed_key = request.seed if request.seed is not None else "none"
    return f"{a_key}-{b_key}-{request.transport}-{request.mode}-{request.runs}-{seed_key}"


def _get_transport_settings(transport: str) -> tuple[GraphData, float]:
    graph_paths = {
        "walk": GRAPH_WALK_PATH,
        "drive": GRAPH_DRIVE_PATH,
        "transit": GRAPH_DRIVE_PATH,
    }
    speeds = {
        "walk": SPEED_WALK_M_PER_MIN,
        "drive": SPEED_DRIVE_M_PER_MIN,
        "transit": SPEED_TRANSIT_M_PER_MIN,
    }

    if transport not in graph_paths:
        raise HTTPException(status_code=400, detail="Unsupported transport type")

    if transport in graph_data_by_transport:
        return graph_data_by_transport[transport], speeds[transport]

    graph_path = graph_paths[transport]
    if not graph_path.exists():
        raise HTTPException(
            status_code=400,
            detail=f"Graph for transport '{transport}' not found. Run build_graph.py first.",
        )

    graph = load_graph(graph_path)
    graph_data_by_transport[transport] = graph
    if transport == "drive":
        graph_data_by_transport.setdefault("transit", graph)
    if transport == "transit":
        graph_data_by_transport.setdefault("drive", graph)
    return graph, speeds[transport]


@app.post("/api/simulate")
def simulate(request: SimRequest) -> dict[str, float | int | None | list[dict[str, float | int]]]:
    if request.runs > MAX_RUNS:
        raise HTTPException(status_code=400, detail="runs exceeds MAX_RUNS")

    graph_data, speed_m_per_min = _get_transport_settings(request.transport)

    key = _cache_key(request)
    cached = cache.get(key)
    if cached is not None:
        return cached

    a_node = snap_to_node(graph_data, request.a.lat, request.a.lng)
    b_node = snap_to_node(graph_data, request.b.lat, request.b.lng)

    result = simulate_walks(
        graph_data=graph_data,
        a_node=a_node,
        b_node=b_node,
        mode=request.mode,
        speed_m_per_min=speed_m_per_min,
        runs=request.runs,
        seed=request.seed,
    )

    cache.set(key, result)
    return result
