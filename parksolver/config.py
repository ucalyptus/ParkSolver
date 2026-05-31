from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import yaml
from pydantic import BaseModel, Field


class StallType(BaseModel):
    width: float
    depth: float
    color: str = "#ffffff"
    access_aisle_width: float | None = None
    charger_clearance: float | None = None


class AisleConfig(BaseModel):
    two_way_width: float = 7.3
    one_way_width: float = 3.6
    fire_lane_width: float = 6.1


class RatiosConfig(BaseModel):
    ada_min_pct: float = 2.0
    ev_min_pct: float = 5.0
    compact_max_pct: float = 30.0
    compact_target_pct: float = 0.0


class SetbackConfig(BaseModel):
    boundary: float = 0.0
    building: float = 3.0


class ScoringWeights(BaseModel):
    stall_count: float = 1.0
    ada_compliance: float = 10.0
    circulation: float = 5.0
    compactness: float = 0.5
    edge_waste: float = -0.3


class ParkingConfig(BaseModel):
    stall_types: Dict[str, StallType] = Field(
        default_factory=lambda: {
            "standard": StallType(width=2.7, depth=5.5, color="#ffffff"),
            "compact": StallType(width=2.4, depth=4.9, color="#e0e0e0"),
            "ada": StallType(width=3.6, depth=5.5, color="#2196F3", access_aisle_width=1.5),
            "ev": StallType(width=2.7, depth=5.5, color="#4CAF50", charger_clearance=0.3),
        }
    )
    aisle: AisleConfig = Field(default_factory=AisleConfig)
    stall_angles: List[int] = Field(default_factory=lambda: [90, 60, 45])
    ratios: RatiosConfig = Field(default_factory=RatiosConfig)
    setback: SetbackConfig = Field(default_factory=SetbackConfig)
    scoring_weights: ScoringWeights = Field(default_factory=ScoringWeights)
    min_stall_overlap: float = 0.85
    building_footprints: List[List[tuple[float, float]]] = Field(default_factory=list)
    fire_lanes: List[dict[str, Any]] = Field(default_factory=list)
    grade_threshold_pct: float = 5.0

    @property
    def standard_stall(self) -> StallType:
        return self.stall_types["standard"]

    def stripe_width_for(self, stall_angle: int) -> float:
        depth = self.stall_depth_for(stall_angle)
        return depth + self.aisle_width_for(stall_angle) + depth

    def stall_depth_for(self, stall_angle: int) -> float:
        return {90: 5.5, 60: 5.8, 45: 5.5, 30: 5.0}.get(stall_angle, self.standard_stall.depth)

    def aisle_width_for(self, stall_angle: int) -> float:
        return self.aisle.two_way_width if stall_angle == 90 else {60: 5.5, 45: 4.0, 30: 3.6}.get(stall_angle, self.aisle.one_way_width)


def load_config(path: str | Path | None = None) -> ParkingConfig:
    if path is None:
        return ParkingConfig()
    data = yaml.safe_load(Path(path).read_text()) or {}
    return ParkingConfig.model_validate(data)
