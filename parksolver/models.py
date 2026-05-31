from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from shapely.geometry import Polygon


@dataclass
class Site:
    name: str
    boundary: Polygon
    entries: list[dict[str, Any]] = field(default_factory=list)
    setback_m: float | None = None


@dataclass
class Stall:
    id: str
    polygon: Polygon
    type: str = "standard"
    row: int = 0
    stripe: int = 0

    @property
    def centroid(self) -> tuple[float, float]:
        c = self.polygon.centroid
        return (c.x, c.y)


@dataclass
class Aisle:
    id: str
    polygon: Polygon
    direction: str = "two-way"
    stripe: int = 0


@dataclass
class Layout:
    stalls: list[Stall]
    aisles: list[Aisle]
    angle_deg: float
    stall_angle_deg: int
    score: float = 0.0
    site_name: str = "site"
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    unused_regions: list[Polygon] = field(default_factory=list)

    @property
    def total_stalls(self) -> int:
        return len(self.stalls)

    def summary(self) -> dict[str, Any]:
        counts: dict[str, int] = {}
        for stall in self.stalls:
            counts[stall.type] = counts.get(stall.type, 0) + 1
        total = self.total_stalls
        summary = {
            "total_stalls": total,
            "standard": counts.get("standard", 0),
            "compact": counts.get("compact", 0),
            "ada": counts.get("ada", 0),
            "ev": counts.get("ev", 0),
        }
        return summary
