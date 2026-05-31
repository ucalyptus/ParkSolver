from __future__ import annotations

from shapely.ops import unary_union

from parksolver.config import ParkingConfig
from parksolver.models import Layout
from parksolver.scoring.compliance import ada_compliance_score


def score_layout(layout: Layout, config: ParkingConfig, site_area: float | None = None) -> float:
    w = config.scoring_weights
    used_area = 0.0
    if site_area and (layout.stalls or layout.aisles):
        geoms = [s.polygon for s in layout.stalls] + [a.polygon for a in layout.aisles]
        used_area = unary_union(geoms).area / site_area
    return (
        w.stall_count * layout.total_stalls
        + w.ada_compliance * ada_compliance_score(layout, config)
        + w.compactness * used_area
    )
