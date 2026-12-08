"""Optical (Sentinel-2 L2A) and SAR (Sentinel-1 RTC) radiometric indices and SCL cloud masking."""

from __future__ import annotations

import numpy as np

# Sentinel-2 Scene Classification Layer (SCL) classes to mask as invalid:
# 0=NoData, 1=Saturated/Defective, 3=Cloud Shadow, 8=Cloud Medium, 9=Cloud High, 10=Thin Cirrus, 11=Snow/Ice
DEFAULT_INVALID_SCL_CLASSES: tuple[int, ...] = (0, 1, 3, 8, 9, 10, 11)


def scl_valid_mask(
    scl: np.ndarray,
    invalid_classes: tuple[int, ...] = DEFAULT_INVALID_SCL_CLASSES,
) -> np.ndarray:
    """Return boolean mask where True indicates cloud/shadow/nodata-free pixels."""
    arr = np.asarray(scl)
    return ~np.isin(arr, invalid_classes)


def normalized_difference(
    band_a: np.ndarray,
    band_b: np.ndarray,
    valid_mask: np.ndarray | None = None,
    eps: float = 1e-6,
) -> np.ndarray:
    """Compute (a - b) / (a + b) safely in float32, preserving NaN outside valid_mask."""
    a = np.asarray(band_a, dtype=np.float32)
    b = np.asarray(band_b, dtype=np.float32)
    denom = a + b
    out = np.full(a.shape, np.nan, dtype=np.float32)

    ok = np.isfinite(a) & np.isfinite(b) & (np.abs(denom) > eps)
    if valid_mask is not None:
        ok &= np.asarray(valid_mask, dtype=bool)

    out[ok] = (a[ok] - b[ok]) / denom[ok]
    return np.clip(out, -1.0, 1.0, out=out, where=ok)


def compute_ndvi(
    nir: np.ndarray, red: np.ndarray, scl: np.ndarray | None = None
) -> np.ndarray:
    """Sentinel-2 Normalized Difference Vegetation Index: (B08 - B04) / (B08 + B04)."""
    mask = scl_valid_mask(scl) if scl is not None else None
    return normalized_difference(nir, red, valid_mask=mask)


def compute_ndwi(
    green: np.ndarray, nir: np.ndarray, scl: np.ndarray | None = None
) -> np.ndarray:
    """McFeeters Normalized Difference Water Index: (B03 - B08) / (B03 + B08)."""
    mask = scl_valid_mask(scl) if scl is not None else None
    return normalized_difference(green, nir, valid_mask=mask)


def compute_ndmi(
    nir: np.ndarray, swir1: np.ndarray, scl: np.ndarray | None = None
) -> np.ndarray:
    """Normalized Difference Moisture Index: (B08 - B11) / (B08 + B11)."""
    mask = scl_valid_mask(scl) if scl is not None else None
    return normalized_difference(nir, swir1, valid_mask=mask)


def linear_to_db(power: np.ndarray, floor: float = 1e-6) -> np.ndarray:
    """Convert linear SAR backscatter (gamma0/sigma0) to decibels (dB) with NaN preservation."""
    arr = np.asarray(power, dtype=np.float32)
    out = np.full(arr.shape, np.nan, dtype=np.float32)
    ok = np.isfinite(arr) & (arr > 0.0)
    out[ok] = 10.0 * np.log10(np.maximum(arr[ok], floor))
    return out


def compute_sar_rvi(vv_linear: np.ndarray, vh_linear: np.ndarray) -> np.ndarray:
    """Dual-pol Sentinel-1 Radar Vegetation Index: 4 * VH / (VV + VH) in linear power."""
    vv = np.asarray(vv_linear, dtype=np.float32)
    vh = np.asarray(vh_linear, dtype=np.float32)
    denom = vv + vh
    out = np.full(vv.shape, np.nan, dtype=np.float32)
    ok = np.isfinite(vv) & np.isfinite(vh) & (vv > 0.0) & (vh >= 0.0) & (denom > 1e-6)
    out[ok] = (4.0 * vh[ok]) / denom[ok]
    return np.clip(out, 0.0, 2.0, out=out, where=ok)


def compute_vh_vv_ratio_db(vv_linear: np.ndarray, vh_linear: np.ndarray) -> np.ndarray:
    """Cross-pol ratio 10*log10(VH / VV) in dB (sensitive to canopy structure & flooding)."""
    vv = np.asarray(vv_linear, dtype=np.float32)
    vh = np.asarray(vh_linear, dtype=np.float32)
    out = np.full(vv.shape, np.nan, dtype=np.float32)
    ok = np.isfinite(vv) & np.isfinite(vh) & (vv > 1e-6) & (vh > 1e-6)
    out[ok] = 10.0 * np.log10(vh[ok] / vv[ok])
    return out
