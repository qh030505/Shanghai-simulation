from __future__ import annotations

import argparse
from pathlib import Path

import networkx as nx
import osmnx as ox
import pandas as pd
from pyrosm import OSM


def build_graph(input_path: Path, output_path: Path, network_type: str) -> None:
    if not input_path.exists():
        raise FileNotFoundError(f"Missing input PBF: {input_path}")

    osm = OSM(str(input_path))
    nodes, edges = osm.get_network(network_type=network_type, nodes=True)

    if nodes.index.name is None and "id" in nodes.columns:
        nodes = nodes.set_index("id")
    if not nodes.index.is_unique:
        nodes = nodes[~nodes.index.duplicated(keep="first")]

    if "x" not in nodes.columns or "y" not in nodes.columns:
        if "lon" in nodes.columns and "lat" in nodes.columns:
            nodes = nodes.copy()
            nodes["x"] = nodes["lon"]
            nodes["y"] = nodes["lat"]
        else:
            raise ValueError("Nodes must contain x/y or lon/lat columns")

    if isinstance(edges.index, pd.MultiIndex):
        edges = edges.reset_index()

    if "u" in edges.columns and "v" in edges.columns:
        edges = edges.copy()
        edges["key"] = edges.groupby(["u", "v"]).cumcount()
        edges = edges.set_index(["u", "v", "key"])
    else:
        raise ValueError("Edges must contain u/v columns to build a MultiIndex")

    graph = ox.graph_from_gdfs(nodes, edges)
    graph = ox.distance.add_edge_lengths(graph)

    for node_id, data in graph.nodes(data=True):
        data["lon"] = data.get("x")
        data["lat"] = data.get("y")

    graph = ox.project_graph(graph)
    graph = nx.Graph(graph)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.suffix.lower() == ".graphml":
        ox.save_graphml(graph, output_path)
    else:
        nx.readwrite.gpickle.write_gpickle(graph, output_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build Shanghai graphs from OSM PBF")
    parser.add_argument(
        "--input",
        default="data/shanghai.osm.pbf",
        help="Path to shanghai.osm.pbf",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Deprecated alias for --walk-output",
    )
    parser.add_argument(
        "--walk-output",
        default="data/shanghai_walk_graph.gpickle",
        help="Output walking graph file (.gpickle or .graphml)",
    )
    parser.add_argument(
        "--drive-output",
        default="data/shanghai_drive_graph.gpickle",
        help="Output driving graph file (.gpickle or .graphml)",
    )
    args = parser.parse_args()

    walk_output = Path(args.output) if args.output else Path(args.walk_output)
    drive_output = Path(args.drive_output)

    build_graph(Path(args.input), walk_output, "walking")
    build_graph(Path(args.input), drive_output, "driving")
