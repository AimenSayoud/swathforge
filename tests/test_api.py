"""FastAPI TestClient integration tests for AOI spatial validation, scene queries & time-series."""

from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def test_health_and_seeded_benchmark_aois():
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["aois_count"] >= 2
    assert body["scenes_count"] >= 16

    aois = client.get("/api/aois").json()
    ids = {a["id"] for a in aois}
    assert {"biebrza-pl", "markermeer-nl"}.issubset(ids)


def test_create_aoi_computes_geodesic_area_and_rejects_bowtie():
    valid_payload = {
        "name": "Wadden Test Cell",
        "country": "NL",
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[5.15, 52.50], [5.25, 52.50], [5.25, 52.56], [5.15, 52.56], [5.15, 52.50]]],
        },
    }
    r = client.post("/api/aois", json=valid_payload)
    assert r.status_code == 201
    created = r.json()
    assert created["country"] == "NL"
    assert 40.0 < created["area_km2"] < 55.0

    # Self-intersecting bow-tie polygon must fail Pydantic validation
    bad_payload = {
        "name": "Invalid Bowtie",
        "country": "PL",
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[0, 0], [1, 1], [1, 0], [0, 1], [0, 0]]],
        },
    }
    r_bad = client.post("/api/aois", json=bad_payload)
    assert r_bad.status_code == 422


def test_scenes_spatial_and_cloud_filters_and_timeseries():
    s2_clear = client.get("/api/scenes", params={"aoi_id": "biebrza-pl", "sensor": "sentinel-2", "max_cloud_pct": 25})
    assert s2_clear.status_code == 200
    scenes = s2_clear.json()
    assert len(scenes) >= 4
    assert all(s["sensor"] == "sentinel-2" and s["cloud_pct"] <= 25 for s in scenes)

    ts = client.get("/api/timeseries", params={"aoi_id": "biebrza-pl", "metric": "rvi"})
    assert ts.status_code == 200
    pts = ts.json()
    assert len(pts) == 8
    assert all(p["valid_pct"] == 100.0 for p in pts)

    missing = client.get("/api/timeseries", params={"aoi_id": "does-not-exist", "metric": "ndvi"})
    assert missing.status_code == 404
