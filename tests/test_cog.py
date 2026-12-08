"""Unit tests for Cloud-Optimized GeoTIFF creation and structural validation."""

import numpy as np
import rasterio
from rasterio.transform import from_bounds

from eo_engine.cog_writer import verify_cog, write_cog


def test_write_and_verify_valid_cog(tmp_path):
    arr = np.linspace(-0.2, 0.8, 128 * 128, dtype=np.float32).reshape(128, 128)
    transform = from_bounds(22.65, 53.30, 22.85, 53.45, 128, 128)
    out = tmp_path / "biebrza_ndvi.tif"

    write_cog(arr, transform, "EPSG:4326", out, blocksize=64, overview_factors=(2, 4))
    report = verify_cog(out)

    assert report.is_valid, f"Unexpected COG errors: {report.errors}"
    assert report.is_tiled is True
    assert report.overviews == (2, 4)
    assert report.crs == "EPSG:4326"
    assert report.compression == "DEFLATE"


def test_verify_cog_rejects_strip_uncompressed_geotiff(tmp_path):
    bad = tmp_path / "strip_uncompressed.tif"
    arr = np.ones((1, 64, 64), dtype=np.float32)
    transform = from_bounds(5.1, 52.45, 5.3, 52.6, 64, 64)

    with rasterio.open(
        bad,
        "w",
        driver="GTiff",
        height=64,
        width=64,
        count=1,
        dtype="float32",
        crs="EPSG:4326",
        transform=transform,
        tiled=False,
    ) as dst:
        dst.write(arr)

    report = verify_cog(bad)
    assert report.is_valid is False
    assert any("tiled" in e.lower() for e in report.errors)
    assert any("overview" in e.lower() for e in report.errors)
