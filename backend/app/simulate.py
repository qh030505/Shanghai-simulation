from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import numpy as np

from .config import MAX_MINUTES, MEET_DISTANCE_M, POI_LAT, POI_LNG
from .graph import GraphData


@dataclass
class WalkerState:
    edge_u: int
    edge_v: int | None
    offset: float
    prev_node: int | None


@dataclass
class Segment:
    start: tuple[float, float]
    end: tuple[float, float]
    duration_min: float


def dist2(a: tuple[float, float], b: tuple[float, float]) -> float:
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def interpolate(
    graph_data: GraphData, u: int, v: int, offset: float, length: float
) -> tuple[float, float]:
    if length <= 0:
        return graph_data.node_xy[u]
    ux, uy = graph_data.node_xy[u]
    vx, vy = graph_data.node_xy[v]
    ratio = max(0.0, min(1.0, offset / length))
    return (ux + (vx - ux) * ratio, uy + (vy - uy) * ratio)


def state_xy(state: WalkerState, graph_data: GraphData) -> tuple[float, float]:
    if state.edge_v is None or state.offset <= 0:
        return graph_data.node_xy[state.edge_u]
    length = graph_data.edge_len[_edge_key(state.edge_u, state.edge_v)]
    return interpolate(graph_data, state.edge_u, state.edge_v, state.offset, length)


def _edge_key(u: int, v: int) -> tuple[int, int]:
    return (u, v) if u <= v else (v, u)


def _weighted_choice(
    candidates: list[tuple[int, float]], weights: list[float], rng: np.random.Generator
) -> tuple[int, float]:
    total = float(sum(weights))
    if total <= 0:
        return candidates[int(rng.random() * len(candidates))]
    target = rng.random() * total
    acc = 0.0
    for candidate, weight in zip(candidates, weights):
        acc += weight
        if acc >= target:
            return candidate
    return candidates[-1]


def _select_next_neighbor(
    state: WalkerState,
    graph_data: GraphData,
    mode: str,
    target_xy: tuple[float, float] | None,
    rng: np.random.Generator,
) -> tuple[int, float] | None:
    neighbors = graph_data.adj.get(state.edge_u, [])
    if not neighbors:
        return None

    candidates = neighbors
    if state.prev_node is not None and len(neighbors) > 1:
        filtered = [item for item in neighbors if item[0] != state.prev_node]
        if filtered:
            candidates = filtered

    if mode == "random" or target_xy is None:
        return candidates[int(rng.random() * len(candidates))]

    current_xy = graph_data.node_xy[state.edge_u]
    current_dist = dist2(current_xy, target_xy)
    weights = []
    for neighbor, _length in candidates:
        neighbor_dist = dist2(graph_data.node_xy[neighbor], target_xy)
        weights.append(2.0 if neighbor_dist < current_dist else 1.0)

    return _weighted_choice(candidates, weights, rng)


def advance_minute(
    state: WalkerState,
    graph_data: GraphData,
    mode: str,
    target_xy: tuple[float, float] | None,
    speed_m_per_min: float,
    rng: np.random.Generator,
) -> list[Segment]:
    segments: list[Segment] = []
    remaining = speed_m_per_min
    moved = 0.0

    while remaining > 1e-6:
        if state.edge_v is None:
            choice = _select_next_neighbor(state, graph_data, mode, target_xy, rng)
            if choice is None:
                break
            state.edge_v = choice[0]

        key = _edge_key(state.edge_u, state.edge_v)
        edge_length = graph_data.edge_len.get(key, 0.0)
        if edge_length <= 1e-6:
            state.prev_node = state.edge_u
            state.edge_u = state.edge_v
            state.edge_v = None
            state.offset = 0.0
            continue

        max_move = edge_length - state.offset
        if max_move <= 1e-6:
            state.prev_node = state.edge_u
            state.edge_u = state.edge_v
            state.edge_v = None
            state.offset = 0.0
            continue

        move = remaining if remaining < max_move else max_move
        start_xy = interpolate(graph_data, state.edge_u, state.edge_v, state.offset, edge_length)
        state.offset += move
        end_xy = interpolate(graph_data, state.edge_u, state.edge_v, state.offset, edge_length)
        duration = move / speed_m_per_min
        if duration > 0:
            segments.append(Segment(start=start_xy, end=end_xy, duration_min=duration))
        remaining -= move
        moved += move

        if abs(state.offset - edge_length) <= 1e-6:
            state.prev_node = state.edge_u
            state.edge_u = state.edge_v
            state.edge_v = None
            state.offset = 0.0

    if moved < speed_m_per_min:
        pos = state_xy(state, graph_data)
        remaining_duration = (speed_m_per_min - moved) / speed_m_per_min
        if remaining_duration > 0:
            segments.append(Segment(start=pos, end=pos, duration_min=remaining_duration))

    return segments


def _segments_clean(segments: Iterable[Segment]) -> list[Segment]:
    return [segment for segment in segments if segment.duration_min > 1e-9]


