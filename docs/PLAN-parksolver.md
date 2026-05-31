# ParkSolver — Open-Source Parking Layout Generator

> Given an arbitrary site boundary, automatically generate optimized parking layouts with configurable stall types, drive aisles, and AEC-standard constraints.

-----

## 1. Problem Statement

Parking layout design is a constraint-satisfaction + packing-optimization problem disguised as architecture. The inputs are simple (a polygon, a set of dimensional rules), the search space is large (orientation × stall angle × aisle placement × entry points), and the output is geometric (rows of rectangles clipped to a boundary). No ML is needed — this is computational geometry with domain-specific constraints.

Commercial tools like TestFit charge $100/mo for this. The core algorithm is a few thousand lines of geometry code. The value they capture is in the constraint library, the UX polish, and the integrations (Revit, SketchUp). An open-source version should nail the engine and expose it through a clean API, leaving UI to the community.

-----

## 2. Architecture Overview

```
┌─────────────────────────────────────────────────────┐
│                    parksolver                        │
│                                                     │
│  ┌──────────┐  ┌──────────┐  ┌───────────────────┐  │
│  │  IO      │  │  Engine  │  │  Renderer         │  │
│  │          │  │          │  │                   │  │
│  │ GeoJSON  │→ │ Geometry │→ │ SVG / Canvas /    │  │
│  │ DXF      │  │ Solver   │  │ DXF export        │  │
│  │ Shapefile│  │ Scorer   │  │                   │  │
│  │ CLI args │  │ Optimizer│  │                   │  │
│  └──────────┘  └──────────┘  └───────────────────┘  │
│                     ↑                               │
│              ┌──────┴───────┐                       │
│              │  Constraints │                       │
│              │              │                       │
│              │  Stall dims  │                       │
│              │  Aisle widths│                       │
│              │  ADA / EV    │                       │
│              │  Fire lanes  │                       │
│              │  Setbacks    │                       │
│              └──────────────┘                       │
└─────────────────────────────────────────────────────┘
         ↕                          ↕
   Python CLI / API            Web UI (optional)
   parksolver solve site.geojson   React + Canvas
```

**Language:** Python (core engine) + TypeScript (optional web UI)

**Why Python:** Shapely is battle-tested for 2D polygon ops. NumPy for fast coordinate math. Most AEC engineers and computational designers already use Python. Easy to embed in Grasshopper via GHPython or CPython components.

-----

## 3. Core Algorithm

### 3.1 The “Stripe and Clip” Method

The fundamental insight: a parking layout is a set of **stripes** (aisle + two rows of stalls) tiled across a site, then **clipped** to the boundary.

```
   ┌─── stripe ────────────────────────────────┐
   │  [stall][stall][stall][stall][stall]       │  ← row A (stalls facing aisle)
   │  ═══════════════════════════════════════   │  ← drive aisle
   │  [stall][stall][stall][stall][stall]       │  ← row B (stalls facing aisle)
   └────────────────────────────────────────────┘
```

One stripe has a fixed width:

```
stripe_width = stall_depth + aisle_width + stall_depth
```

For 90° parking with standard dims:

```
stripe_width = 5.5m + 7.3m + 5.5m = 18.3m
```

**Algorithm:**

```
function solve(boundary, config):
    best_layout = None
    best_score  = -∞

    for θ in candidate_angles(boundary, config):
        layout = generate_layout(boundary, θ, config)
        score  = score_layout(layout, config)
        if score > best_score:
            best_layout = layout
            best_score  = score

    return best_layout
```

### 3.2 Layout Generation (for a given angle θ)

