"""Fetch REAL 2025 Sentinel-2 L2A & Sentinel-1 RTC satellite data from Microsoft Planetary Computer STAC.

Streams only the Biebrza Marshes (Poland) AOI window directly from cloud COGs via HTTP Range requests,
computes real NDVI/NDWI/NDMI & SAR VV/VH/RVI, saves CSV/GeoJSON datasets into `results/`, and renders
publication-grade satellite maps & time-series figures for the README and Next.js showcase.
"""

from __future__ import annotations

import csv
import json
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import planetary_computer
from pystac_client import Client
from rasterio.io import MemoryFile

from eo_engine.indices import compute_ndmi, compute_ndvi, compute_ndwi, compute_sar_rvi, linear_to_db

# Biebrza Marshes, Poland (100% public European wetland landmark — zero Rzecin overlap)
AOI_NAME = "Biebrza Marshes (Poland)"
AOI_BBOX_4326 = (22.65, 53.30, 22.85, 53.45)  # minx, miny, maxx, maxy
OUT_W, OUT_H = 320, 240  # crisp map resolution streamed directly via Planetary Computer TiTiler bbox GeoTIFF


def _read_pc_bbox_bands(
    collection: str,
    item_id: str,
    assets: list[str],
    bbox_4326: tuple[float, float, float, float],
    out_w: int = OUT_W,
    out_h: int = OUT_H,
) -> tuple[dict[str, np.ndarray], str]:
    minx, miny, maxx, maxy = bbox_4326
    params = [("collection", collection), ("item", item_id)] + [("assets", a) for a in assets]
    qs = urllib.parse.urlencode(params)
    url = f"https://planetarycomputer.microsoft.com/api/data/v1/item/bbox/{minx},{miny},{maxx},{maxy}/{out_w}x{out_h}.tif?{qs}"
    with urllib.request.urlopen(url, timeout=45) as resp:
        raw = resp.read()
    with MemoryFile(raw) as mem:
        with mem.open() as src:
            arr = src.read()
            crs = src.crs.to_string() if src.crs else "EPSG:4326"
            return {a: arr[i] for i, a in enumerate(assets)}, crs


