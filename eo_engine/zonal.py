"""Polygon-to-raster zonal statistics with automatic CRS reprojection."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.features import geometry_mask
from rasterio.mask import mask as rio_mask
from shapely.geometry import mapping, shape
from shapely.ops import transform as shapely_transform


@dataclass(frozen=True)
class ZonalResult:
    metric: str
    mean_val: float | None
    std_val: float | None
    p10: float | None
    p90: float | None
    valid_pct: float
    pixel_count: int


def reproject_geojson(geojson_geom: dict[str, Any], src_crs: str, dst_crs: str) -> dict[str, Any]:
    """Reproject a GeoJSON geometry dict from src_crs to dst_crs."""
    geom = shape(geojson_geom)
    if src_crs.upper() == dst_crs.upper():
        return dict(mapping(geom))
    transformer = Transformer.from_crs(src_crs, dst_crs, always_xy=True)
    projected = shapely_transform(transformer.transform, geom)
    return dict(mapping(projected))


def compute_zonal_stats(
    raster_path: str | Path,
    aoi_geojson: dict[str, Any],
    *,
    metric: str,
    aoi_crs: str = "EPSG:4326",
) -> ZonalResult:
    """Mask a GeoTIFF/COG with a GeoJSON polygon and compute robust zonal summary stats."""
    with rasterio.open(Path(raster_path)) as src:
        dst_crs = src.crs.to_string() if src.crs else aoi_crs
        proj_geom = reproject_geojson(aoi_geojson, aoi_crs, dst_crs)
        clipped, out_transform = rio_mask(src, [proj_geom], crop=True, filled=True)
        band = np.asarray(clipped[0], dtype=np.float32)

        poly_mask = geometry_mask([proj_geom], out_shape=band.shape, transform=out_transform, invert=True)
        in_poly = band[poly_mask]
        total_in_poly = int(in_poly.size)

        if src.nodata is not None and not np.isnan(src.nodata):
            valid = in_poly[np.isfinite(in_poly) & (in_poly != np.float32(src.nodata))]
        else:
            valid = in_poly[np.isfinite(in_poly)]

        if total_in_poly == 0 or valid.size == 0:
            return ZonalResult(
                metric=metric,
                mean_val=None,
                std_val=None,
                p10=None,
                p90=None,
                valid_pct=0.0,
                pixel_count=0,
            )

        return ZonalResult(
            metric=metric,
            mean_val=round(float(np.mean(valid)), 4),
            std_val=round(float(np.std(valid)), 4),
            p10=round(float(np.percentile(valid, 10)), 4),
            p90=round(float(np.percentile(valid, 90)), 4),
            valid_pct=round(100.0 * float(valid.size) / float(total_in_poly), 2),
            pixel_count=int(valid.size),
        )