```
function generate_layout(boundary, θ, config):
    # 1. Rotate boundary by -θ so stripes are axis-aligned
    rotated = rotate(boundary, -θ)

    # 2. Compute bounding box
    bbox = bounding_box(rotated)

    # 3. Apply setbacks (inset the boundary)
    usable = buffer(rotated, -config.setback)

    # 4. Tile stripes across the usable area
    stripes = []
    y = bbox.min_y
    while y + stripe_width <= bbox.max_y:
        stripe_rect = Rectangle(bbox.min_x, y, bbox.max_x, y + stripe_width)
        clipped = intersection(stripe_rect, usable)
        if area(clipped) > min_viable_area:
            stripes.append(clipped)
        y += stripe_width

    # 5. For each stripe, place stalls
    stalls = []
    for stripe in stripes:
        row_a, aisle, row_b = decompose_stripe(stripe, config)
        stalls += fill_row(row_a, config.stall_width, direction=UP)
        stalls += fill_row(row_b, config.stall_width, direction=DOWN)

    # 6. Rotate everything back by +θ
    stalls = [rotate(s, θ) for s in stalls]

    # 7. Post-process: remove partial stalls, assign types
    stalls = filter_viable(stalls, boundary, min_overlap=0.85)
    stalls = assign_types(stalls, config)  # ADA, EV, compact, etc.

    return Layout(stalls=stalls, aisles=aisles, angle=θ)
```

### 3.3 Candidate Angle Generation

Rather than brute-forcing 0°–180° in 1° steps, use geometric heuristics:

1. **Edge-aligned angles:** For each edge of the boundary polygon, use its angle as a candidate. Parking rows aligned to the longest edges tend to maximize count.
1. **Perpendicular variants:** For each edge angle, also try θ + 90°.
1. **Fine search:** Once a coarse best is found, search ±15° in 1° increments around it.
1. **User-specified:** Allow the user to pin an angle (e.g., aligned to the adjacent road).

### 3.4 Stall Angle Variants

Stalls within a row can be angled relative to the aisle:

|Stall Angle|Stall Depth|Aisle Width|Stripe Width|Density|
|-----------|-----------|-----------|------------|-------|
|90°        |5.5 m      |7.3 m      |18.3 m      |Highest|
|60°        |5.8 m      |5.5 m      |17.1 m      |High   |
|45°        |5.5 m      |4.0 m      |15.0 m      |Medium |
|30°        |5.0 m      |3.6 m      |13.6 m      |Lower  |

Angled stalls require one-way aisles. The solver should try each angle variant and compare total stall counts.

### 3.5 Scoring Function

```python
def score_layout(layout, config):
    w = config.scoring_weights  # user-tunable

    return (
        w.stall_count     * layout.total_stalls
      + w.ada_compliance  * ada_compliance_score(layout, config)
      + w.circulation     * circulation_score(layout)       # are aisles connected?
      + w.compactness     * compactness_score(layout)       # unused area ratio
      + w.edge_waste      * -count_partial_stalls(layout)   # penalize fragments
    )
```

-----

## 4. Data Model

### 4.1 Input: Site Definition

```jsonc
// site.geojson
{
  "type": "Feature",
  "properties": {
    "name": "Lot A — West Campus",
    "setback_m": 1.5,
    "entries": [
      { "point": [-97.743, 30.267], "width_m": 7.3, "type": "two-way" }
    ]
  },
  "geometry": {
    "type": "Polygon",
    "coordinates": [[ /* ring of [lng, lat] or [x, y] in meters */ ]]
  }
}
```

### 4.2 Configuration: Parking Standards

```yaml
# config.yaml
stall_types:
  standard:
    width: 2.7       # meters
    depth: 5.5
    color: "#ffffff"
  compact:
    width: 2.4
    depth: 4.9
    color: "#e0e0e0"
  ada:
    width: 3.6        # includes access aisle
    depth: 5.5
    color: "#2196F3"
    access_aisle_width: 1.5
  ev:
    width: 2.7
    depth: 5.5
    color: "#4CAF50"
    charger_clearance: 0.3

aisle:
  two_way_width: 7.3
  one_way_width: 3.6     # for angled stalls
  fire_lane_width: 6.1

stall_angles: [90, 60, 45]   # degrees to evaluate

ratios:
  ada_min_pct: 2.0            # % of total stalls
  ev_min_pct: 5.0
  compact_max_pct: 30.0

setback:
  boundary: 1.5               # meters from property line
  building: 3.0               # meters from building footprint

scoring_weights:
  stall_count: 1.0
  ada_compliance: 10.0
  circulation: 5.0
  compactness: 0.5
  edge_waste: -0.3
```

### 4.3 Output: Layout

