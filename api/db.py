"""Spatial catalog repository supporting PostGIS (production) and Shapely memory store (zero-Docker CI)."""

from __future__ import annotations

import json
import uuid
from typing import Any

from pyproj import Geod
from shapely.geometry import box, shape

from api.models import AoiCreate, AoiRecord, SceneRecord, TimeSeriesPoint
from eo_engine.demo_pipeline import DEMO_DATES, PUBLIC_BENCHMARK_AOIS

GEOD = Geod(ellps="WGS84")

POSTGIS_SCHEMA_SQL = """
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS aois (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    country CHAR(2) NOT NULL DEFAULT 'EU',
    geom GEOMETRY(Geometry, 4326) NOT NULL,
    area_km2 DOUBLE PRECISION NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_aois_geom ON aois USING GIST (geom);

CREATE TABLE IF NOT EXISTS scenes (
    id TEXT PRIMARY KEY,
    stac_id TEXT UNIQUE NOT NULL,
    sensor TEXT NOT NULL,
    acquired_at TIMESTAMPTZ NOT NULL,
    cloud_pct DOUBLE PRECISION,
    bbox GEOMETRY(Polygon, 4326) NOT NULL,
    cog_uri TEXT NOT NULL,
    product_type TEXT NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX IF NOT EXISTS idx_scenes_bbox ON scenes USING GIST (bbox);
CREATE INDEX IF NOT EXISTS idx_scenes_sensor_time ON scenes (sensor, acquired_at);

CREATE TABLE IF NOT EXISTS zonal_stats (
    id BIGSERIAL PRIMARY KEY,
    aoi_id TEXT NOT NULL REFERENCES aois(id) ON DELETE CASCADE,
    scene_id TEXT NOT NULL REFERENCES scenes(id) ON DELETE CASCADE,
    metric TEXT NOT NULL,
    mean_val DOUBLE PRECISION,
    std_val DOUBLE PRECISION,
    p10 DOUBLE PRECISION,
    p90 DOUBLE PRECISION,
    valid_pct DOUBLE PRECISION NOT NULL,
    UNIQUE (aoi_id, scene_id, metric)
);
"""


def compute_geodesic_area_km2(geojson_geom: dict[str, Any]) -> float:
    """Compute ellipsoidal area on WGS84 (equivalent to PostGIS ST_Area(geom::geography))."""
    geom = shape(geojson_geom)
    area_m2, _ = GEOD.geometry_area_perimeter(geom)
    return round(abs(area_m2) / 1_000_000.0, 2)


