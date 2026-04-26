from __future__ import annotations

import io

import trimesh
from fastapi.testclient import TestClient

from am_ai.web.app import create_app


def _stl_bytes(size: float = 10.0) -> bytes:
    mesh = trimesh.creation.box(extents=(size, size, size))
    return mesh.export(file_type="stl")


def test_health():
    client = TestClient(create_app())
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_analyze_cube():
    client = TestClient(create_app())
    files = {"file": ("cube.stl", io.BytesIO(_stl_bytes(10.0)), "model/stl")}
    res = client.post("/api/analyze", files=files)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["filename"] == "cube.stl"
    assert data["stats"]["num_vertices"] == 8
    assert data["stats"]["num_faces"] == 12
    assert data["stats"]["is_watertight"] is True
    assert data["stats"]["volume_mm3"] == 1000.0


def test_analyze_with_bed_check():
    client = TestClient(create_app())
    files = {"file": ("cube.stl", io.BytesIO(_stl_bytes(10.0)), "model/stl")}
    res = client.post(
        "/api/analyze",
        files=files,
        data={"bed_x": "5", "bed_y": "5", "bed_z": "5"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["bed_check"] is not None
    assert data["bed_check"]["fits"] is False
    assert any("bed" in w.lower() for w in data["warnings"])


def test_unsupported_file_type():
    client = TestClient(create_app())
    files = {"file": ("notes.txt", io.BytesIO(b"hello"), "text/plain")}
    res = client.post("/api/analyze", files=files)
    assert res.status_code == 415


def test_index_page_served():
    client = TestClient(create_app())
    res = client.get("/")
    assert res.status_code == 200
    assert "am-ai" in res.text
