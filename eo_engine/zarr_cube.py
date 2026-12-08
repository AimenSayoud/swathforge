"""Multi-date xarray -> Zarr analytical cube builder and slicer."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import xarray as xr


@dataclass(frozen=True)
class CubeSummary:
    store_path: str
    aoi_name: str
    crs: str
    variables: tuple[str, ...]
    time_steps: int
    start_date: str
    end_date: str
    shape_yx: tuple[int, int]
    chunks: dict[str, tuple[int, ...]]


def build_zarr_cube(
    *,
    store_path: str | Path,
    aoi_name: str,
    crs: str,
    dates: list[str],
    y_coords: np.ndarray,
    x_coords: np.ndarray,
    variables: dict[str, np.ndarray],
    spatial_chunk: int = 64,
) -> Path:
    """Write a CF-style multi-date multi-sensor xarray Dataset into a chunked Zarr store.

    Parameters
    ----------
    dates:
        ISO-8601 acquisition dates (length T).
    variables:
        Mapping from metric name (e.g., ``ndvi``, ``ndwi``, ``rvi``, ``vv_db``) to a
        float32 array of shape ``(T, Y, X)``.
    """
    t_len = len(dates)
    y_len = len(y_coords)
    x_len = len(x_coords)

    data_vars: dict[str, Any] = {}
    for name, arr in variables.items():
        data = np.asarray(arr, dtype=np.float32)
        if data.shape != (t_len, y_len, x_len):
            raise ValueError(
                f"Variable '{name}' has shape {data.shape}; expected {(t_len, y_len, x_len)}"
            )
        data_vars[name] = (("time", "y", "x"), data)

    ds = xr.Dataset(
        data_vars=data_vars,
        coords={
            "time": ("time", np.array(dates, dtype="datetime64[ns]")),
            "y": ("y", np.asarray(y_coords, dtype=np.float64)),
            "x": ("x", np.asarray(x_coords, dtype=np.float64)),
        },
        attrs={
            "title": f"eo-cloud-atlas multi-sensor analytical cube ({aoi_name})",
            "aoi_name": aoi_name,
            "crs": crs,
            "conventions": "CF-1.8",
            "sensors": "Sentinel-1 RTC, Sentinel-2 L2A",
        },
    )

    chunk_y = min(spatial_chunk, y_len)
    chunk_x = min(spatial_chunk, x_len)
    encoding = {
        var: {"chunks": (1, chunk_y, chunk_x)}
        for var in data_vars
    }

    dest = Path(store_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    ds.to_zarr(dest, mode="w", consolidated=True, encoding=encoding)
    return dest


def inspect_zarr_cube(store_path: str | Path) -> CubeSummary:
    """Open a consolidated Zarr cube and return structured metadata."""
    p = Path(store_path)
    ds = xr.open_zarr(p, consolidated=True)
    times = [str(np.datetime_as_string(t, unit="D")) for t in ds["time"].values]
    first_var = next(iter(ds.data_vars))
    chunks = {
        str(k): tuple(int(c) for c in v)
        for k, v in dict(ds[first_var].chunksizes).items()
    }
    summary = CubeSummary(
        store_path=str(p),
        aoi_name=str(ds.attrs.get("aoi_name", "unknown")),
        crs=str(ds.attrs.get("crs", "")),
        variables=tuple(str(v) for v in ds.data_vars),
        time_steps=len(times),
        start_date=times[0] if times else "",
        end_date=times[-1] if times else "",
        shape_yx=(int(ds.sizes["y"]), int(ds.sizes["x"])),
        chunks=chunks,
    )
    ds.close()
    return summary


def slice_temporal_mean(
    store_path: str | Path,
    variable: str,
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[dict[str, Any]]:
    """Compute per-date spatial mean and valid fraction directly from the Zarr cube."""
    ds = xr.open_zarr(Path(store_path), consolidated=True)
    if variable not in ds.data_vars:
        available = sorted(str(v) for v in ds.data_vars)
        ds.close()
        raise KeyError(f"Variable '{variable}' not in cube. Available: {available}")

    da = ds[variable]
    if start_date or end_date:
        da = da.sel(time=slice(start_date, end_date))

    rows: list[dict[str, Any]] = []
    for i in range(da.sizes["time"]):
        frame = np.asarray(da.isel(time=i).values, dtype=np.float32)
        valid = frame[np.isfinite(frame)]
        valid_pct = round(100.0 * valid.size / max(1, frame.size), 2)
        rows.append(
            {
                "date": str(np.datetime_as_string(da["time"].values[i], unit="D")),
                "metric": variable,
                "mean": round(float(np.mean(valid)), 4) if valid.size else None,
                "std": round(float(np.std(valid)), 4) if valid.size else None,
                "valid_pct": valid_pct,
            }
        )
    ds.close()
    return rows
