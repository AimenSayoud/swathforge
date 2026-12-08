"""Cloud-Optimized GeoTIFF (COG) writer, structural validator, and S3/MinIO uploader."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import Affine


@dataclass(frozen=True)
class CogValidationReport:
    path: str
    is_valid: bool
    is_tiled: bool
    block_shapes: tuple[tuple[int, int], ...]
    overviews: tuple[int, ...]
    crs: str
    compression: str | None
    errors: tuple[str, ...]


def write_cog(
    array: np.ndarray,
    transform: Affine,
    crs: str,
    out_path: str | Path,
    *,
    nodata: float = float("nan"),
    blocksize: int = 256,
    overview_factors: tuple[int, ...] = (2, 4, 8),
    tags: dict[str, str] | None = None,
) -> Path:
    """Write a single-band or multi-band float32 array as a tiled, overview-enabled COG."""
    data = np.asarray(array, dtype=np.float32)
    if data.ndim == 2:
        data = data[np.newaxis, :, :]
    if data.ndim != 3:
        raise ValueError(f"Expected 2D or 3D array, got shape {data.shape}")

    count, height, width = data.shape
    dest = Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)

    # Ensure blocksize is a multiple of 16 and not larger than raster when writing small test tiles
    eff_block = max(16, (min(blocksize, max(height, width)) // 16) * 16)
    if eff_block < 16:
        eff_block = 16

    profile: dict[str, Any] = {
        "driver": "GTiff",
        "height": height,
        "width": width,
        "count": count,
        "dtype": "float32",
        "crs": crs,
        "transform": transform,
        "nodata": nodata,
        "tiled": True,
        "blockxsize": eff_block,
        "blockysize": eff_block,
        "compress": "DEFLATE",
        "predictor": 3,
        "interleave": "band",
    }

    # Write intermediate tiled GeoTIFF with overviews, then rewrite with COPY_SRC_OVERVIEWS
    # so overview IFDs precede full-resolution image data (standard COG layout).
    tmp_path = dest.with_suffix(".tmp.tif")
    with rasterio.open(tmp_path, "w", **profile) as dst:
        dst.write(data)
        if tags:
            dst.update_tags(**tags)
        applicable = [f for f in overview_factors if height // f >= 1 and width // f >= 1]
        if applicable:
            dst.build_overviews(applicable, Resampling.average)
            dst.update_tags(ns="rio_overview", resampling="average")

    cog_profile = {**profile, "copy_src_overviews": True}
    with rasterio.open(tmp_path) as src:
        with rasterio.open(dest, "w", **cog_profile) as dst:
            dst.write(src.read())
            if tags:
                dst.update_tags(**tags)
            applicable = [f for f in overview_factors if height // f >= 1 and width // f >= 1]
            if applicable and not dst.overviews(1):
                dst.build_overviews(applicable, Resampling.average)

    tmp_path.unlink(missing_ok=True)
    return dest


def verify_cog(path: str | Path, require_overviews: bool = True) -> CogValidationReport:
    """Validate that a GeoTIFF has valid CRS, internal tiling, compression, and overviews."""
    p = Path(path)
    errors: list[str] = []
    with rasterio.open(p) as src:
        is_tiled = bool(src.profile.get("tiled", False))
        block_shapes = tuple(src.block_shapes)
        overviews = tuple(src.overviews(1))
        crs_str = src.crs.to_string() if src.crs else ""
        compression = src.compression.value if src.compression else None

        if not crs_str:
            errors.append("Missing CRS definition.")
        if not is_tiled:
            errors.append("GeoTIFF is strip-organized instead of internally tiled.")
        if require_overviews and len(overviews) == 0:
            errors.append("Missing internal overview pyramid levels.")
        if compression is None:
            errors.append("Uncompressed GeoTIFF (expected DEFLATE/LZW/ZSTD).")

    return CogValidationReport(
        path=str(p),
        is_valid=len(errors) == 0,
        is_tiled=is_tiled,
        block_shapes=block_shapes,
        overviews=overviews,
        crs=crs_str,
        compression=compression,
        errors=tuple(errors),
    )


def upload_to_s3(
    local_path: str | Path,
    bucket: str,
    key: str,
    *,
    endpoint_url: str | None = None,
    access_key: str | None = None,
    secret_key: str | None = None,
    region: str = "eu-central-1",
) -> str:
    """Upload a COG or Zarr artifact to MinIO or AWS S3 and return its s3:// URI."""
    import boto3

    client = boto3.client(
        "s3",
        endpoint_url=endpoint_url,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name=region,
    )
    client.upload_file(str(local_path), bucket, key)
    return f"s3://{bucket}/{key}"
