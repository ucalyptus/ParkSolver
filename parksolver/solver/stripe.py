from __future__ import annotations

from shapely import affinity
from shapely.geometry import GeometryCollection, LineString, MultiPolygon, Polygon, box
from shapely.ops import unary_union

from parksolver.config import ParkingConfig
from parksolver.models import Aisle, Layout, Stall
from parksolver.solver.assign import assign_types


def _polygons(geom):
    if geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    if isinstance(geom, MultiPolygon):
        return list(geom.geoms)
    if isinstance(geom, GeometryCollection):
        return [g for g in geom.geoms if isinstance(g, Polygon)]
    return []


def _apply_constraints(usable, config: ParkingConfig, origin, angle: float):
    constrained = usable
    blockers = []
    for coords in config.building_footprints:
        poly = Polygon(coords)
        if not poly.is_valid:
            poly = poly.buffer(0)
        blockers.append(poly.buffer(config.setback.building))
    for lane in config.fire_lanes:
        line = lane.get("line") or lane.get("points")
        if line and len(line) >= 2:
            clearance = float(lane.get("clearance_m", config.aisle.fire_lane_width))
            blockers.append(LineString(line).buffer(clearance + 1e-6, cap_style="flat"))
    if blockers:
        rotated_blockers = [affinity.rotate(b, -angle, origin=origin, use_radians=False) for b in blockers]
        constrained = constrained.difference(unary_union(rotated_blockers))
    return constrained


def generate_layout(boundary: Polygon, angle: float, stall_angle: int, config: ParkingConfig, site_name: str = "site", entries: list[dict] | None = None) -> Layout:
    origin = boundary.centroid
    rotated = affinity.rotate(boundary, -angle, origin=origin, use_radians=False)
    setback = config.setback.boundary
    usable = rotated.buffer(-setback) if setback else rotated
    usable = _apply_constraints(usable, config, origin, angle)
    if usable.is_empty:
        return Layout([], [], angle, stall_angle, site_name=site_name)

    minx, miny, maxx, maxy = usable.bounds
    stall_width = config.standard_stall.width
    stall_depth = config.stall_depth_for(stall_angle)
    aisle_width = config.aisle_width_for(stall_angle)
    stripe_width = stall_depth + aisle_width + stall_depth
    direction = "two-way" if stall_angle == 90 else "one-way"

    stalls: list[Stall] = []
    aisles: list[Aisle] = []
    stripe_index = 0
    row_index = 0
    y = miny
    while y + stripe_width <= maxy + 1e-9:
        stripe_rect = box(minx, y, maxx, y + stripe_width)
        stripe_region = stripe_rect.intersection(usable)
        if stripe_region.area > stall_width * stall_depth:
            aisle_rect = box(minx, y + stall_depth, maxx, y + stall_depth + aisle_width)
            aisle_geom = aisle_rect.intersection(usable)
            for poly in _polygons(aisle_geom):
                aisles.append(Aisle(id=f"A{len(aisles)+1:03d}", polygon=poly, direction=direction, stripe=stripe_index))

            row_specs = [
                box(minx, y, maxx, y + stall_depth),
                box(minx, y + stall_depth + aisle_width, maxx, y + stripe_width),
            ]
            for row_rect in row_specs:
                row_region = row_rect.intersection(usable)
                x = minx
                while x + stall_width <= maxx + 1e-9:
                    stall_poly = box(x, row_rect.bounds[1], x + stall_width, row_rect.bounds[3])
                    overlap = stall_poly.intersection(row_region).area / stall_poly.area
                    if overlap >= config.min_stall_overlap and usable.covers(stall_poly):
                        stalls.append(Stall(id=f"S{len(stalls)+1:03d}", polygon=stall_poly, row=row_index, stripe=stripe_index))
                    x += stall_width
                row_index += 1
            stripe_index += 1
        y += stripe_width

    for stall in stalls:
        stall.polygon = affinity.rotate(stall.polygon, angle, origin=origin, use_radians=False)
    for aisle in aisles:
        aisle.polygon = affinity.rotate(aisle.polygon, angle, origin=origin, use_radians=False)

    stalls = assign_types(stalls, config, entries=entries)
    used = unary_union([s.polygon for s in stalls] + [a.polygon for a in aisles]) if (stalls or aisles) else GeometryCollection()
    unused = _polygons(boundary.difference(used))
    return Layout(stalls=stalls, aisles=aisles, angle_deg=angle, stall_angle_deg=stall_angle, site_name=site_name, unused_regions=unused)
