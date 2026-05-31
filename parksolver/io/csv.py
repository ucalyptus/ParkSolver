from __future__ import annotations

import csv
from pathlib import Path

from parksolver.models import Layout


def write_stall_schedule(layout: Layout, path: str | Path) -> None:
    with Path(path).open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "type", "row", "stripe", "centroid_x", "centroid_y"])
        for stall in layout.stalls:
            x, y = stall.centroid
            writer.writerow([stall.id, stall.type, stall.row, stall.stripe, f"{x:.3f}", f"{y:.3f}"])
