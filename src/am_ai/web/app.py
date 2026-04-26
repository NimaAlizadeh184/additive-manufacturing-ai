from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from am_ai.mesh import compute_stats, fits_bed, load_mesh, overhang_face_ratio

STATIC_DIR = Path(__file__).parent / "static"
MAX_UPLOAD_BYTES = 100 * 1024 * 1024  # 100 MB


def create_app() -> FastAPI:
    app = FastAPI(title="am-ai", description="Additive manufacturing AI tooling")

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/analyze")
    async def analyze(
        file: UploadFile = File(...),
        overhang_angle: float = Form(45.0),
        bed_x: float | None = Form(None),
        bed_y: float | None = Form(None),
        bed_z: float | None = Form(None),
    ) -> dict:
        suffix = Path(file.filename or "upload.stl").suffix.lower() or ".stl"
        if suffix not in {".stl", ".obj", ".ply", ".off", ".glb", ".gltf"}:
            raise HTTPException(415, f"Unsupported file type: {suffix}")

        data = await file.read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "File exceeds 100 MB limit")

        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(data)
            tmp_path = Path(tmp.name)

        try:
            mesh = load_mesh(tmp_path)
        except Exception as exc:
            raise HTTPException(400, f"Could not load mesh: {exc}") from exc
        finally:
            tmp_path.unlink(missing_ok=True)

        stats = compute_stats(mesh, path=file.filename or "upload")
        overhang = overhang_face_ratio(mesh, max_angle_deg=overhang_angle)

        bed_check = None
        if bed_x and bed_y and bed_z:
            bed_check = {
                "bed": [bed_x, bed_y, bed_z],
                "fits": fits_bed(stats, bed_x, bed_y, bed_z),
            }

        warnings: list[str] = []
        if not stats.is_watertight:
            warnings.append("Mesh is not watertight — slicers may produce unexpected results.")
        if overhang > 0.2:
            warnings.append(
                f"{overhang * 100:.0f}% of faces are steep overhangs — supports likely needed."
            )
        if bed_check and not bed_check["fits"]:
            warnings.append("Mesh exceeds the configured bed volume.")

        return {
            "filename": file.filename,
            "stats": {
                "num_vertices": stats.num_vertices,
                "num_faces": stats.num_faces,
                "bbox_min": list(stats.bbox_min),
                "bbox_max": list(stats.bbox_max),
                "extents": list(stats.extents),
                "volume_mm3": stats.volume_mm3,
                "volume_cm3": stats.volume_cm3,
                "surface_area_mm2": stats.surface_area_mm2,
                "is_watertight": stats.is_watertight,
            },
            "overhang": {
                "angle_deg": overhang_angle,
                "ratio": overhang,
            },
            "bed_check": bed_check,
            "warnings": warnings,
        }

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    return app


app = create_app()
