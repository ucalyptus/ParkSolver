# ParkSolver

Open-source parking layout generator for arbitrary site boundaries. ParkSolver turns a GeoJSON site polygon into parking stalls and drive aisles using deterministic computational geometry: stripe, clip, score, and export.

This repository contains a runnable Phase 1 MVP from the project plan in [`docs/PLAN-parksolver.md`](docs/PLAN-parksolver.md).

## What works now

- GeoJSON site boundary parsing
- Pydantic/YAML parking configuration
- Stripe-and-clip solver using Shapely
- 90°, 60°, 45°, and 30° stall-angle dimension presets
- Candidate angle sweep and scoring
- ADA and EV minimum count assignment
- GeoJSON layout output
- SVG preview/export
- CLI commands: `solve`, `sweep`, `preview`
- Unit tests for rectangular, L-shaped, CLI, compliance, and GeoJSON output paths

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
parksolver sweep site.geojson --angles 0,30,45,60,90 --stall-angles 90,60,45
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

## Current limitations

This is a thin vertical slice, not a full TestFit replacement yet. Angled stall geometry currently uses angle-specific dimensions but still places orthogonal stall rectangles within the stripe. Circulation connectivity, fire lanes, interior obstacles, DXF export, and web UI are planned next.

## Roadmap

See the full project plan in [`docs/PLAN-parksolver.md`](docs/PLAN-parksolver.md).

## License

MIT
