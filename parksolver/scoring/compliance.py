from __future__ import annotations

import math

from parksolver.config import ParkingConfig
from parksolver.models import Layout


def required_ada_count(total_stalls: int, config: ParkingConfig) -> int:
    return math.ceil(total_stalls * config.ratios.ada_min_pct / 100)


def required_ev_count(total_stalls: int, config: ParkingConfig) -> int:
    return math.ceil(total_stalls * config.ratios.ev_min_pct / 100)


def ada_compliance_score(layout: Layout, config: ParkingConfig) -> float:
    required = required_ada_count(layout.total_stalls, config)
    if required == 0:
        return 1.0
    actual = sum(1 for stall in layout.stalls if stall.type == "ada")
    return min(1.0, actual / required)
