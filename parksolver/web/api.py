from __future__ import annotations

from parksolver.config import ParkingConfig
from parksolver.io.geojson import layout_to_feature_collection
from parksolver.models import Site
from parksolver.solver.optimizer import solve
from shapely.geometry import shape

try:
    from fastapi import FastAPI
except Exception:  # pragma: no cover
    FastAPI = None

if FastAPI is not None:
    app = FastAPI(title="ParkSolver")

    @app.post("/solve")
    def solve_endpoint(payload: dict):
        feature = payload["site"]
        site = Site(name=feature.get("properties", {}).get("name", "site"), boundary=shape(feature["geometry"]), entries=feature.get("properties", {}).get("entries", []))
        layout = solve(site, ParkingConfig(), angles=[payload["angle"]] if payload.get("angle") is not None else None, stall_angles=[payload["stall_angle"]] if payload.get("stall_angle") else None)
        return layout_to_feature_collection(layout)
else:
    app = None
