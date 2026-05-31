import csv
import json
import math
from pathlib import Path

from click.testing import CliRunner
from shapely.geometry import LineString, Polygon, box

from parksolver.advanced import build_garage_levels, flag_steep_stalls, parking_ratio
from parksolver.cli import main
from parksolver.config import ParkingConfig
from parksolver.io.csv import write_stall_schedule
from parksolver.io.dxf import write_dxf
from parksolver.io.geojson import read_site
from parksolver.io.ifc import write_ifc
from parksolver.io.skp import write_skp
from parksolver.solver.circulation import aisle_connectivity_graph, paths_from_entries
from parksolver.solver.optimizer import solve


def site_file(tmp_path, feature):
    path = tmp_path / "site.geojson"
    path.write_text(json.dumps(feature))
    return path


def test_triangular_site_solves_without_stalls_outside_boundary():
    boundary = Polygon([(0, 0), (75, 0), (25, 45)])
    layout = solve(boundary, ParkingConfig(), angles=[0, 30, 60], stall_angles=[90])
    assert layout.total_stalls > 0
    assert all(boundary.covers(stall.polygon) for stall in layout.stalls)


def test_config_building_obstacles_exclude_stalls_from_interior_footprint():
    boundary = box(0, 0, 80, 50)
    config = ParkingConfig(building_footprints=[[(30, 10), (50, 10), (50, 25), (30, 25), (30, 10)]])
    layout = solve(boundary, config, angles=[0], stall_angles=[90])
    obstacle = box(30, 10, 50, 25)
    assert layout.total_stalls > 0
    assert all(not stall.polygon.intersects(obstacle) for stall in layout.stalls)


def test_fire_lane_segments_remove_stalls_within_clearance():
    boundary = box(0, 0, 80, 45)
    lane = [(0, 0), (80, 0)]
    config = ParkingConfig(fire_lanes=[{"line": lane, "clearance_m": 8.0}])
    layout = solve(boundary, config, angles=[0], stall_angles=[90])
    buffered = LineString(lane).buffer(8.0, cap_style="flat")
    assert layout.total_stalls > 0
    assert all(not stall.polygon.intersects(buffered) for stall in layout.stalls)


def test_compact_ratio_assignment_never_exceeds_cap():
    config = ParkingConfig()
    config.ratios.compact_target_pct = 20.0
    config.ratios.compact_max_pct = 25.0
    layout = solve(box(0, 0, 90, 60), config, angles=[0], stall_angles=[90])
    compact = sum(1 for stall in layout.stalls if stall.type == "compact")
    assert compact > 0
    assert compact <= math.floor(layout.total_stalls * 0.25)


def test_ada_stalls_are_near_entry_when_entry_is_provided(tmp_path):
    site = {
        "type": "Feature",
        "properties": {"name": "Entry site", "entries": [{"point": [0, 20], "width_m": 7.3}]},
        "geometry": {"type": "Polygon", "coordinates": [[(0, 0), (80, 0), (80, 45), (0, 45), (0, 0)]]},
    }
    layout = solve(read_site(site_file(tmp_path, site)), ParkingConfig(), angles=[0], stall_angles=[90])
    ada_distances = [stall.polygon.centroid.distance(box(-1, 19, 1, 21).centroid) for stall in layout.stalls if stall.type == "ada"]
    standard_distances = [stall.polygon.centroid.distance(box(-1, 19, 1, 21).centroid) for stall in layout.stalls if stall.type == "standard"]
    assert max(ada_distances) <= sorted(standard_distances)[len(ada_distances)]


def test_csv_dxf_skp_ifc_exports_write_expected_files(tmp_path):
    layout = solve(box(0, 0, 60, 40), ParkingConfig(), angles=[0], stall_angles=[90])
    csv_path = tmp_path / "stalls.csv"
    dxf_path = tmp_path / "layout.dxf"
    skp_path = tmp_path / "layout.skp.json"
    ifc_path = tmp_path / "layout.ifc"

    write_stall_schedule(layout, csv_path)
    write_dxf(layout, dxf_path)
    write_skp(layout, skp_path)
    write_ifc(layout, ifc_path)

    assert csv_path.read_text().startswith("id,type,row,stripe,centroid_x,centroid_y")
    assert "SECTION" in dxf_path.read_text()
    assert json.loads(skp_path.read_text())["format"] == "sketchup-placeholder"
    assert "IFCPARKINGSPACE" in ifc_path.read_text()


def test_circulation_graph_connects_aisles_and_paths_from_entries():
    layout = solve(box(0, 0, 80, 50), ParkingConfig(), angles=[0], stall_angles=[90])
    graph = aisle_connectivity_graph(layout)
    paths = paths_from_entries(layout, entries=[{"point": [0, 20]}])
    assert graph
    assert paths
    assert set(paths).issubset({aisle.id for aisle in layout.aisles})


def test_advanced_structured_parking_ratio_and_terrain_flags():
    layout = solve(box(0, 0, 60, 40), ParkingConfig(), angles=[0], stall_angles=[90])
    levels = build_garage_levels(layout, levels=3)
    assert len(levels) == 3
    assert parking_ratio(layout, building_area_sqft=10000) > 0
    flagged = flag_steep_stalls(layout, slope_fn=lambda x, y: 6.0 if x > 30 else 2.0, threshold_pct=5.0)
    assert any(item["slope_pct"] > 5 for item in flagged)


def test_cli_batch_and_export_formats(tmp_path):
    site = {"type": "Feature", "properties": {"name": "Batch"}, "geometry": {"type": "Polygon", "coordinates": [[(0,0),(60,0),(60,40),(0,40),(0,0)]]}}
    input_dir = tmp_path / "sites"; input_dir.mkdir()
    output_dir = tmp_path / "layouts"
    (input_dir / "a.geojson").write_text(json.dumps(site))

    result = CliRunner().invoke(main, ["batch", str(input_dir), "-o", str(output_dir), "--format", "csv"])
    assert result.exit_code == 0, result.output
    assert (output_dir / "a.csv").exists()


def test_fastapi_app_solves_layout_when_dependency_available():
    try:
        from fastapi.testclient import TestClient
    except Exception:
        return
    from parksolver.web.api import app

    client = TestClient(app)
    payload = {"site": {"type":"Feature", "properties":{"name":"API"}, "geometry":{"type":"Polygon", "coordinates":[[(0,0),(60,0),(60,40),(0,40),(0,0)]]}}, "angle": 0, "stall_angle": 90}
    response = client.post("/solve", json=payload)
    assert response.status_code == 200
    assert response.json()["metadata"]["summary"]["total_stalls"] == 88


def test_web_frontend_static_assets_exist():
    index = Path("parksolver/web/static/index.html")
    text = index.read_text()
    assert "<canvas" in text
    assert "Solve" in text
    assert "Export GeoJSON" in text
