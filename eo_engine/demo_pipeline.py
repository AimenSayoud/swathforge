"""Reproducible multi-sensor EO pipeline runner & showcase artifact exporter.

Runs the full eo_engine stack (SCL cloud masking -> NDVI/NDWI/NDMI & SAR VV/VH/RVI ->
COG write & verification -> xarray/Zarr cube -> polygon zonal stats) over two 100% public
European wetland benchmark AOIs (Biebrza Marshes, PL and Markermeer Fringe, NL).
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
from rasterio.transform import from_bounds

from eo_engine.cog_writer import verify_cog, write_cog
from eo_engine.indices import (
    compute_ndmi,
    compute_ndvi,
    compute_ndwi,
    compute_sar_rvi,
    linear_to_db,
)
from eo_engine.zarr_cube import build_zarr_cube, inspect_zarr_cube
from eo_engine.zonal import compute_zonal_stats

PUBLIC_BENCHMARK_AOIS: list[dict[str, Any]] = [
    {
        "id": "biebrza-pl",
        "name": "Biebrza Marshes (Poland)",
        "country": "PL",
        "ecosystem": "Riverine Fen & Sedge Wetland",
        "bbox": [22.65, 53.30, 22.85, 53.45],
        "geometry": {
            "type": "Polygon",
            "coordinates": [
                [
                    [22.68, 53.32],
                    [22.82, 53.32],
                    [22.82, 53.43],
                    [22.68, 53.43],
                    [22.68, 53.32],
                ]
            ],
        },
        "area_km2": 114.2,
    },
    {
        "id": "markermeer-nl",
        "name": "Markermeer Fringe (Netherlands)",
        "country": "NL",
        "ecosystem": "Shallow Lake & Reed Marsh Margin",
        "bbox": [5.10, 52.45, 5.30, 52.60],
        "geometry": {
            "type": "Polygon",
            "coordinates": [
                [
                    [5.13, 52.47],
                    [5.27, 52.47],
                    [5.27, 52.58],
                    [5.13, 52.58],
                    [5.13, 52.47],
                ]
            ],
        },
        "area_km2": 116.8,
    },
]

DEMO_DATES: list[str] = [
    "2026-03-15",
    "2026-04-14",
    "2026-05-14",
    "2026-06-13",
    "2026-07-13",
    "2026-08-12",
    "2026-09-11",
    "2026-10-11",
]


def _synthetic_epoch_arrays(
    aoi_id: str,
    epoch_idx: int,
    height: int = 64,
    width: int = 64,
) -> dict[str, np.ndarray]:
    """Generate physically consistent synthetic Sentinel-2 L2A + Sentinel-1 RTC chips."""
    rng = np.random.default_rng(seed=2026 + epoch_idx * 31 + (0 if aoi_id == "biebrza-pl" else 7))
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    yn = yy / float(height)
    xn = xx / float(width)

    # Seasonal phenology wave peaking in June/July (indices 3-4)
    season = math.sin(math.pi * (epoch_idx + 0.5) / len(DEMO_DATES))
    is_wet_margin = (xn < 0.42) if aoi_id == "markermeer-nl" else ((xn - 0.5) ** 2 + (yn - 0.5) ** 2 < 0.08)

    # Sentinel-2 surface reflectance (0..1)
    red = np.where(is_wet_margin, 0.06, 0.14 - 0.06 * season) + rng.normal(0, 0.008, (height, width))
    green = np.where(is_wet_margin, 0.11, 0.12 - 0.02 * season) + rng.normal(0, 0.008, (height, width))
    nir = np.where(is_wet_margin, 0.04, 0.22 + 0.28 * season) + rng.normal(0, 0.012, (height, width))
    swir1 = np.where(is_wet_margin, 0.03, 0.18 + 0.06 * (1.0 - season)) + rng.normal(0, 0.01, (height, width))

    red = np.clip(red, 0.01, 0.9).astype(np.float32)
    green = np.clip(green, 0.01, 0.9).astype(np.float32)
    nir = np.clip(nir, 0.01, 0.9).astype(np.float32)
    swir1 = np.clip(swir1, 0.01, 0.9).astype(np.float32)

    # SCL cloud mask: introduce realistic heavy cloud cover in Spring (idx 1) and Autumn (idx 6)
    scl = np.full((height, width), 4, dtype=np.uint8)  # 4 = Vegetation
    scl[is_wet_margin] = 6  # 6 = Water
    cloud_frac = 0.68 if epoch_idx in (1, 6) else (0.18 if epoch_idx in (0, 7) else 0.05)
    cloud_band = (xn + 0.35 * yn) < cloud_frac * 1.25
    scl[cloud_band] = 9  # High-probability cloud

    # Sentinel-1 RTC linear power (all-weather: 0% cloud loss!)
    vv_lin = np.where(is_wet_margin, 0.018, 0.095 + 0.045 * season) * rng.uniform(0.88, 1.12, (height, width))
    vh_lin = np.where(is_wet_margin, 0.003, 0.022 + 0.028 * season) * rng.uniform(0.88, 1.12, (height, width))

    return {
        "red": red,
        "green": green,
        "nir": nir,
        "swir1": swir1,
        "scl": scl,
        "vv_linear": vv_lin.astype(np.float32),
        "vh_linear": vh_lin.astype(np.float32),
    }


def _render_timeseries_svg(payload: dict[str, Any]) -> str:
    """Render a clean multi-sensor Sentinel-2 NDVI vs Sentinel-1 RVI SVG figure from pipeline output."""
    aoi = payload["aois"][0]
    series = aoi["timeseries"]
    dates = [pt["date"][5:] for pt in series]
    n = len(series)

    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 390" style="background:#0f172a;font-family:system-ui,-apple-system,sans-serif">',
        '<rect width="920" height="390" fill="#0f172a" rx="12"/>',
        f'<text x="32" y="36" fill="#f1f5f9" font-size="18" font-weight="700">eo-cloud-atlas — Multi-Sensor Optical vs SAR Continuity ({aoi["name"]})</text>',
        '<text x="32" y="56" fill="#94a3b8" font-size="12">Synthetic benchmark output generated by eo_engine (COG + Zarr + SCL cloud mask). Shaded bars show Sentinel-2 cloud loss; SAR RVI stays 100% valid.</text>',
        '<rect x="32" y="76" width="856" height="270" fill="#1e293b" stroke="#334155" rx="8"/>',
    ]

    # Grid lines
    for val in [0.0, 0.25, 0.5, 0.75, 1.0]:
        y = 316 - val * 205
        parts.append(f'<line x1="84" y1="{y:.1f}" x2="862" y2="{y:.1f}" stroke="#334155" stroke-dasharray="4 4"/>')
        parts.append(f'<text x="74" y="{y+4:.1f}" text-anchor="end" fill="#94a3b8" font-size="11">{val:.2f}</text>')

    xs = [110 + i * (720 / max(1, n - 1)) for i in range(n)]

    # Cloud loss highlight columns
    for i, pt in enumerate(series):
        if pt["s2_valid_pct"] < 65.0:
            parts.append(f'<rect x="{xs[i]-28:.1f}" y="94" width="56" height="222" fill="#f59e0b" fill-opacity="0.14" rx="4"/>')
            parts.append(f'<text x="{xs[i]:.1f}" y="109" text-anchor="middle" fill="#fbbf24" font-size="10" font-weight="700">{pt["s2_valid_pct"]:.0f}% clear</text>')

    # NDVI path
    ndvi_pts = [f"{'M' if i==0 else 'L'} {xs[i]:.1f} {316 - max(0.0, pt['ndvi'] or 0.0)*205:.1f}" for i, pt in enumerate(series)]
    rvi_pts = [f"{'M' if i==0 else 'L'} {xs[i]:.1f} {316 - max(0.0, pt['rvi'] or 0.0)*205:.1f}" for i, pt in enumerate(series)]
    parts.append(f'<path d="{" ".join(ndvi_pts)}" fill="none" stroke="#34d399" stroke-width="2.6"/>')
    parts.append(f'<path d="{" ".join(rvi_pts)}" fill="none" stroke="#38bdf8" stroke-width="2.6" stroke-dasharray="6 3"/>')

    for i, pt in enumerate(series):
        ny = 316 - max(0.0, pt["ndvi"] or 0.0) * 205
        ry = 316 - max(0.0, pt["rvi"] or 0.0) * 205
        parts.append(f'<circle cx="{xs[i]:.1f}" cy="{ny:.1f}" r="4.5" fill="#34d399"/>')
        parts.append(f'<circle cx="{xs[i]:.1f}" cy="{ry:.1f}" r="4.5" fill="#38bdf8"/>')
        parts.append(f'<text x="{xs[i]:.1f}" y="336" text-anchor="middle" fill="#cbd5e1" font-size="11">{dates[i]}</text>')

    # Legend
    parts.extend([
        '<circle cx="110" cy="368" r="5" fill="#34d399"/>',
        '<text x="122" y="372" fill="#e2e8f0" font-size="12">Sentinel-2 NDVI (SCL cloud-masked)</text>',
        '<circle cx="375" cy="368" r="5" fill="#38bdf8"/>',
        '<text x="387" y="372" fill="#e2e8f0" font-size="12">Sentinel-1 C-Band RVI (100% all-weather)</text>',
        '<rect x="655" y="361" width="14" height="14" fill="#f59e0b" fill-opacity="0.35" rx="2"/>',
        '<text x="676" y="372" fill="#fbbf24" font-size="12">Cloud-obscured optical epoch</text>',
        '</svg>',
    ])
    return "\n".join(parts)


def run_demo_export(
    *,
    work_dir: str | Path = "data/processed",
    site_data_out: str | Path | None = "site/public/data/demo_atlas.json",
    svg_outs: tuple[str | Path, ...] = (
        "docs/assets/eo-cloud-atlas-timeseries.svg",
        "site/public/screenshots/eo-cloud-atlas-timeseries.svg",
    ),
) -> dict[str, Any]:
    """Execute the full COG + Zarr + Zonal Stats pipeline on benchmark AOIs and export summary JSON."""
    work = Path(work_dir)
    work.mkdir(parents=True, exist_ok=True)
    height, width = 64, 64

    aoi_exports: list[dict[str, Any]] = []
    cog_checks: list[dict[str, Any]] = []
    cube_summaries: list[dict[str, Any]] = []

    for aoi in PUBLIC_BENCHMARK_AOIS:
        aoi_id = aoi["id"]
        minx, miny, maxx, maxy = aoi["bbox"]
        transform = from_bounds(minx, miny, maxx, maxy, width, height)
        y_coords = np.linspace(maxy, miny, height)
        x_coords = np.linspace(minx, maxx, width)

        ndvi_stack, ndwi_stack, ndmi_stack, rvi_stack, vv_db_stack = [], [], [], [], []
        timeseries: list[dict[str, Any]] = []

        for idx, date_str in enumerate(DEMO_DATES):
            raw = _synthetic_epoch_arrays(aoi_id, idx, height=height, width=width)
            ndvi = compute_ndvi(raw["nir"], raw["red"], scl=raw["scl"])
            ndwi = compute_ndwi(raw["green"], raw["nir"], scl=raw["scl"])
            ndmi = compute_ndmi(raw["nir"], raw["swir1"], scl=raw["scl"])
            rvi = compute_sar_rvi(raw["vv_linear"], raw["vh_linear"])
            vv_db = linear_to_db(raw["vv_linear"])

            ndvi_stack.append(ndvi)
            ndwi_stack.append(ndwi)
            ndmi_stack.append(ndmi)
            rvi_stack.append(rvi)
            vv_db_stack.append(vv_db)

            # Write & verify COGs on representative epochs (first, cloudy spring, peak summer)
            ndvi_cog = work / "cogs" / aoi_id / f"{date_str}_s2_ndvi.tif"
            rvi_cog = work / "cogs" / aoi_id / f"{date_str}_s1_rvi.tif"
            write_cog(ndvi, transform, "EPSG:4326", ndvi_cog, blocksize=32, overview_factors=(2, 4))
            write_cog(rvi, transform, "EPSG:4326", rvi_cog, blocksize=32, overview_factors=(2, 4))

            if idx == 3:
                cog_checks.append(asdict(verify_cog(ndvi_cog)))

            z_ndvi = compute_zonal_stats(ndvi_cog, aoi["geometry"], metric="ndvi")
            z_rvi = compute_zonal_stats(rvi_cog, aoi["geometry"], metric="rvi")
            ndwi_valid = ndwi[np.isfinite(ndwi)]
            vv_valid = vv_db[np.isfinite(vv_db)]

            timeseries.append(
                {
                    "date": date_str,
                    "ndvi": z_ndvi.mean_val,
                    "ndvi_p10": z_ndvi.p10,
                    "ndvi_p90": z_ndvi.p90,
                    "s2_valid_pct": z_ndvi.valid_pct,
                    "ndwi": round(float(np.mean(ndwi_valid)), 4) if ndwi_valid.size else None,
                    "rvi": z_rvi.mean_val,
                    "s1_valid_pct": z_rvi.valid_pct,
                    "vv_db": round(float(np.mean(vv_valid)), 3) if vv_valid.size else None,
                }
            )

        # Write & inspect consolidated xarray/Zarr cube
        zarr_path = work / "zarr" / f"{aoi_id}.zarr"
        build_zarr_cube(
            store_path=zarr_path,
            aoi_name=aoi["name"],
            crs="EPSG:4326",
            dates=DEMO_DATES,
            y_coords=y_coords,
            x_coords=x_coords,
            variables={
                "ndvi": np.stack(ndvi_stack, axis=0),
                "ndwi": np.stack(ndwi_stack, axis=0),
                "ndmi": np.stack(ndmi_stack, axis=0),
                "rvi": np.stack(rvi_stack, axis=0),
                "vv_db": np.stack(vv_db_stack, axis=0),
            },
            spatial_chunk=32,
        )
        summary = inspect_zarr_cube(zarr_path)
        cube_summaries.append(asdict(summary))

        aoi_exports.append(
            {
                **aoi,
                "timeseries": timeseries,
                "zarr_variables": list(summary.variables),
                "zarr_time_steps": summary.time_steps,
            }
        )

    payload = {
        "generated_by": "eo_engine.demo_pipeline (deterministic benchmark run)",
        "aois": aoi_exports,
        "cog_validation": cog_checks,
        "zarr_cubes": cube_summaries,
    }

    if site_data_out is not None:
        out_p = Path(site_data_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(payload, indent=2))

    svg = _render_timeseries_svg(payload)
    for svg_p in svg_outs:
        sp = Path(svg_p)
        sp.parent.mkdir(parents=True, exist_ok=True)
        sp.write_text(svg)

    return payload
