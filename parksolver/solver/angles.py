from __future__ import annotations

import math

from shapely.geometry import Polygon


def normalize_angle(angle: float) -> float:
    value = angle % 180
    return 0.0 if abs(value - 180) < 1e-9 else value


def edge_aligned_angles(boundary: Polygon) -> list[float]:
    coords = list(boundary.exterior.coords)
    weighted: list[tuple[float, float]] = []
    for a, b in zip(coords, coords[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        if length <= 1e-9:
            continue
        angle = normalize_angle(math.degrees(math.atan2(dy, dx)))
        weighted.append((length, angle))
        weighted.append((length, normalize_angle(angle + 90)))
    seen: set[float] = set()
    result: list[float] = []
    for _, angle in sorted(weighted, reverse=True):
        rounded = round(angle, 6)
        if rounded not in seen:
            seen.add(rounded)
            result.append(angle)
    return result or [0.0, 90.0]


def candidate_angles(boundary: Polygon, pinned: float | None = None) -> list[float]:
    if pinned is not None:
        return [normalize_angle(pinned)]
    coarse = edge_aligned_angles(boundary)
    seeds = coarse[:4]
    fine: list[float] = []
    for seed in seeds:
        for delta in range(-15, 16, 5):
            fine.append(normalize_angle(seed + delta))
    all_angles = coarse + fine
    out: list[float] = []
    seen = set()
    for angle in all_angles:
        key = round(angle, 6)
        if key not in seen:
            seen.add(key)
            out.append(angle)
    return out
