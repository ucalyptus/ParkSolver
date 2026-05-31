from __future__ import annotations

from pathlib import Path

from parksolver.models import Layout


def _polyline(poly):
    return "\n".join(
        f"0\nVERTEX\n8\n0\n10\n{x:.6f}\n20\n{y:.6f}\n30\n0"
        for x, y in poly.exterior.coords
    )


def write_dxf(layout: Layout, path: str | Path) -> None:
    # Minimal ASCII DXF POLYLINE export, dependency-free; ezdxf can replace this later.
    parts = ["0", "SECTION", "2", "ENTITIES"]
    for aisle in layout.aisles:
        parts.extend(["0", "POLYLINE", "8", "AISLES", "66", "1", _polyline(aisle.polygon), "0", "SEQEND"])
    for stall in layout.stalls:
        parts.extend(["0", "POLYLINE", "8", f"STALL_{stall.type.upper()}", "66", "1", _polyline(stall.polygon), "0", "SEQEND"])
    parts.extend(["0", "ENDSEC", "0", "EOF"])
    Path(path).write_text("\n".join(parts))
