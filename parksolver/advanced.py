from __future__ import annotations

from dataclasses import replace
from typing import Callable

from parksolver.models import Layout


def build_garage_levels(layout: Layout, levels: int) -> list[Layout]:
    return [replace(layout, site_name=f"{layout.site_name} L{level}") for level in range(1, levels + 1)]


def parking_ratio(layout: Layout, building_area_sqft: float | None = None) -> float | None:
    if not building_area_sqft:
        return None
    return layout.total_stalls / (building_area_sqft / 1000.0)


def flag_steep_stalls(layout: Layout, slope_fn: Callable[[float, float], float], threshold_pct: float = 5.0) -> list[dict]:
    flagged = []
    for stall in layout.stalls:
        x, y = stall.centroid
        slope = float(slope_fn(x, y))
        if slope > threshold_pct:
            flagged.append({"id": stall.id, "slope_pct": slope})
    return flagged
