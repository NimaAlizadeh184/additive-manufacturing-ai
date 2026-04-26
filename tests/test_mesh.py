from __future__ import annotations

import trimesh

from am_ai.mesh import compute_stats, fits_bed, overhang_face_ratio


def _cube(size: float = 10.0) -> trimesh.Trimesh:
    return trimesh.creation.box(extents=(size, size, size))


def test_stats_for_unit_cube():
    mesh = _cube(10.0)
    stats = compute_stats(mesh, path="cube.stl")

    assert stats.num_vertices == 8
    assert stats.num_faces == 12
    assert stats.is_watertight is True
    assert stats.volume_mm3 == 1000.0
    assert stats.surface_area_mm2 == 600.0
    assert stats.extents == (10.0, 10.0, 10.0)


def test_overhang_ratio_cube_has_one_downward_face():
    # A cube has 6 axis-aligned faces; only the bottom face points straight down,
    # which is a 90-degree overhang from vertical (i.e. the print bed itself).
    mesh = _cube(10.0)
    ratio = overhang_face_ratio(mesh, max_angle_deg=45.0)
    # 2 of 12 triangles make up the bottom face -> 2/12.
    assert abs(ratio - (2 / 12)) < 1e-6


def test_fits_bed():
    mesh = _cube(10.0)
    stats = compute_stats(mesh, path="cube.stl")
    assert fits_bed(stats, 220, 220, 250) is True
    assert fits_bed(stats, 5, 220, 250) is False
