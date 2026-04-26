from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rich.console import Console
from rich.table import Table

from am_ai.mesh import compute_stats, fits_bed, load_mesh, overhang_face_ratio


def _format_xyz(values: tuple[float, float, float], unit: str = "mm") -> str:
    return f"({values[0]:.2f}, {values[1]:.2f}, {values[2]:.2f}) {unit}"


def cmd_analyze(args: argparse.Namespace) -> int:
    console = Console()
    path = Path(args.file)
    if not path.exists():
        console.print(f"[red]File not found:[/red] {path}")
        return 1

    mesh = load_mesh(path)
    stats = compute_stats(mesh, path)
    overhang = overhang_face_ratio(mesh, max_angle_deg=args.overhang_angle)

    table = Table(title=f"Mesh stats: {path.name}", show_header=False)
    table.add_column("metric", style="cyan")
    table.add_column("value")
    table.add_row("vertices", f"{stats.num_vertices:,}")
    table.add_row("faces", f"{stats.num_faces:,}")
    table.add_row("bbox min", _format_xyz(stats.bbox_min))
    table.add_row("bbox max", _format_xyz(stats.bbox_max))
    table.add_row("extents", _format_xyz(stats.extents))
    table.add_row("volume", f"{stats.volume_cm3:.2f} cm³")
    table.add_row("surface area", f"{stats.surface_area_mm2:.2f} mm²")
    table.add_row("watertight", "yes" if stats.is_watertight else "no")
    table.add_row(
        f"overhang faces (>{args.overhang_angle:.0f}°)",
        f"{overhang * 100:.1f}%",
    )
    if args.bed:
        bx, by, bz = args.bed
        table.add_row("bed size", f"({bx:.0f}, {by:.0f}, {bz:.0f}) mm")
        table.add_row("fits bed", "yes" if fits_bed(stats, bx, by, bz) else "no")
    console.print(table)

    warnings: list[str] = []
    if not stats.is_watertight:
        warnings.append("Mesh is not watertight — slicers may produce unexpected results.")
    if overhang > 0.2:
        warnings.append(
            f"{overhang * 100:.0f}% of faces are steep overhangs — supports likely needed."
        )
    if args.bed and not fits_bed(stats, *args.bed):
        warnings.append("Mesh exceeds the configured bed volume.")
    for w in warnings:
        console.print(f"[yellow]warn:[/yellow] {w}")

    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run(
        "am_ai.web.app:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="am-ai", description="AI tooling for additive manufacturing")
    sub = parser.add_subparsers(dest="command", required=True)

    analyze = sub.add_parser("analyze", help="Analyze an STL mesh")
    analyze.add_argument("file", help="Path to an STL file")
    analyze.add_argument(
        "--overhang-angle",
        type=float,
        default=45.0,
        help="Max printable overhang angle from vertical, in degrees (default: 45)",
    )
    analyze.add_argument(
        "--bed",
        type=float,
        nargs=3,
        metavar=("X", "Y", "Z"),
        help="Bed size in mm; warns if mesh does not fit",
    )
    analyze.set_defaults(func=cmd_analyze)

    serve = sub.add_parser("serve", help="Run the local web app")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--reload", action="store_true", help="Enable auto-reload (dev mode)")
    serve.set_defaults(func=cmd_serve)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
