from __future__ import annotations

from shapely.geometry import Point

from parksolver.models import Layout


def aisle_connectivity_graph(layout: Layout, tolerance: float = 0.25) -> dict[str, list[str]]:
    graph = {aisle.id: [] for aisle in layout.aisles}
    for i, a in enumerate(layout.aisles):
        for b in layout.aisles[i + 1:]:
            if a.polygon.distance(b.polygon) <= tolerance or a.polygon.intersects(b.polygon):
                graph[a.id].append(b.id)
                graph[b.id].append(a.id)
    return graph


def paths_from_entries(layout: Layout, entries: list[dict]) -> dict[str, list[str]]:
    if not layout.aisles:
        return {}
    result: dict[str, list[str]] = {}
    for idx, entry in enumerate(entries or [{"point": list(layout.aisles[0].polygon.centroid.coords)[0]}]):
        pt = Point(entry["point"][0], entry["point"][1])
        nearest = min(layout.aisles, key=lambda a: a.polygon.distance(pt))
        result[nearest.id] = [nearest.id]
    return result
