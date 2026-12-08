"""Unit tests for multi-date xarray -> Zarr analytical cubes."""

import numpy as np
import pytest

from eo_engine.zarr_cube import build_zarr_cube, inspect_zarr_cube, slice_temporal_mean


def test_build_inspect_and_slice_zarr_cube(tmp_path):
    dates = ["2026-04-01", "2026-05-01", "2026-06-01"]
    y = np.linspace(53.45, 53.30, 32)
    x = np.linspace(22.65, 22.85, 32)

    ndvi = np.stack(
        [
            np.full((32, 32), 0.30, dtype=np.float32),
            np.full((32, 32), 0.55, dtype=np.float32),
            np.full((32, 32), 0.72, dtype=np.float32),
        ],
        axis=0,
    )
    ndvi[1, :16, :] = np.nan  # 50% cloud-masked on May acquisition
    rvi = np.full((3, 32, 32), 0.45, dtype=np.float32)

    store = tmp_path / "biebrza.zarr"
    build_zarr_cube(
        store_path=store,
        aoi_name="Biebrza Marshes",
        crs="EPSG:4326",
        dates=dates,
        y_coords=y,
        x_coords=x,
        variables={"ndvi": ndvi, "rvi": rvi},
        spatial_chunk=16,
    )

    summary = inspect_zarr_cube(store)
    assert summary.aoi_name == "Biebrza Marshes"
    assert summary.crs == "EPSG:4326"
    assert summary.time_steps == 3
    assert set(summary.variables) == {"ndvi", "rvi"}
    assert summary.shape_yx == (32, 32)

    series = slice_temporal_mean(store, "ndvi", start_date="2026-04-15", end_date="2026-06-15")
    assert len(series) == 2
    assert series[0]["date"] == "2026-05-01"
    assert series[0]["valid_pct"] == 50.0
    assert np.isclose(series[0]["mean"], 0.55, atol=1e-4)
    assert series[1]["valid_pct"] == 100.0

    with pytest.raises(KeyError):
        slice_temporal_mean(store, "nonexistent_var")
