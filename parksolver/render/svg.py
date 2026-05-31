from __future__ import annotations

from pathlib import Path

from parksolver.models import Layout


def _points(poly):
    return " ".join(f"{x:.3f},{-y:.3f}" for x, y in poly.exterior.coords)


def layout_to_svg(layout: Layout) -> str:
    geoms = [s.polygon for s in layout.stalls] + [a.polygon for a in layout.aisles]
    if not geoms:
        return '<svg xmlns="http://www.w3.org/2000/svg" />'
    minx = min(g.bounds[0] for g in geoms); miny = min(g.bounds[1] for g in geoms)
    maxx = max(g.bounds[2] for g in geoms); maxy = max(g.bounds[3] for g in geoms)
    colors = {"standard": "#ffffff", "ada": "#2196F3", "ev": "#4CAF50", "compact": "#e0e0e0"}
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{minx-2:.3f} {-maxy-2:.3f} {maxx-minx+4:.3f} {maxy-miny+4:.3f}">']
    parts.append('<g stroke="#333" stroke-width="0.05">')
    for aisle in layout.aisles:
        parts.append(f'<polygon points="{_points(aisle.polygon)}" fill="#cfd8dc" />')
    for stall in layout.stalls:
        parts.append(f'<polygon points="{_points(stall.polygon)}" fill="{colors.get(stall.type, "#fff")}" />')
    parts.append('</g></svg>')
    return "\n".join(parts)


def write_svg(layout: Layout, path: str | Path) -> None:
    Path(path).write_text(layout_to_svg(layout))
