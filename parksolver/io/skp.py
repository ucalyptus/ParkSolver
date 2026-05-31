from __future__ import annotations

import json
from pathlib import Path

from shapely.geometry import mapping

from parksolver.models import Layout


def write_skp(layout: Layout, path: str | Path) -> None:
    # SketchUp's native SKP is proprietary; emit a documented JSON bridge payload for import scripts.
    data = {"format": "sketchup-placeholder", "site": layout.site_name, "stalls": [{"id": s.id, "type": s.type, "geometry": mapping(s.polygon)} for s in layout.stalls]}
    Path(path).write_text(json.dumps(data, indent=2))
