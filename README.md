# swathforge

[![CI](https://github.com/AimenSayoud/swathforge/actions/workflows/ci.yml/badge.svg)](https://github.com/AimenSayoud/swathforge/actions/workflows/ci.yml)
[![Interactive Showcase](https://img.shields.io/badge/Live-Interactive%20Showcase-0c6e63.svg)](https://aimensayoud.github.io/swathforge/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

> **Live Interactive Cloud-EO Showcase:** [aimensayoud.github.io/swathforge](https://aimensayoud.github.io/swathforge/) — explore Optical vs. all-weather SAR split-screen continuity, multi-date zonal time-series, and COG vs. Zarr architecture directly in your browser.

Cloud-native **Sentinel-1 (SAR)** and **Sentinel-2 (Optical)** Earth Observation platform built with **STAC**, **Cloud-Optimized GeoTIFFs (COG)**, **xarray/Zarr cubes**, **PostGIS**, **FastAPI + TiTiler**, **Docker**, and **Terraform (AWS S3 + IAM + CORS)**.

![Real 2025 Sentinel-2 L2A Maps over Biebrza Marshes](results/figures/biebrza_s2_maps.png)

## Real 2025 Copernicus Satellite Data & Visualizations (`results/`)

Fetched directly from **Microsoft Planetary Computer STAC** over **Biebrza Marshes, Poland** (`[22.65, 53.30, 22.85, 53.45]`, 16 real 2025 Sentinel-2 L2A & Sentinel-1 RTC acquisitions) via [`scripts/fetch_real_satellite_data.py`](scripts/fetch_real_satellite_data.py):

| Artifact | Description | Link |
|---|---|---|
| **Sentinel-2 Optical Maps** | True-Color RGB, SCL-masked NDVI, and NDWI (`2025-07-02`, 0% cloud) | [`results/figures/biebrza_s2_maps.png`](results/figures/biebrza_s2_maps.png) |
| **Sentinel-1 C-band SAR Maps** | All-weather VV Backscatter (dB) & Radar Vegetation Index (RVI) | [`results/figures/biebrza_s1_sar_maps.png`](results/figures/biebrza_s1_sar_maps.png) |
| **Multi-Sensor Time-Series** | Real 2025 seasonal NDVI + valid clear-% vs all-weather SAR RVI | [`results/figures/biebrza_2025_timeseries.png`](results/figures/biebrza_2025_timeseries.png) |
| **STAC Scene Catalog (CSV)** | 16 real 2025 Copernicus STAC IDs, cloud cover, CRS & valid pixel % | [`results/biebrza_2025_scenes.csv`](results/biebrza_2025_scenes.csv) |
| **Zonal Time-Series (CSV)** | Real per-date NDVI, NDWI, NDMI, RVI & VV (dB) zonal statistics | [`results/biebrza_2025_zonal_timeseries.csv`](results/biebrza_2025_zonal_timeseries.csv) |
| **AOI Boundary (GeoJSON)** | Exact WGS84 polygon (`EPSG:4326`) used for STAC & zonal stats | [`results/biebrza_2025_aoi.geojson`](results/biebrza_2025_aoi.geojson) |

![Real 2025 Sentinel-1 SAR Maps over Biebrza Marshes](results/figures/biebrza_s1_sar_maps.png)
![Real 2025 Multi-Sensor Time-Series](results/figures/biebrza_2025_timeseries.png)

## Architecture

```mermaid
flowchart LR
    STAC["Public STAC API\n(Planetary Computer / CDSE)"] --> Ingest["eo_engine\n(pystac-client, rasterio,\nxarray, Zarr, Shapely)"]
    Ingest --> Obj["Object Storage\n(MinIO local / AWS S3)\nCOGs + Zarr Cubes"]
    Ingest --> PG["PostgreSQL + PostGIS\n(AOIs, GIST Indexes,\nZonal Time-Series)"]
    Obj --> API["FastAPI + TiTiler\n(Pydantic v2, Spatial SQL,\nDynamic XYZ Tiles)"]
    PG --> API
    API --> QGIS["QGIS / Web Clients\n(XYZ Tiles & /vsicurl/)"]
    TF["Terraform IaC\n(AWS S3 + CORS + IAM)"] -.-> Obj
```

## What's Inside

| Path | Responsibility |
|---|---|
| `eo_engine/stac_client.py` | Public STAC discovery (`pystac-client` + optional Planetary Computer signing) for Sentinel-2 L2A & Sentinel-1 RTC |
| `eo_engine/indices.py` | Sentinel-2 SCL cloud/shadow masking, NDVI, NDWI, NDMI + Sentinel-1 linear-to-dB, VH/VV ratio & Radar Vegetation Index (RVI) |
| `eo_engine/cog_writer.py` | Internally tiled, DEFLATE-compressed, overview-enabled **COG** writer, structural validator (`verify_cog`), and S3/MinIO uploader |
| `eo_engine/zarr_cube.py` | Consolidated CF-1.8 **xarray → Zarr** multi-date analytical cube builder, inspector, and temporal slicer |
| `eo_engine/zonal.py` | Polygon-to-raster zonal stats (`mean`, `std`, `p10`, `p90`, `valid_pct`) with automatic CRS reprojection (`EPSG:4326` → raster CRS) |
| `api/` | FastAPI + Pydantic v2 GeoJSON validation, PostGIS spatial catalog (with automatic Shapely in-memory fallback for zero-Docker CI), and optional TiTiler `/tiles` router |
| `infra/terraform/` | AWS S3 bucket, HTTP Range CORS rules (for TiTiler/QGIS `/vsicurl/`), Intelligent-Tiering lifecycle, and least-privilege IAM policy |
| `site/` | Standalone Next.js 15 static-export showcase deployed to GitHub Pages |
| `tests/` | Hermetic `pytest` suite covering SCL cloud masking, COG structural validation, Zarr cubes, UTM zonal reprojection, and FastAPI integration |

## Quick Start

```bash
git clone https://github.com/AimenSayoud/swathforge.git
cd swathforge
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Run the deterministic multi-sensor COG + Zarr + Zonal Stats pipeline
eo-atlas demo-export

# Run linter & test suite
ruff check .
pytest -q

# Start FastAPI locally (OpenAPI docs at http://127.0.0.1:8000/docs)
uvicorn api.main:app --reload
```

Or run the full 3-container stack (**PostGIS 16 + MinIO S3 + FastAPI**):

```bash
docker compose up --build
```

## QGIS Integration (COGs & Dynamic Tiles)

With TiTiler enabled (`pip install ".[cloud]"`):
1. **Dynamic XYZ layer:** Add `http://127.0.0.1:8000/tiles/WebMercatorQuad/{z}/{x}/{y}.png?url=s3://swathforge/cogs/biebrza-pl/2026-06-13_s2_ndvi.tif&colormap_name=viridis&rescale=-0.2,0.8` in QGIS *XYZ Tiles*.
2. **Direct COG read:** Load any S3/MinIO COG directly via GDAL `/vsicurl/` using HTTP Range requests — zero full-file downloads required.

## Engineering Trade-offs

- **COG vs. Zarr (both implemented, clear boundary):** COGs excel at spatial map tiling (TiTiler, MapLibre, QGIS `/vsicurl/`) via internal tiles + overview pyramids; Zarr excels at multi-date temporal slicing across 3D `(time, y, x)` cubes for scientific analytics.
- **Sentinel-1 SAR + Sentinel-2 Optical:** Optical indices lose coverage under European cloud cover; C-band SAR backscatter & RVI maintain 100% acquisition continuity across cloudy seasons.
- **Lean Intel-Mac-friendly local infra:** 3 lightweight containers (`postgis`, `minio`, `api`) with an automatic Shapely in-memory store fallback so CI runs in seconds without heavy services.

## License

MIT — see [LICENSE](LICENSE) and [CITATION.cff](CITATION.cff).