def _min_distance_moving(
    a0: tuple[float, float],
    a1: tuple[float, float],
    b0: tuple[float, float],
    b1: tuple[float, float],
    dt: float,
) -> tuple[float, float, tuple[float, float], tuple[float, float]]:
    if dt <= 0:
        return float("inf"), 0.0, a0, b0
    va = ((a1[0] - a0[0]) / dt, (a1[1] - a0[1]) / dt)
    vb = ((b1[0] - b0[0]) / dt, (b1[1] - b0[1]) / dt)
    r0 = (a0[0] - b0[0], a0[1] - b0[1])
    v = (va[0] - vb[0], va[1] - vb[1])
    v2 = v[0] ** 2 + v[1] ** 2
    if v2 <= 1e-12:
        t = 0.0
    else:
        t = -(r0[0] * v[0] + r0[1] * v[1]) / v2
        if t < 0.0:
            t = 0.0
        elif t > dt:
            t = dt
    pa = (a0[0] + va[0] * t, a0[1] + va[1] * t)
    pb = (b0[0] + vb[0] * t, b0[1] + vb[1] * t)
    dist = ((pa[0] - pb[0]) ** 2 + (pa[1] - pb[1]) ** 2) ** 0.5
    return dist, t, pa, pb


def paths_meet(
    segments_a: list[Segment],
    segments_b: list[Segment],
    threshold: float,
) -> tuple[bool, float, tuple[float, float] | None]:
    segments_a = _segments_clean(segments_a)
    segments_b = _segments_clean(segments_b)
    if not segments_a or not segments_b:
        return False, 0.0, None

    i = 0
    j = 0
    t_elapsed = 0.0

    current_a = segments_a[0]
    current_b = segments_b[0]
    pos_a = current_a.start
    pos_b = current_b.start
    rem_a = current_a.duration_min
    rem_b = current_b.duration_min

    while i < len(segments_a) and j < len(segments_b):
        dt = rem_a if rem_a < rem_b else rem_b
        a_end = (
            pos_a[0] + (current_a.end[0] - current_a.start[0]) * (dt / current_a.duration_min),
            pos_a[1] + (current_a.end[1] - current_a.start[1]) * (dt / current_a.duration_min),
        )
        b_end = (
            pos_b[0] + (current_b.end[0] - current_b.start[0]) * (dt / current_b.duration_min),
            pos_b[1] + (current_b.end[1] - current_b.start[1]) * (dt / current_b.duration_min),
        )

        dist, t_min, pa, pb = _min_distance_moving(pos_a, a_end, pos_b, b_end, dt)
        if dist <= threshold:
            meet_point = ((pa[0] + pb[0]) / 2.0, (pa[1] + pb[1]) / 2.0)
            return True, t_elapsed + t_min, meet_point

        pos_a = a_end
        pos_b = b_end
        rem_a -= dt
        rem_b -= dt
        t_elapsed += dt

        if rem_a <= 1e-9:
            i += 1
            if i < len(segments_a):
                current_a = segments_a[i]
                pos_a = current_a.start
                rem_a = current_a.duration_min

        if rem_b <= 1e-9:
            j += 1
            if j < len(segments_b):
                current_b = segments_b[j]
                pos_b = current_b.start
                rem_b = current_b.duration_min

    return False, t_elapsed, None


def build_hotspots(
    graph_data: GraphData, points_xy: list[tuple[float, float]], max_points: int = 20
) -> list[dict[str, float | int]]:
    if not points_xy:
        return []

    buckets: dict[tuple[float, float], int] = {}
    for x, y in points_xy:
        lng, lat = graph_data.to_latlon.transform(x, y)
        key = (round(lat, 4), round(lng, 4))
        buckets[key] = buckets.get(key, 0) + 1

    top = sorted(buckets.items(), key=lambda item: item[1], reverse=True)[:max_points]
    return [
        {"lat": lat, "lng": lng, "count": count}
        for (lat, lng), count in top
    ]


def simulate_walks(
    graph_data: GraphData,
    a_node: int,
    b_node: int,
    mode: str,
    speed_m_per_min: float,
    runs: int,
    seed: int | None,
) -> dict[str, float | int | None | list[dict[str, float | int]]]:
    rng = np.random.default_rng(seed)
    meet_times: list[float] = []
    meet_points: list[tuple[float, float]] = []
    poi_xy = graph_data.to_proj.transform(POI_LNG, POI_LAT)

    for _ in range(runs):
        state_a = WalkerState(edge_u=a_node, edge_v=None, offset=0.0, prev_node=None)
        state_b = WalkerState(edge_u=b_node, edge_v=None, offset=0.0, prev_node=None)

        for minute in range(MAX_MINUTES):
            target_a: tuple[float, float] | None = None
            target_b: tuple[float, float] | None = None
            if mode == "toward_each_other":
                target_a = state_xy(state_b, graph_data)
                target_b = state_xy(state_a, graph_data)
            elif mode == "toward_poi":
                target_a = poi_xy
                target_b = poi_xy

            segments_a = advance_minute(
                state_a, graph_data, mode, target_a, speed_m_per_min, rng
            )
            segments_b = advance_minute(
                state_b, graph_data, mode, target_b, speed_m_per_min, rng
            )
            met, t_in_min, meet_xy = paths_meet(segments_a, segments_b, MEET_DISTANCE_M)
            if met:
                meet_times.append(minute + t_in_min)
                if meet_xy is not None:
                    meet_points.append(meet_xy)
                break

    meet_prob = len(meet_times) / runs if runs > 0 else 0.0
    avg_minutes = float(np.mean(meet_times)) if meet_times else None

    return {
        "meet_prob": meet_prob,
        "avg_minutes": avg_minutes,
        "hotspots": build_hotspots(graph_data, meet_points),
    }