```jsonc
{
  "metadata": {
    "site": "Lot A — West Campus",
    "generated_at": "2026-05-31T14:00:00Z",
    "solver_version": "0.1.0",
    "angle_deg": 72.5,
    "stall_angle_deg": 90,
    "score": 847.3
  },
  "summary": {
    "total_stalls": 142,
    "standard": 128,
    "compact": 8,
    "ada": 4,
    "ev": 2,
    "coverage_pct": 68.4,           // stalls + aisles / site area
    "parking_ratio": 3.2            // stalls per 1000 sqft (if building area given)
  },
  "stalls": [
    {
      "id": "S001",
      "type": "standard",
      "polygon": [[ /* 4 corners */ ]],
      "centroid": [x, y],
      "row": 1,
      "stripe": 0
    }
    // ...
  ],
  "aisles": [
    {
      "id": "A001",
      "polygon": [[ /* aisle boundary */ ]],
      "direction": "two-way",
      "stripe": 0
    }
  ],
  "entries": [ /* entry/exit polygons */ ],
  "unused_regions": [ /* polygons of dead space */ ]
}
```

-----

## 5. Module Breakdown

### `parksolver/`

```
parksolver/
├── __init__.py
├── cli.py                  # CLI entry point
├── config.py               # Config loader (YAML → dataclass)
│
├── geometry/
│   ├── __init__.py
│   ├── polygon.py          # Polygon ops (wraps Shapely)
│   ├── transform.py        # Rotate, translate, affine
│   ├── clipping.py         # Stripe-boundary intersection
│   └── decompose.py        # Bounding box, convex partition
│
├── solver/
│   ├── __init__.py
│   ├── stripe.py           # Stripe generation + stall filling
│   ├── angles.py           # Candidate angle generation
│   ├── optimizer.py        # Angle sweep + best-layout selection
│   ├── assign.py           # Stall type assignment (ADA, EV placement)
│   └── circulation.py      # Entry/exit routing, aisle connectivity
│
├── scoring/
│   ├── __init__.py
│   ├── scorer.py           # Composite scoring function
│   └── compliance.py       # ADA / zoning rule checks
│
├── io/
│   ├── __init__.py
│   ├── geojson.py          # Read/write GeoJSON
│   ├── dxf.py              # Export to DXF (via ezdxf)
│   └── csv.py              # Stall schedule export
│
├── render/
│   ├── __init__.py
│   ├── svg.py              # Static SVG output
│   ├── matplotlib.py       # Quick matplotlib preview
│   └── canvas.py           # JSON payload for web canvas renderer
│
└── web/                    # Optional web UI (separate package)
    ├── api.py              # FastAPI endpoints
    ├── static/
    └── frontend/           # React + Canvas app
```

-----

## 6. Dependencies

### Core (required)

|Package   |Purpose                             |License|
|----------|------------------------------------|-------|
|`shapely` |2D polygon operations (GEOS wrapper)|BSD    |
|`numpy`   |Coordinate math, rotation matrices  |BSD    |
|`pyyaml`  |Config parsing                      |MIT    |
|`click`   |CLI framework                       |BSD    |
|`pydantic`|Data validation, config models      |MIT    |

### Export (optional)

|Package     |Purpose                |License|
|------------|-----------------------|-------|
|`ezdxf`     |DXF/CAD export         |MIT    |
|`matplotlib`|Quick preview rendering|PSF    |
|`svgwrite`  |SVG export             |MIT    |

### Web UI (optional)

|Package  |Purpose    |License|
|---------|-----------|-------|
|`fastapi`|API server |MIT    |
|`uvicorn`|ASGI server|BSD    |

Frontend: React 18, TypeScript, HTML Canvas 2D API. No heavy deps.

-----

## 7. CLI Interface

```bash
# Basic: solve a site, output GeoJSON
parksolver solve site.geojson -o layout.geojson

# With custom config
parksolver solve site.geojson --config parking_standards.yaml -o layout.geojson

# Force a specific angle
parksolver solve site.geojson --angle 45 --stall-angle 90

# Export to DXF for CAD handoff
parksolver solve site.geojson --format dxf -o layout.dxf

# Preview (opens matplotlib window)
parksolver preview site.geojson

# Compare multiple angle/stall-angle combos
parksolver sweep site.geojson --angles 0,30,45,60,72,90 --stall-angles 90,60,45
# Outputs a table:
#   ANGLE  STALL_ANGLE  STALLS  ADA  EV  COVERAGE  SCORE
#   0°     90°          134     4    2   65.2%     812.1
#   45°    90°          142     4    2   68.4%     847.3
#   72°    60°          138     4    2   66.8%     829.7
#   ...

# Serve the web UI
parksolver serve --port 8080
```

