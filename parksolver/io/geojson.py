from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from shapely.geometry import mapping, shape

from parksolver.models import Aisle, Layout, Site, Stall


def read_site(path: str | Path) -> Site:
    data = json.loads(Path(path).read_text())
    if data.get("type") == "FeatureCollection":
        feature = next(f for f in data["features"] if f.get("geometry", {}).get("type") == "Polygon")
    elif data.get("type") == "Feature":
        feature = data
    else:
        feature = {"type": "Feature", "properties": {}, "geometry": data}
    props = feature.get("properties", {}) or {}
    geom = shape(feature["geometry"])
    if geom.geom_type != "Polygon":
        raise ValueError(f"Site boundary must be a Polygon, got {geom.geom_type}")
    return Site(
        name=props.get("name", "site"),
        boundary=geom,
        entries=props.get("entries", []),
        setback_m=props.get("setback_m"),
    )


def _feature(kind: str, obj: Stall | Aisle) -> dict[str, Any]:
    props: dict[str, Any] = {"kind": kind, "id": obj.id, "stripe": obj.stripe}
    if isinstance(obj, Stall):
        props.update({"type": obj.type, "row": obj.row, "centroid": list(obj.centroid)})
    else:
        props.update({"direction": obj.direction})
    return {"type": "Feature", "properties": props, "geometry": mapping(obj.polygon)}


def layout_to_feature_collection(layout: Layout) -> dict[str, Any]:
    features = [_feature("aisle", aisle) for aisle in layout.aisles]
    features.extend(_feature("stall", stall) for stall in layout.stalls)
    return {
        "type": "FeatureCollection",
        "metadata": {
            "site": layout.site_name,
            "generated_at": layout.generated_at,
            "solver_version": "0.1.0",
            "angle_deg": layout.angle_deg,
            "stall_angle_deg": layout.stall_angle_deg,
            "score": layout.score,
            "summary": layout.summary(),
        },
        "features": features,
    }


def write_layout(layout: Layout, path: str | Path) -> None:
    Path(path).write_text(json.dumps(layout_to_feature_collection(layout), indent=2))