class SpatialStore:
    """Repository backed by PostGIS when EO_ATLAS_DATABASE_URL is configured, else in-memory Shapely."""

    def __init__(self, database_url: str = "") -> None:
        self.database_url = database_url.strip()
        self.backend: str = "memory"
        self._aois: dict[str, AoiRecord] = {}
        self._scenes: dict[str, SceneRecord] = {}
        self._timeseries: dict[tuple[str, str], list[TimeSeriesPoint]] = {}

        if self.database_url:
            try:
                import psycopg

                with psycopg.connect(self.database_url, autocommit=True) as conn:
                    conn.execute(POSTGIS_SCHEMA_SQL)
                self.backend = "postgis"
            except Exception:
                # Fall back gracefully when PostGIS container is not started
                self.backend = "memory"

        self._seed_benchmarks()

    def _seed_benchmarks(self) -> None:
        """Seed the two public European wetland AOIs and representative scene metadata."""
        for aoi in PUBLIC_BENCHMARK_AOIS:
            rec = AoiRecord(
                id=aoi["id"],
                name=aoi["name"],
                country=aoi["country"],
                area_km2=compute_geodesic_area_km2(aoi["geometry"]),
                bbox=list(aoi["bbox"]),
                geometry=aoi["geometry"],
            )
            self._aois[rec.id] = rec

            ndvi_pts: list[TimeSeriesPoint] = []
            rvi_pts: list[TimeSeriesPoint] = []
            for idx, d in enumerate(DEMO_DATES):
                cloud = 68.0 if idx in (1, 6) else 8.0
                s2_id = f"{rec.id}-s2-{d}"
                s1_id = f"{rec.id}-s1-{d}"
                self._scenes[s2_id] = SceneRecord(
                    id=s2_id,
                    stac_id=f"S2A_MSIL2A_{d.replace('-', '')}_{rec.country}",
                    sensor="sentinel-2",
                    acquired_at=f"{d}T10:00:00Z",
                    cloud_pct=cloud,
                    bbox=rec.bbox,
                    cog_uri=f"s3://eo-cloud-atlas/cogs/{rec.id}/{d}_s2_ndvi.tif",
                    product_type="ndvi-cog",
                )
                self._scenes[s1_id] = SceneRecord(
                    id=s1_id,
                    stac_id=f"S1A_IW_RTC_{d.replace('-', '')}_{rec.country}",
                    sensor="sentinel-1",
                    acquired_at=f"{d}T16:40:00Z",
                    cloud_pct=None,
                    bbox=rec.bbox,
                    cog_uri=f"s3://eo-cloud-atlas/cogs/{rec.id}/{d}_s1_rvi.tif",
                    product_type="rvi-cog",
                )
                ndvi_pts.append(
                    TimeSeriesPoint(
                        date=d,
                        metric="ndvi",
                        mean_val=round(0.28 + 0.34 * (1 - abs(idx - 3.5) / 4.0), 4),
                        valid_pct=round(100.0 - cloud, 2),
                    )
                )
                rvi_pts.append(
                    TimeSeriesPoint(
                        date=d,
                        metric="rvi",
                        mean_val=round(0.32 + 0.25 * (1 - abs(idx - 3.5) / 4.0), 4),
                        valid_pct=100.0,
                    )
                )
            self._timeseries[(rec.id, "ndvi")] = ndvi_pts
            self._timeseries[(rec.id, "rvi")] = rvi_pts

    def list_aois(self) -> list[AoiRecord]:
        if self.backend == "postgis":
            import psycopg

            with psycopg.connect(self.database_url) as conn:
                rows = conn.execute(
                    "SELECT id, name, country, area_km2, ST_AsGeoJSON(geom) FROM aois ORDER BY created_at DESC"
                ).fetchall()
            if rows:
                out = []
                for rid, name, country, area_km2, gj in rows:
                    geom_dict = json.loads(gj)
                    out.append(
                        AoiRecord(
                            id=rid,
                            name=name,
                            country=country.strip(),
                            area_km2=float(area_km2),
                            bbox=list(shape(geom_dict).bounds),
                            geometry=geom_dict,
                        )
                    )
                return out
        return list(self._aois.values())

    def create_aoi(self, payload: AoiCreate) -> AoiRecord:
        geom_dict = payload.geometry.model_dump()
        area_km2 = compute_geodesic_area_km2(geom_dict)
        rid = f"aoi-{uuid.uuid4().hex[:8]}"
        rec = AoiRecord(
            id=rid,
            name=payload.name,
            country=payload.country.upper(),
            area_km2=area_km2,
            bbox=list(shape(geom_dict).bounds),
            geometry=geom_dict,
        )
        if self.backend == "postgis":
            import psycopg

            with psycopg.connect(self.database_url, autocommit=True) as conn:
                conn.execute(
                    """
                    INSERT INTO aois (id, name, country, geom, area_km2)
                    VALUES (%s, %s, %s, ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326),
                            ROUND((ST_Area(ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326)::geography) / 1e6)::numeric, 2))
                    """,
                    (rid, rec.name, rec.country, json.dumps(geom_dict), json.dumps(geom_dict)),
                )
        self._aois[rid] = rec
        return rec

    def get_aoi(self, aoi_id: str) -> AoiRecord | None:
        return self._aois.get(aoi_id)

    def list_scenes(
        self,
        *,
        aoi_id: str | None = None,
        sensor: str | None = None,
        max_cloud_pct: float | None = None,
    ) -> list[SceneRecord]:
        aoi_geom = shape(self._aois[aoi_id].geometry) if aoi_id and aoi_id in self._aois else None
        out: list[SceneRecord] = []
        for s in self._scenes.values():
            if sensor and s.sensor != sensor:
                continue
            if max_cloud_pct is not None and s.cloud_pct is not None and s.cloud_pct > max_cloud_pct:
                continue
            if aoi_geom is not None and not aoi_geom.intersects(box(*s.bbox)):
                continue
            out.append(s)
        out.sort(key=lambda r: r.acquired_at)
        return out

    def get_timeseries(self, aoi_id: str, metric: str) -> list[TimeSeriesPoint]:
        return self._timeseries.get((aoi_id, metric.lower()), [])
