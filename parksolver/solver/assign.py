from __future__ import annotations

import math
from shapely.geometry import Point

from parksolver.config import ParkingConfig
from parksolver.models import Stall
from parksolver.scoring.compliance import required_ada_count, required_ev_count


def _entry_point(entry: dict) -> Point | None:
    point = entry.get("point") if entry else None
    if point and len(point) >= 2:
        return Point(point[0], point[1])
    return None


def assign_types(stalls: list[Stall], config: ParkingConfig, entries: list[dict] | None = None) -> list[Stall]:
    total = len(stalls)
    ada_required = required_ada_count(total, config)
    ev_required = required_ev_count(total, config)
    compact_target = min(config.ratios.compact_target_pct, config.ratios.compact_max_pct)
    compact_required = math.floor(total * compact_target / 100)

    entry_points = [p for p in (_entry_point(e) for e in (entries or [])) if p is not None]
    if entry_points:
        ordered = sorted(stalls, key=lambda s: min(s.polygon.centroid.distance(p) for p in entry_points))
    else:
        ordered = sorted(stalls, key=lambda s: (s.stripe, s.row, s.id))

    for stall in ordered:
        stall.type = "standard"
    for stall in ordered[:ada_required]:
        stall.type = "ada"
    cursor = ada_required
    for stall in ordered[cursor:cursor + ev_required]:
        stall.type = "ev"
    cursor += ev_required
    for stall in ordered[cursor:cursor + compact_required]:
        stall.type = "compact"
    return stalls