def _stretch_rgb(r: np.ndarray, g: np.ndarray, b: np.ndarray) -> np.ndarray:
    rgb = np.stack([r, g, b], axis=-1).astype(np.float32) / 10000.0
    p2, p98 = np.nanpercentile(rgb[rgb > 0], [2, 98]) if np.any(rgb > 0) else (0.0, 0.3)
    rgb = np.clip((rgb - p2) / max(1e-4, p98 - p2), 0.0, 1.0)
    return rgb


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    results_dir = root / "results"
    fig_dir = results_dir / "figures"
    maps_dir = root / "site" / "public" / "maps"
    ss_dir = root / "site" / "public" / "screenshots"
    docs_assets = root / "docs" / "assets"
    for d in (results_dir, fig_dir, maps_dir, ss_dir, docs_assets):
        d.mkdir(parents=True, exist_ok=True)

    catalog = Client.open(
        "https://planetarycomputer.microsoft.com/api/stac/v1",
        modifier=planetary_computer.sign_inplace,
    )

    print("1. Querying Planetary Computer STAC for 2025 Sentinel-2 L2A scenes over Biebrza...")
    s2_search = catalog.search(
        collections=["sentinel-2-l2a"],
        bbox=list(AOI_BBOX_4326),
        datetime="2025-04-01/2025-10-15",
        query={"eo:cloud_cover": {"lt": 75}},
        max_items=40,
    )
    s2_items = sorted(list(s2_search.items()), key=lambda it: it.properties["datetime"])
    # Pick up to 8 well-spaced dates across the season (include 1-2 cloudy dates + best clear summer date)
    step = max(1, len(s2_items) // 8)
    s2_selected = s2_items[::step][:8]
    print(f"   Found {len(s2_items)} S2 scenes; streaming {len(s2_selected)} seasonal epochs...")

    print("2. Querying Planetary Computer STAC for 2025 Sentinel-1 RTC scenes over Biebrza...")
    s1_search = catalog.search(
        collections=["sentinel-1-rtc"],
        bbox=list(AOI_BBOX_4326),
        datetime="2025-04-01/2025-10-15",
        max_items=30,
    )
    s1_items = sorted(list(s1_search.items()), key=lambda it: it.properties["datetime"])
    step1 = max(1, len(s1_items) // 8)
    s1_selected = s1_items[::step1][:8]
    print(f"   Found {len(s1_items)} S1 RTC scenes; streaming {len(s1_selected)} seasonal epochs...")

    scenes_rows: list[dict[str, Any]] = []
    ts_rows: list[dict[str, Any]] = []

    best_s2: dict[str, Any] | None = None
    best_s2_clear = -1.0

    for item in s2_selected:
        dt = item.properties["datetime"][:10]
        cloud = float(item.properties.get("eo:cloud_cover", 0.0))
        bands, crs = _read_pc_bbox_bands(
            "sentinel-2-l2a", item.id, ["B04", "B03", "B02", "B08", "B11", "SCL"], AOI_BBOX_4326
        )
        b04, b03, b02 = bands["B04"], bands["B03"], bands["B02"]
        b08, b11, scl = bands["B08"], bands["B11"], bands["SCL"]

        ndvi = compute_ndvi(b08 / 10000.0, b04 / 10000.0, scl=scl)
        ndwi = compute_ndwi(b03 / 10000.0, b08 / 10000.0, scl=scl)
        ndmi = compute_ndmi(b08 / 10000.0, b11 / 10000.0, scl=scl)

        valid_ndvi = ndvi[np.isfinite(ndvi)]
        valid_ndwi = ndwi[np.isfinite(ndwi)]
        valid_ndmi = ndmi[np.isfinite(ndmi)]
        clear_pct = round(100.0 * valid_ndvi.size / ndvi.size, 2)

        scenes_rows.append({
            "stac_id": item.id, "sensor": "sentinel-2-l2a", "date": dt,
            "cloud_pct": round(cloud, 2), "crs": crs, "clear_valid_pct": clear_pct,
        })
        ts_rows.append({
            "date": dt, "sensor": "sentinel-2", "stac_id": item.id,
            "ndvi_mean": round(float(np.mean(valid_ndvi)), 4) if valid_ndvi.size else None,
            "ndwi_mean": round(float(np.mean(valid_ndwi)), 4) if valid_ndwi.size else None,
            "ndmi_mean": round(float(np.mean(valid_ndmi)), 4) if valid_ndmi.size else None,
            "valid_pct": clear_pct, "rvi_mean": None, "vv_db_mean": None,
        })
        print(f"   [S2] {dt} | cloud={cloud:5.1f}% | clear={clear_pct:5.1f}% | NDVI={ts_rows[-1]['ndvi_mean']}")

        if clear_pct > best_s2_clear:
            best_s2_clear = clear_pct
            best_s2 = {
                "id": item.id, "date": dt, "cloud": cloud, "clear_pct": clear_pct,
                "rgb": _stretch_rgb(b04, b03, b02), "ndvi": ndvi, "ndwi": ndwi,
            }

    best_s1: dict[str, Any] | None = None
    for item in s1_selected:
        dt = item.properties["datetime"][:10]
        if "vv" not in item.assets or "vh" not in item.assets:
            continue
        s1_bands, crs = _read_pc_bbox_bands("sentinel-1-rtc", item.id, ["vv", "vh"], AOI_BBOX_4326)
        vv_raw, vh_raw = s1_bands["vv"], s1_bands["vh"]
        vv_lin = np.where(vv_raw > 0, vv_raw, np.nan).astype(np.float32)
        vh_lin = np.where(vh_raw > 0, vh_raw, np.nan).astype(np.float32)

        rvi = compute_sar_rvi(vv_lin, vh_lin)
        vv_db = linear_to_db(vv_lin)
        valid_rvi = rvi[np.isfinite(rvi)]
        valid_vv = vv_db[np.isfinite(vv_db)]
        valid_pct = round(100.0 * valid_rvi.size / rvi.size, 2)

        scenes_rows.append({
            "stac_id": item.id, "sensor": "sentinel-1-rtc", "date": dt,
            "cloud_pct": 0.0, "crs": crs, "clear_valid_pct": valid_pct,
        })
        ts_rows.append({
            "date": dt, "sensor": "sentinel-1", "stac_id": item.id,
            "ndvi_mean": None, "ndwi_mean": None, "ndmi_mean": None,
            "valid_pct": valid_pct,
            "rvi_mean": round(float(np.mean(valid_rvi)), 4) if valid_rvi.size else None,
            "vv_db_mean": round(float(np.mean(valid_vv)), 3) if valid_vv.size else None,
        })
        print(f"   [S1] {dt} | valid={valid_pct:5.1f}% | RVI={ts_rows[-1]['rvi_mean']} | VV={ts_rows[-1]['vv_db_mean']} dB")
        if best_s1 is None or valid_pct >= 98.0:
            best_s1 = {"id": item.id, "date": dt, "valid_pct": valid_pct, "vv_db": vv_db, "rvi": rvi}

    # 3. Write real CSV & GeoJSON datasets into results/
    with open(results_dir / "biebrza_2025_scenes.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["stac_id", "sensor", "date", "cloud_pct", "crs", "clear_valid_pct"])
        w.writeheader()
        w.writerows(scenes_rows)

    with open(results_dir / "biebrza_2025_zonal_timeseries.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "sensor", "stac_id", "ndvi_mean", "ndwi_mean", "ndmi_mean", "valid_pct", "rvi_mean", "vv_db_mean"])
        w.writeheader()
        w.writerows(sorted(ts_rows, key=lambda r: (r["date"], r["sensor"])))

    minx, miny, maxx, maxy = AOI_BBOX_4326
    aoi_gj = {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "properties": {"name": AOI_NAME, "source": "Microsoft Planetary Computer STAC (2025)"},
            "geometry": {"type": "Polygon", "coordinates": [[[minx, miny], [maxx, miny], [maxx, maxy], [minx, maxy], [minx, miny]]]},
        }],
    }
    (results_dir / "biebrza_2025_aoi.geojson").write_text(json.dumps(aoi_gj, indent=2))

    # 4. Render REAL satellite maps & time-series figures
    extent = [minx, maxx, miny, maxy]
    if best_s2 is not None:
        fig, axes = plt.subplots(1, 3, figsize=(14, 4.4), dpi=160)
        fig.patch.set_facecolor("#0f172a")
        for ax in axes:
            ax.set_facecolor("#1e293b")
            ax.tick_params(colors="#cbd5e1", labelsize=8)
            for sp in ax.spines.values():
                sp.set_color("#334155")

        axes[0].imshow(best_s2["rgb"], extent=extent)
        axes[0].set_title(f"Sentinel-2 True Color RGB ({best_s2['date']})", color="#f8fafc", fontsize=10, fontweight="bold")
        axes[0].set_xlabel("Longitude (°E)", color="#94a3b8", fontsize=8)
        axes[0].set_ylabel("Latitude (°N)", color="#94a3b8", fontsize=8)

        im1 = axes[1].imshow(best_s2["ndvi"], cmap="YlGn", vmin=0.0, vmax=0.85, extent=extent)
        axes[1].set_title(f"SCL-Masked NDVI ({best_s2['clear_pct']:.1f}% clear)", color="#f8fafc", fontsize=10, fontweight="bold")
        axes[1].set_xlabel("Longitude (°E)", color="#94a3b8", fontsize=8)
        cb1 = fig.colorbar(im1, ax=axes[1], fraction=0.046, pad=0.04)
        cb1.ax.tick_params(colors="#cbd5e1", labelsize=8)

        im2 = axes[2].imshow(best_s2["ndwi"], cmap="PuBu", vmin=-0.6, vmax=0.3, extent=extent)
        axes[2].set_title("McFeeters NDWI (Surface Water)", color="#f8fafc", fontsize=10, fontweight="bold")
        axes[2].set_xlabel("Longitude (°E)", color="#94a3b8", fontsize=8)
        cb2 = fig.colorbar(im2, ax=axes[2], fraction=0.046, pad=0.04)
        cb2.ax.tick_params(colors="#cbd5e1", labelsize=8)

        fig.suptitle(f"swathforge — Real Sentinel-2 L2A Maps: {AOI_NAME} | {best_s2['id']}", color="#e2e8f0", fontsize=11, fontweight="bold", y=0.99)
        plt.tight_layout()
        for dest in (fig_dir / "biebrza_s2_maps.png", ss_dir / "biebrza_s2_maps.png", docs_assets / "biebrza_s2_maps.png"):
            fig.savefig(dest, dpi=160, facecolor=fig.get_facecolor())
        plt.close(fig)

        # Clean borderless NDVI map for the interactive Next.js swipe widget
        plt.imsave(maps_dir / "biebrza_s2_ndvi.png", np.nan_to_num(best_s2["ndvi"], nan=-0.2), cmap="YlGn", vmin=0.0, vmax=0.85)

    if best_s1 is not None:
        fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), dpi=160)
        fig.patch.set_facecolor("#0f172a")
        for ax in axes:
            ax.set_facecolor("#1e293b")
            ax.tick_params(colors="#cbd5e1", labelsize=8)
            for sp in ax.spines.values():
                sp.set_color("#334155")

        im0 = axes[0].imshow(best_s1["vv_db"], cmap="gray", vmin=-18, vmax=-4, extent=extent)
        axes[0].set_title(f"Sentinel-1 RTC VV Backscatter (dB) · {best_s1['date']}", color="#f8fafc", fontsize=10, fontweight="bold")
        axes[0].set_xlabel("Longitude (°E)", color="#94a3b8", fontsize=8)
        axes[0].set_ylabel("Latitude (°N)", color="#94a3b8", fontsize=8)
        cb0 = fig.colorbar(im0, ax=axes[0], fraction=0.046, pad=0.04)
        cb0.ax.tick_params(colors="#cbd5e1", labelsize=8)

        im1 = axes[1].imshow(best_s1["rvi"], cmap="viridis", vmin=0.1, vmax=1.1, extent=extent)
        axes[1].set_title(f"Dual-Pol Radar Vegetation Index (RVI · {best_s1['valid_pct']:.1f}% valid)", color="#f8fafc", fontsize=10, fontweight="bold")
        axes[1].set_xlabel("Longitude (°E)", color="#94a3b8", fontsize=8)
        cb1 = fig.colorbar(im1, ax=axes[1], fraction=0.046, pad=0.04)
        cb1.ax.tick_params(colors="#cbd5e1", labelsize=8)

        fig.suptitle(f"swathforge — Real Sentinel-1 C-Band SAR Maps: {AOI_NAME} | {best_s1['id']}", color="#e2e8f0", fontsize=11, fontweight="bold", y=0.99)
        plt.tight_layout()
        for dest in (fig_dir / "biebrza_s1_sar_maps.png", ss_dir / "biebrza_s1_sar_maps.png", docs_assets / "biebrza_s1_sar_maps.png"):
            fig.savefig(dest, dpi=160, facecolor=fig.get_facecolor())
        plt.close(fig)

        # Clean borderless SAR RVI map for the interactive Next.js swipe widget
        plt.imsave(maps_dir / "biebrza_s1_rvi.png", np.nan_to_num(best_s1["rvi"], nan=0.0), cmap="viridis", vmin=0.1, vmax=1.1)

    # 5. Render Real 2025 Multi-Sensor Time-Series Graph
    s2_pts = [r for r in ts_rows if r["sensor"] == "sentinel-2" and r["ndvi_mean"] is not None]
    s1_pts = [r for r in ts_rows if r["sensor"] == "sentinel-1" and r["rvi_mean"] is not None]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.5, 6.2), dpi=160, sharex=False)
    fig.patch.set_facecolor("#0f172a")
    for ax in (ax1, ax2):
        ax.set_facecolor("#1e293b")
        ax.tick_params(colors="#cbd5e1", labelsize=8.5)
        ax.grid(True, linestyle="--", alpha=0.25, color="#94a3b8")
        for sp in ax.spines.values():
            sp.set_color("#334155")

    ax1.plot([r["date"][5:] for r in s2_pts], [r["ndvi_mean"] for r in s2_pts], "o-", color="#34d399", lw=2.2, label="Sentinel-2 NDVI (SCL-masked)")
    ax1.plot([r["date"][5:] for r in s2_pts], [r["ndmi_mean"] for r in s2_pts], "s--", color="#38bdf8", lw=1.8, label="Sentinel-2 NDMI (Moisture)")
    ax1.set_ylabel("Optical Index", color="#e2e8f0", fontsize=9)
    ax1.set_title(f"Real 2025 Sentinel-2 Optical Phenology — {AOI_NAME} (Planetary Computer STAC)", color="#f8fafc", fontsize=10.5, fontweight="bold")
    ax1.legend(facecolor="#0f172a", edgecolor="#334155", labelcolor="#e2e8f0", fontsize=8.5)

    ax2.plot([r["date"][5:] for r in s1_pts], [r["rvi_mean"] for r in s1_pts], "o-", color="#fb923c", lw=2.2, label="Sentinel-1 Dual-Pol RVI (All-Weather)")
    ax2.set_ylabel("SAR RVI", color="#fb923c", fontsize=9)
    ax2.set_xlabel("2025 Acquisition Date (MM-DD)", color="#94a3b8", fontsize=9)
    ax2.set_title("Real 2025 Sentinel-1 C-Band SAR Continuity (Zero Cloud Loss)", color="#f8fafc", fontsize=10.5, fontweight="bold")
    ax2.legend(facecolor="#0f172a", edgecolor="#334155", labelcolor="#e2e8f0", fontsize=8.5)

    plt.tight_layout()
    for dest in (fig_dir / "biebrza_2025_timeseries.png", ss_dir / "biebrza_2025_timeseries.png", docs_assets / "biebrza_2025_timeseries.png"):
        fig.savefig(dest, dpi=160, facecolor=fig.get_facecolor())
    plt.close(fig)

    # Save real JSON summary for Next.js showcase
    real_summary = {
        "source": "Microsoft Planetary Computer STAC API (Real 2025 Copernicus Sentinel-2 L2A & Sentinel-1 RTC)",
        "aoi_name": AOI_NAME,
        "bbox": list(AOI_BBOX_4326),
        "best_s2": {"id": best_s2["id"], "date": best_s2["date"], "clear_pct": best_s2["clear_pct"]} if best_s2 else None,
        "best_s1": {"id": best_s1["id"], "date": best_s1["date"], "valid_pct": best_s1["valid_pct"]} if best_s1 else None,
        "s2_series": s2_pts,
        "s1_series": s1_pts,
    }
    (root / "site" / "public" / "data" / "real_biebrza_2025.json").write_text(json.dumps(real_summary, indent=2))
    print("[OK] Real satellite maps, CSV datasets, GeoJSON, and JSON exported!")


if __name__ == "__main__":
    main()
