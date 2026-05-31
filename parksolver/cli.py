from __future__ import annotations

import json
from pathlib import Path

import click

from parksolver.config import load_config
from parksolver.io.geojson import layout_to_feature_collection, read_site, write_layout
from parksolver.render.svg import write_svg
from parksolver.solver.optimizer import solve as solve_site


def _parse_csv_numbers(value: str | None, cast=float):
    if value is None:
        return None
    return [cast(part.strip()) for part in value.split(",") if part.strip()]


@click.group()
def main():
    """Generate optimized parking layouts from GeoJSON site boundaries."""


@main.command()
@click.argument("site_geojson", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("-o", "output", type=click.Path(dir_okay=False, path_type=Path), default=Path("layout.geojson"))
@click.option("--config", "config_path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--angle", type=float, help="Pin a site/stripe angle in degrees.")
@click.option("--stall-angle", type=int, help="Pin stall angle: 90, 60, 45, or 30 degrees.")
@click.option("--format", "fmt", type=click.Choice(["geojson", "svg"]), default="geojson")
def solve(site_geojson: Path, output: Path, config_path: Path | None, angle: float | None, stall_angle: int | None, fmt: str):
    """Solve a site and write a layout."""
    config = load_config(config_path)
    site = read_site(site_geojson)
    layout = solve_site(site, config, angles=[angle] if angle is not None else None, stall_angles=[stall_angle] if stall_angle else None)
    if fmt == "svg" or output.suffix.lower() == ".svg":
        write_svg(layout, output)
    else:
        write_layout(layout, output)
    click.echo(f"Generated {layout.total_stalls} stalls at angle {layout.angle_deg:g}° / stall angle {layout.stall_angle_deg}° -> {output}")


@main.command()
@click.argument("site_geojson", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--config", "config_path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--angles", help="Comma-separated site angles to evaluate.")
@click.option("--stall-angles", help="Comma-separated stall angles to evaluate.")
def sweep(site_geojson: Path, config_path: Path | None, angles: str | None, stall_angles: str | None):
    """Compare candidate angle/stall-angle combinations."""
    config = load_config(config_path)
    site = read_site(site_geojson)
    angle_values = _parse_csv_numbers(angles, float) or [0, 30, 45, 60, 90]
    stall_angle_values = _parse_csv_numbers(stall_angles, int) or config.stall_angles
    click.echo("ANGLE  STALL_ANGLE  STALLS  ADA  EV  SCORE")
    for angle in angle_values:
        for stall_angle in stall_angle_values:
            layout = solve_site(site, config, angles=[angle], stall_angles=[stall_angle])
            summary = layout.summary()
            click.echo(f"{angle:>5g}  {stall_angle:>11}  {summary['total_stalls']:>6}  {summary['ada']:>3}  {summary['ev']:>2}  {layout.score:>6.1f}")


@main.command()
@click.argument("site_geojson", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("-o", "output", type=click.Path(dir_okay=False, path_type=Path), default=Path("preview.svg"))
def preview(site_geojson: Path, output: Path):
    """Create a quick SVG preview."""
    site = read_site(site_geojson)
    layout = solve_site(site)
    write_svg(layout, output)
    click.echo(f"Wrote SVG preview to {output}")


if __name__ == "__main__":
    main()
