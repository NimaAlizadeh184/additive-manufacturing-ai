from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import trimesh


@dataclass
class MeshStats:
    path: Path
    num_vertices: int
    num_faces: int
    bbox_min: tuple[float, float, float]
    bbox_max: tuple[float, float, float]
    extents: tuple[float, float, float]
    volume_mm3: float
    surface_area_mm2: float
    is_watertight: bool

    @property
    def volume_cm3(self) -> float:
        return self.volume_mm3 / 1000.0


def load_mesh(path: str | Path) -> trimesh.Trimesh:
    mesh = trimesh.load(str(path), force="mesh")
    if not isinstance(mesh, trimesh.Trimesh):
        raise ValueError(f"{path} did not load as a single triangular mesh")
    return mesh


def compute_stats(mesh: trimesh.Trimesh, path: str | Path) -> MeshStats:
    bbox_min, bbox_max = mesh.bounds
    extents = mesh.extents
    # Volume is only meaningful when the mesh is watertight; trimesh returns
    # a signed estimate otherwise, so clamp to abs() for reporting.
    volume = float(abs(mesh.volume)) if mesh.is_watertight else float(abs(mesh.volume))
    return MeshStats(
        path=Path(path),
        num_vertices=int(len(mesh.vertices)),
        num_faces=int(len(mesh.faces)),
        bbox_min=tuple(float(v) for v in bbox_min),
        bbox_max=tuple(float(v) for v in bbox_max),
        extents=tuple(float(v) for v in extents),
        volume_mm3=volume,
        surface_area_mm2=float(mesh.area),
        is_watertight=bool(mesh.is_watertight),
    )


def overhang_face_ratio(mesh: trimesh.Trimesh, max_angle_deg: float = 45.0) -> float:
    """Fraction of faces whose downward angle exceeds the printable threshold.

    Assumes +Z is up. A face is an overhang when the angle between its normal
    and -Z is less than (90 - max_angle_deg).
    """
    normals = mesh.face_normals
    down = np.array([0.0, 0.0, -1.0])
    cos_angles = normals @ down
    threshold = np.cos(np.deg2rad(90.0 - max_angle_deg))
    overhang = cos_angles > threshold
    if len(overhang) == 0:
        return 0.0
    return float(overhang.mean())


def fits_bed(stats: MeshStats, bed_x: float, bed_y: float, bed_z: float) -> bool:
    sx, sy, sz = stats.extents
    return sx <= bed_x and sy <= bed_y and sz <= bed_z
