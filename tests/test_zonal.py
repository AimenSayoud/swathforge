"""Unit tests for polygon-to-raster zonal statistics and CRS reprojection."""

import numpy as np
from rasterio.transform import from_bounds

from eo_engine.cog_writer import write_cog
from eo_engine.zonal import compute_zonal_stats, reproject_geojson


def test_zonal_stats_with_nodata_and_utm_reprojection(tmp_path):
    # Create a UTM Zone 34N raster over eastern Poland (~22.7E, 53.35N)
    # Approximate UTM 34N bounds covering [22.65..22.85, 53.30..53.45]
    minx, miny, maxx, maxy = 609000.0, 5906000.0, 623000.0, 5924000.0
    arr = np.full((64, 64), 0.60, dtype=np.float32)
    arr[:32, :] = np.nan  # Top half cloud-masked

    cog = tmp_path / "utm_ndvi.tif"
    write_cog(arr, from_bounds(minx, miny, maxx, maxy, 64, 64), "EPSG:32634", cog, blocksize=32)

    # Polygon defined in WGS84 (EPSG:4326) inside the UTM raster
    aoi_4326 = {
        "type": "Polygon",
        "coordinates": [
            [
                [22.68, 53.31],
                [22.80, 53.31],
                [22.80, 53.42],
                [22.68, 53.42],
                [22.68, 53.31],
            ]
        ],
    }

    projected = reproject_geojson(aoi_4326, "EPSG:4326", "EPSG:32634")
    assert projected["type"] == "Polygon"

    res = compute_zonal_stats(cog, aoi_4326, metric="ndvi", aoi_crs="EPSG:4326")
    assert res.metric == "ndvi"
    assert res.pixel_count > 0
    assert 20.0 < res.valid_pct < 85.0
    assert np.isclose(res.mean_val, 0.60, atol=1e-4)
