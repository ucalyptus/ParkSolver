from __future__ import annotations

from shapely.geometry import Polygon

from parksolver.config import ParkingConfig
from parksolver.models import Layout, Site
from parksolver.scoring.scorer import score_layout
from parksolver.solver.angles import candidate_angles
from parksolver.solver.stripe import generate_layout


def solve(
    site: Site | Polygon,
    config: ParkingConfig | None = None,
    angles: list[float] | None = None,
    stall_angles: list[int] | None = None,
) -> Layout:
    config = config or ParkingConfig()
    entries: list[dict] = []
    if isinstance(site, Site):
        boundary = site.boundary
        site_name = site.name
        entries = site.entries
        if site.setback_m is not None:
            config = config.model_copy(deep=True)
            config.setback.boundary = site.setback_m
    else:
        boundary = site
        site_name = "site"

    angle_candidates = angles if angles is not None else candidate_angles(boundary)
    stall_angle_candidates = stall_angles if stall_angles is not None else config.stall_angles
    best: Layout | None = None
    for angle in angle_candidates:
        for stall_angle in stall_angle_candidates:
            layout = generate_layout(boundary, angle, stall_angle, config, site_name=site_name, entries=entries)
            layout.score = score_layout(layout, config, site_area=boundary.area)
            if best is None or layout.score > best.score:
                best = layout
    return best or Layout([], [], 0.0, 90, site_name=site_name)