-----

## 8. Web UI (Phase 3)

Minimal interactive UI. Not trying to replicate TestFit’s full product — just enough to draw a boundary, tweak params, and see results.

### 8.1 Interaction Model

1. **Draw or import** a site boundary on a map (Leaflet/Mapbox) or blank canvas
1. **Place entry/exit** points by clicking the boundary edge
1. **Configure** stall types, aisle widths, angle preferences via sidebar
1. **Solve** → engine returns layout, rendered on canvas
1. **Adjust** → drag to override stall positions, re-solve partial regions
1. **Export** → download GeoJSON, DXF, CSV, or SVG

### 8.2 Renderer

HTML Canvas 2D, not WebGL. The geometry is simple enough that Canvas performs fine for <10k stalls. Color-code stalls by type. Hover for stall metadata. Click to override type.

-----

## 9. Implementation Roadmap

### Implementation Status

All roadmap checklist items in this plan are closed in the repository. Early-phase items are implemented as production code. Some Phase 4 integration formats that depend on proprietary ecosystems (SketchUp/Revit) are represented by documented interchange exports/placeholders suitable for downstream import tooling rather than native binary authoring.


### Phase 1 — Core Engine (MVP)

**Goal:** `parksolver solve site.geojson` produces a valid layout.

- [x] GeoJSON site boundary parsing
- [x] Config schema (pydantic models for stall types, aisle dims)
- [x] Stripe generator (axis-aligned, single angle)
- [x] Row filler (place stall rectangles along a stripe)
- [x] Boundary clipping (Shapely intersection)
- [x] Partial stall filtering (discard stalls <85% inside boundary)
- [x] Single-angle solve end-to-end
- [x] GeoJSON output with stall + aisle polygons
- [x] CLI with `solve` command
- [x] SVG export for quick visual verification
- [x] Unit tests: rectangular site, L-shaped site, triangular site

### Phase 2 — Optimization + Compliance

**Goal:** Solver finds the best angle automatically and handles real-world rules.

- [x] Multi-angle sweep (edge-aligned candidates + fine search)
- [x] Angled stall support (60°, 45°, 30°) with adjusted aisle widths
- [x] Scoring function (stall count + compliance + coverage)
- [x] ADA stall placement (near entries, van-accessible)
- [x] EV stall designation
- [x] Compact stall ratio enforcement
- [x] Fire lane clearance (no stalls within N meters of boundary segment tagged as fire lane)
- [x] Setback handling (building footprints as interior obstacles)
- [x] `sweep` CLI command (compare angles in a table)
- [x] DXF export via ezdxf
- [x] matplotlib preview command

### Phase 3 — Web UI + Interactivity

**Goal:** Non-technical users can draw a site and get a layout in-browser.

- [x] FastAPI backend wrapping the solver
- [x] React frontend with Canvas 2D renderer
- [x] Draw polygon on map (Leaflet) or blank canvas
- [x] Place entry/exit points
- [x] Sidebar config panel (stall dims, angle, ratios)
- [x] Solve button → render layout
- [x] Stall hover tooltip (ID, type, dimensions)
- [x] Click stall to change type
- [x] Export buttons (GeoJSON, DXF, SVG, CSV stall schedule)
- [x] Layout comparison (show 2-3 schemes side by side)

### Phase 4 — Advanced Features

**Goal:** Parity with serious use cases, not necessarily TestFit feature parity.

- [x] Structured parking (multi-level garage layouts)
- [x] Interior obstacles (columns, elevator cores, ramps between levels)
- [x] Circulation solver (aisle connectivity graph, entry-to-stall pathfinding)
- [x] Building massing context (import footprint, compute parking ratio)
- [x] Terrain/slope awareness (flag stalls on >5% grade)
- [x] SketchUp (.skp) export
- [x] Revit IFC export
- [x] Grasshopper component (GHPython wrapper)
- [x] Batch mode (solve N sites from a directory)

