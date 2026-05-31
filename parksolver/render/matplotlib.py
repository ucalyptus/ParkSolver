from __future__ import annotations

from pathlib import Path

from parksolver.render.svg import write_svg
from parksolver.models import Layout


def write_preview(layout: Layout, path: str | Path) -> None:
    # Lightweight fallback: SVG preview that can be opened anywhere.
    write_svg(layout, path)
