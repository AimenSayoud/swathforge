"""FastAPI application for eo-cloud-atlas (PostGIS spatial queries + optional TiTiler COG tiles)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from api.db import SpatialStore
from api.models import AoiCreate, AoiRecord, HealthResponse, SceneRecord, TimeSeriesPoint
from eo_engine.config import settings
from eo_engine.zarr_cube import inspect_zarr_cube

store = SpatialStore(database_url=settings.database_url)

app = FastAPI(
    title="eo-cloud-atlas API",
    version="0.1.0",
    description=(
        "Cloud-native Sentinel-1 SAR & Sentinel-2 Optical platform: "
        "STAC discovery, COG & xarray/Zarr cubes, PostGIS spatial queries, and TiTiler dynamic tiles."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Optional dynamic COG tiling via TiTiler when installed (`pip install ".[cloud]"`)
TITILER_ENABLED = False
try:
    from titiler.core.factory import TilerFactory

    cog_tiler = TilerFactory()
    app.include_router(cog_tiler.router, prefix="/tiles", tags=["Dynamic COG Tiles (TiTiler)"])
    TITILER_ENABLED = True
except ImportError:
    TITILER_ENABLED = False


@app.get("/health", response_model=HealthResponse, tags=["System"])
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        backend="postgis" if store.backend == "postgis" else "memory",
        titiler_enabled=TITILER_ENABLED,
        aois_count=len(store.list_aois()),
        scenes_count=len(store.list_scenes()),
    )


@app.get("/api/aois", response_model=list[AoiRecord], tags=["AOIs"])
def list_aois() -> list[AoiRecord]:
    return store.list_aois()


@app.post("/api/aois", response_model=AoiRecord, status_code=201, tags=["AOIs"])
def create_aoi(payload: AoiCreate) -> AoiRecord:
    return store.create_aoi(payload)


@app.get("/api/scenes", response_model=list[SceneRecord], tags=["Scenes"])
def list_scenes(
    aoi_id: str | None = Query(default=None),
    sensor: str | None = Query(default=None, pattern="^(sentinel-1|sentinel-2)$"),
    max_cloud_pct: float | None = Query(default=None, ge=0.0, le=100.0),
) -> list[SceneRecord]:
    if aoi_id is not None and store.get_aoi(aoi_id) is None:
        raise HTTPException(status_code=404, detail=f"AOI '{aoi_id}' not found")
    return store.list_scenes(aoi_id=aoi_id, sensor=sensor, max_cloud_pct=max_cloud_pct)


@app.get("/api/timeseries", response_model=list[TimeSeriesPoint], tags=["Analytics"])
def get_timeseries(
    aoi_id: str = Query(...),
    metric: str = Query(default="ndvi", pattern="^(ndvi|ndwi|ndmi|rvi|vv_db)$"),
) -> list[TimeSeriesPoint]:
    if store.get_aoi(aoi_id) is None:
        raise HTTPException(status_code=404, detail=f"AOI '{aoi_id}' not found")
    return store.get_timeseries(aoi_id, metric)


@app.get("/api/cubes", tags=["Zarr Cubes"])
def list_zarr_cubes() -> list[dict[str, Any]]:
    zarr_root = Path(settings.local_data_dir) / "zarr"
    if not zarr_root.exists():
        return []
    out: list[dict[str, Any]] = []
    for p in sorted(zarr_root.glob("*.zarr")):
        summary = inspect_zarr_cube(p)
        out.append(summary.__dict__)
    return out
