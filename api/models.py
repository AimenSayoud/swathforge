"""Pydantic v2 contracts for GeoJSON AOIs, STAC scenes, and zonal time-series."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator
from shapely.geometry import shape


class GeoJsonPolygon(BaseModel):
    type: Literal["Polygon", "MultiPolygon"]
    coordinates: list[Any]

    @field_validator("coordinates")
    @classmethod
    def validate_geometry(cls, v: list[Any], info: Any) -> list[Any]:
        gtype = info.data.get("type", "Polygon")
        geom = shape({"type": gtype, "coordinates": v})
        if geom.is_empty or not geom.is_valid:
            raise ValueError("Invalid or self-intersecting GeoJSON polygon geometry.")
        return v


class AoiCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    country: str = Field(default="EU", min_length=2, max_length=2)
    geometry: GeoJsonPolygon


class AoiRecord(BaseModel):
    id: str
    name: str
    country: str
    area_km2: float
    bbox: list[float]
    geometry: dict[str, Any]


class SceneRecord(BaseModel):
    id: str
    stac_id: str
    sensor: Literal["sentinel-1", "sentinel-2"]
    acquired_at: str
    cloud_pct: float | None = None
    bbox: list[float]
    cog_uri: str
    product_type: str


class TimeSeriesPoint(BaseModel):
    date: str
    metric: str
    mean_val: float | None
    p10: float | None = None
    p90: float | None = None
    valid_pct: float


class HealthResponse(BaseModel):
    status: Literal["ok"]
    backend: Literal["postgis", "memory"]
    titiler_enabled: bool
    aois_count: int
    scenes_count: int
