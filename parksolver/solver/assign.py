from __future__ import annotations

from parksolver.config import ParkingConfig
from parksolver.models import Stall
from parksolver.scoring.compliance import required_ada_count, required_ev_count


def assign_types(stalls: list[Stall], config: ParkingConfig, entries: list[dict] | None = None) -> list[Stall]:
    total = len(stalls)
    ada_required = required_ada_count(total, config)
    ev_required = required_ev_count(total, config)

    ordered = sorted(stalls, key=lambda s: (s.stripe, s.row, s.id))
    for stall in ordered:
        stall.type = "standard"
    for stall in ordered[:ada_required]:
        stall.type = "ada"
    ev_assigned = 0
    for stall in ordered[ada_required:]:
        if ev_assigned >= ev_required:
            break
        stall.type = "ev"
        ev_assigned += 1
    return stalls
