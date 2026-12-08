"""Unit tests for Sentinel-2 SCL cloud masking, optical indices, and Sentinel-1 SAR metrics."""

import numpy as np

from eo_engine.indices import (
    compute_ndmi,
    compute_ndvi,
    compute_ndwi,
    compute_sar_rvi,
    compute_vh_vv_ratio_db,
    linear_to_db,
    scl_valid_mask,
)


def test_scl_cloud_mask_blocks_clouds_shadows_and_nodata():
    scl = np.array([[4, 5, 6], [0, 3, 9], [8, 10, 11]], dtype=np.uint8)
    mask = scl_valid_mask(scl)
    assert mask.tolist() == [[True, True, True], [False, False, False], [False, False, False]]


def test_ndvi_ndwi_ndmi_respect_bounds_and_scl_mask():
    nir = np.array([[0.50, 0.05], [0.40, 0.40]], dtype=np.float32)
    red = np.array([[0.10, 0.05], [0.10, 0.10]], dtype=np.float32)
    green = np.array([[0.12, 0.15], [0.10, 0.10]], dtype=np.float32)
    swir1 = np.array([[0.20, 0.02], [0.15, 0.15]], dtype=np.float32)
    scl = np.array([[4, 6], [9, 3]], dtype=np.uint8)  # bottom row is cloud + shadow

    ndvi = compute_ndvi(nir, red, scl=scl)
    ndwi = compute_ndwi(green, nir, scl=scl)
    ndmi = compute_ndmi(nir, swir1, scl=scl)

    assert np.isclose(ndvi[0, 0], (0.50 - 0.10) / 0.60, atol=1e-5)
    assert np.isclose(ndwi[0, 1], (0.15 - 0.05) / 0.20, atol=1e-5)
    assert np.isclose(ndmi[0, 0], (0.50 - 0.20) / 0.70, atol=1e-5)
    assert np.isnan(ndvi[1, 0]) and np.isnan(ndvi[1, 1])
    assert np.isnan(ndwi[1, 0]) and np.isnan(ndmi[1, 1])


def test_sar_rvi_db_and_ratio_preserve_nan_and_physical_range():
    vv = np.array([[0.10, 0.0, np.nan]], dtype=np.float32)
    vh = np.array([[0.025, 0.01, 0.02]], dtype=np.float32)

    rvi = compute_sar_rvi(vv, vh)
    db = linear_to_db(vv)
    ratio = compute_vh_vv_ratio_db(vv, vh)

    assert np.isclose(rvi[0, 0], 4.0 * 0.025 / 0.125, atol=1e-5)
    assert np.isclose(db[0, 0], -10.0, atol=1e-4)
    assert np.isclose(ratio[0, 0], 10.0 * np.log10(0.25), atol=1e-4)
    assert np.isnan(rvi[0, 1]) and np.isnan(rvi[0, 2])
    assert np.isnan(db[0, 1]) and np.isnan(ratio[0, 1])