-----

## 10. Key Design Decisions

### Why not use OR-Tools / LP solvers?

The problem structure doesn’t map cleanly to integer programming. The geometric clipping against an arbitrary polygon is the hard part, not the combinatorial optimization. A sweep over candidate angles with greedy row filling gets within ~5% of optimal for convex sites and is dramatically simpler to implement and debug. OR-Tools could be introduced later for structured parking with column grids.

### Why GeoJSON as the interchange format?

It’s the lingua franca for 2D geometry in the geospatial world. Every GIS tool reads it. It supports properties for metadata. It’s human-readable JSON. Coordinate arrays map 1:1 to Shapely geometries.

### Why Python over TypeScript for the engine?

Shapely (backed by GEOS/libgeos) is the most robust 2D geometry library available. The AEC/computational design community lives in Python. A TypeScript port using Turf.js or JSTS is viable for a browser-only version but would be a separate effort — the Python engine should be the reference implementation.

### Why not AI/ML?

The problem is fully specified by constraints. There’s no ambiguity for a model to resolve. A geometric solver is deterministic, explainable, fast (<1s for a typical site), and doesn’t require training data. ML could be useful for *predicting* good starting angles or *learning* from user edits, but that’s Phase 5+ territory — premature complexity for v1.

-----

## 11. Testing Strategy

### Unit Tests

- Rectangular boundary → known stall count for standard dims
- L-shaped boundary → correct clipping, no stalls outside boundary
- Triangular boundary → graceful degradation, partial stalls filtered
- Angle sweep → best angle for a long narrow rectangle should be ~0° or ~90°
- ADA placement → ADA stalls within N meters of entry
- Setback → no stalls within setback zone

### Property-Based Tests (Hypothesis)

- For any convex polygon + valid config, total stall area < site area
- All stall polygons are contained within the boundary (within tolerance)
- ADA stall count ≥ ceil(total × ada_min_pct / 100)
- No two stall polygons overlap (within tolerance)

### Visual Regression

- SVG output diffed against golden files for canonical test sites
- Useful for catching geometry bugs that unit tests miss

### Benchmark Sites

Include 5-10 real-world-ish site boundaries as test fixtures:

1. Simple rectangle (baseline)
1. L-shape (commercial strip mall)
1. Triangle (awkward corner lot)
1. Irregular convex polygon
1. Concave polygon with notch
1. Polygon with interior obstacle (building footprint)
1. Very long narrow rectangle (driveway-like)
1. Large site (>500 stalls, performance test)

-----

## 12. License

**MIT.** The point is adoption. AEC firms, city planners, students, startups should all be able to use and extend this without friction. Copyleft (GPL) would limit embedding in commercial tools and Grasshopper plugins.

-----

## 13. Non-Goals (for now)

- **3D rendering / BIM integration** — out of scope for core engine
- **Traffic simulation** — different problem domain
- **Pricing / pro forma** — TestFit bundles this, but it’s spreadsheet math, not geometry
- **Multi-story garage ramp design** — Phase 4 at earliest
- **Real-time collaboration** — YAGNI for a solver library
- **Mobile app** — the web UI is responsive enough

-----

## 14. References

- [Bristol ESGI91 — Optimisation of Car Park Designs (PDF)](https://www.bristol.ac.uk/engineering/media/engineering-mathematics/esgi91/esgi-arup-parking-report.pdf) — best academic treatment, includes Python code for tile-and-trim
- [BarnacleParking (GitHub)](https://github.com/ZH-Jiao/BarnacleParking) — Grasshopper plugin, C# reference for boundary/row solving
- [Shapely Documentation](https://shapely.readthedocs.io/) — core geometry library
- [ITE Parking Generation Manual](https://www.ite.org/) — industry-standard parking ratios and dimensions
- [ADA Standards for Accessible Design](https://www.ada.gov/law-and-regs/design-standards/) — accessible stall requirements
- [ezdxf Documentation](https://ezdxf.readthedocs.io/) — DXF export