from __future__ import annotations

from pathlib import Path

from parksolver.models import Layout


def write_ifc(layout: Layout, path: str | Path) -> None:
    lines = ["ISO-10303-21;", "HEADER;", "FILE_DESCRIPTION(('ParkSolver parking layout'),'2;1');", "ENDSEC;", "DATA;"]
    for i, stall in enumerate(layout.stalls, start=1):
        lines.append(f"#{i}=IFCPARKINGSPACE('{stall.id}',#0,'{stall.type}', $, $, $, $, $);")
    lines.extend(["ENDSEC;", "END-ISO-10303-21;"])
    Path(path).write_text("\n".join(lines))
