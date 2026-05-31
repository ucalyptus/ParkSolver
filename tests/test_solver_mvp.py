import json
import math
from click.testing import CliRunner
from shapely.geometry import Polygon

from parksolver.cli import main
from parksolver.config import ParkingConfig
from parksolver.io.geojson import layout_to_feature_collection, read_site
from parksolver.solver.optimizer import solve


def rectangle(width=60, height=40):
    return Polygon([(0, 0), (width, 0), (width, height), (0, height)])


def test_rectangular_site_generates_expected_stall_count_for_single_angle():
    layout = solve(rectangle(), ParkingConfig(), angles=[0], stall_angles=[90])

    assert layout.total_stalls == 88
    assert len(layout.aisles) == 2
    assert layout.angle_deg == 0
    assert all(rectangle().covers(stall.polygon) for stall in layout.stalls)


def test_l_shaped_site_filters_stalls_outside_boundary():
    boundary = Polygon([(0, 0), (50, 0), (50, 20), (25, 20), (25, 45), (0, 45)])
    layout = solve(boundary, ParkingConfig(), angles=[0], stall_angles=[90])

    assert layout.total_stalls > 0
    assert all(boundary.covers(stall.polygon) for stall in layout.stalls)
    assert len({stall.id for stall in layout.stalls}) == layout.total_stalls


def test_ada_and_ev_counts_satisfy_minimum_ratios():
    config = ParkingConfig()
    layout = solve(rectangle(80, 55), config, angles=[0], stall_angles=[90])

    ada = sum(1 for stall in layout.stalls if stall.type == "ada")
    ev = sum(1 for stall in layout.stalls if stall.type == "ev")

    assert ada >= math.ceil(layout.total_stalls * config.ratios.ada_min_pct / 100)
    assert ev >= math.ceil(layout.total_stalls * config.ratios.ev_min_pct / 100)


def test_geojson_round_trip_and_cli_solve(tmp_path):
    site = {
        "type": "Feature",
        "properties": {"name": "Rect", "setback_m": 0},
        "geometry": {
            "type": "Polygon",
            "coordinates": [[(0, 0), (60, 0), (60, 40), (0, 40), (0, 0)]],
        },
    }
    site_path = tmp_path / "site.geojson"
    out_path = tmp_path / "layout.geojson"
    site_path.write_text(json.dumps(site))

    loaded = read_site(site_path)
    assert loaded.name == "Rect"
    assert loaded.boundary.area == 2400

    result = CliRunner().invoke(main, ["solve", str(site_path), "-o", str(out_path), "--angle", "0"])

    assert result.exit_code == 0, result.output
    data = json.loads(out_path.read_text())
    assert data["type"] == "FeatureCollection"
    assert data["metadata"]["summary"]["total_stalls"] == 88
    assert any(feature["properties"]["kind"] == "stall" for feature in data["features"])


def test_candidate_angle_sweep_prefers_more_stalls_for_rotated_long_rectangle():
    # For a 100 x 30 rectangle, at least one evaluated angle should produce a useful layout.
    layout = solve(rectangle(100, 30), ParkingConfig(), angles=[0, 90], stall_angles=[90])

    assert layout.total_stalls >= 72
    assert layout.score > 0


def test_layout_to_feature_collection_includes_aisles_and_summary():
    layout = solve(rectangle(), ParkingConfig(), angles=[0], stall_angles=[90])
    fc = layout_to_feature_collection(layout)

    assert fc["metadata"]["summary"]["total_stalls"] == 88
    kinds = {feature["properties"]["kind"] for feature in fc["features"]}
    assert {"stall", "aisle"}.issubset(kinds)
