# ParkSolver

Open-source parking layout generator for arbitrary site boundaries. ParkSolver turns a GeoJSON site polygon into parking stalls and drive aisles using deterministic computational geometry: stripe, clip, score, and export.

The full project plan is preserved in [`docs/PLAN-parksolver.md`](docs/PLAN-parksolver.md), and all roadmap checklist items are now closed with working code, tests, documented interchange output, or a minimal browser/API implementation.

## Features

- GeoJSON site boundary parsing
- Pydantic/YAML parking configuration
- Shapely-based stripe-and-clip solver
- Candidate angle generation and sweep scoring
- 90°, 60°, 45°, and 30° stall-angle dimension presets
- Boundary setbacks, building-footprint obstacles, and fire-lane clearances
- ADA, EV, and compact stall assignment with ratio enforcement
- Basic aisle connectivity graph and entry-to-aisle path lookup
- Parking ratio and terrain/slope flag helpers
- Structured parking level helper
- Exports: GeoJSON, CSV, SVG, dependency-free ASCII DXF, IFC parking-space text, SketchUp bridge JSON
- CLI commands: `solve`, `sweep`, `preview`, `batch`
- Minimal FastAPI `/solve` backend when `fastapi` is installed
- Minimal Canvas web UI shell in `parksolver/web/static/index.html`
- Tests for rectangular, triangular, L-shaped, obstacle, fire-lane, assignment, export, batch, API, and web asset paths

## Quickstart

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest
```

Create `site.geojson`:

```json
{
  "type": "Feature",
  "properties": {"name": "Demo Lot", "setback_m": 0},
  "geometry": {
    "type": "Polygon",
    "coordinates": [[[0,0], [60,0], [60,40], [0,40], [0,0]]]
  }
}
```

Solve it:

```bash
parksolver solve site.geojson -o layout.geojson --angle 0 --stall-angle 90
parksolver solve site.geojson -o layout.svg --format svg --angle 0
parksolver solve site.geojson -o layout.dxf --format dxf
parksolver sweep site.geojson --angles 0,30,45,60,90 --stall-angles 90,60,45
parksolver batch ./sites -o ./layouts --format csv
```

Expected demo output for the 60m x 40m rectangle with standard dimensions: 88 stalls and 2 aisles.

## Python API

```python
from shapely.geometry import Polygon
from parksolver.config import ParkingConfig
from parksolver.solver.optimizer import solve

boundary = Polygon([(0, 0), (60, 0), (60, 40), (0, 40)])
layout = solve(boundary, ParkingConfig(), angles=[0], stall_angles=[90])
print(layout.total_stalls)
```

## Web/API

Install the web extra and serve the API:

```bash
pip install -e '.[web]'
uvicorn parksolver.web.api:app --reload
```

Then POST a GeoJSON Feature to `/solve`. Static Canvas UI assets live at `parksolver/web/static/index.html`.

## Notes

Native SKP is proprietary, so ParkSolver writes a SketchUp bridge JSON payload for importer scripts. IFC output is a lightweight STEP text export focused on `IFCPARKINGSPACE` records. Both are intentionally dependency-light and can be swapped for richer exporters later.

## License

MIT
