from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import networkx as nx
import osmnx as ox
from pyproj import Transformer


@dataclass
class GraphData:
    graph: nx.Graph
    adj: dict[int, list[tuple[int, float]]]
    edge_len: dict[tuple[int, int], float]
    node_xy: dict[int, tuple[float, float]]
    node_latlon: dict[int, tuple[float, float]]
    to_proj: Transformer
    to_latlon: Transformer
    crs: Any


def load_graph(graph_path: Path) -> GraphData:
    if not graph_path.exists():
        raise FileNotFoundError(
            f"Graph file not found at {graph_path}. Run scripts/build_graph.py first."
        )

    if graph_path.suffix.lower() == ".graphml":
        graph = ox.load_graphml(graph_path)
    else:
        graph = nx.read_gpickle(graph_path)

    if not isinstance(graph, nx.Graph):
        graph = nx.Graph(graph)

    node_xy: dict[int, tuple[float, float]] = {}
    node_latlon: dict[int, tuple[float, float]] = {}
    for node_id, data in graph.nodes(data=True):
        x = float(data.get("x"))
        y = float(data.get("y"))
        node_xy[node_id] = (x, y)
        lat = data.get("lat", None)
        lon = data.get("lon", None)
        if lat is None or lon is None:
            node_latlon[node_id] = (float(data.get("y")), float(data.get("x")))
        else:
            node_latlon[node_id] = (float(lat), float(lon))

    edge_len: dict[tuple[int, int], float] = {}
    for u, v, data in graph.edges(data=True):
        length = float(data.get("length", 0.0))
        if length <= 0:
            ux, uy = node_xy[u]
            vx, vy = node_xy[v]
            length = ((ux - vx) ** 2 + (uy - vy) ** 2) ** 0.5
        key = (u, v) if u <= v else (v, u)
        existing = edge_len.get(key)
        if existing is None or length < existing:
            edge_len[key] = length

    adj: dict[int, list[tuple[int, float]]] = {node_id: [] for node_id in graph.nodes}
    for (u, v), length in edge_len.items():
        adj[u].append((v, length))
        adj[v].append((u, length))

    crs = graph.graph.get("crs", "EPSG:4326")
    to_proj = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    to_latlon = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)

    return GraphData(
        graph=graph,
        adj=adj,
        edge_len=edge_len,
        node_xy=node_xy,
        node_latlon=node_latlon,
        to_proj=to_proj,
        to_latlon=to_latlon,
        crs=crs,
    )


def snap_to_node(graph_data: GraphData, lat: float, lng: float) -> int:
    x, y = graph_data.to_proj.transform(lng, lat)
    return int(ox.distance.nearest_nodes(graph_data.graph, x, y))
