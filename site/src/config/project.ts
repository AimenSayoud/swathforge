import type { ProjectConfig } from '@/types/project';

export const PROJECT: ProjectConfig = {
  slug: 'swathforge',
  name: 'swathforge',
  badgeText: 'Cloud-Native EO · CI Verified',
  domainKicker: 'Cloud-native Earth Observation · Sentinel-1 SAR & Sentinel-2 Optical',
  heroMedia: {
    src: '/screenshots/biebrza_s2_maps.png',
    alt: 'Real 2025 Copernicus Sentinel-2 L2A True-Color RGB, NDVI, and NDWI maps over Biebrza Marshes, Poland',
    caption: 'Biebrza Marshes, Poland — Sentinel-2 L2A (2025-07-02, 0.0% cloud)',
    meta: 'STAC · EPSG:4326',
  },
  datasets: [
    {
      name: '2025 Copernicus STAC Scene Catalog',
      format: 'CSV',
      summary: '16 real Sentinel-2 L2A & Sentinel-1 RTC acquisitions with STAC IDs, cloud %, CRS, and valid clear-pixel coverage.',
      repoPath: 'results/biebrza_2025_scenes.csv',
    },
    {
      name: 'Multi-Sensor Zonal Time-Series',
      format: 'CSV',
      summary: 'Per-date NDVI, NDWI, NDMI (optical) and RVI, VV backscatter in dB (C-band SAR) across the 2025 growing season.',
      repoPath: 'results/biebrza_2025_zonal_timeseries.csv',
    },
    {
      name: 'Biebrza Marshes Benchmark AOI',
      format: 'GeoJSON',
      summary: 'Exact WGS84 boundary polygon [22.65, 53.30, 22.85, 53.45] used for Planetary Computer STAC search and zonal stats.',
      repoPath: 'results/biebrza_2025_aoi.geojson',
    },
  ],
  headline: 'Cloud-native Sentinel-1 SAR and Sentinel-2 Optical analytics from STAC to PostGIS and QGIS.',
  summary:
    'Reproducible cloud-native Earth Observation platform combining public STAC discovery, Sentinel-2 SCL cloud masking, Sentinel-1 all-weather RVI, verified Cloud-Optimized GeoTIFFs (COG), consolidated xarray/Zarr cubes, FastAPI + PostGIS spatial queries, TiTiler dynamic tiles, and AWS S3/IAM Terraform IaC.',
  problemStatement:
    'European environmental monitoring relies on Sentinel-2 optical indices that frequently drop out under persistent cloud cover, while legacy GIS workflows copy multi-hundred-MB GeoTIFFs locally instead of streaming tiled COGs and chunked Zarr cubes from cloud object storage.',
  solutionOverview:
    'Pairs a modular Python EO engine (`eo_engine`) writing both structurally validated COGs (for TiTiler & QGIS `/vsicurl/` map tiling) and chunked CF-1.8 Zarr cubes (for fast temporal slicing) with a typed FastAPI + PostGIS API, lean 3-container Docker Compose stack, and CI-validated AWS Terraform IaC.',
  repoUrl: 'https://github.com/AimenSayoud/swathforge',
  ciBadgeUrl: 'https://github.com/AimenSayoud/swathforge/actions/workflows/ci.yml/badge.svg',
  ciRunUrl: 'https://github.com/AimenSayoud/swathforge/actions',
  licenseLabel: 'MIT License',
  hasCitation: true,
  theme: {
    accentLight: '#0c6e63',
    accentDark: '#2dd4bf',
    accentSoftLight: '#ccfbf1',
    accentSoftDark: '#11332f',
    accentInkLight: '#ffffff',
    accentInkDark: '#05211e',
    signalLight: '#c2410c',
    signalDark: '#fb923c',
  },
  metrics: [
    { label: 'Real 2025 Data', value: '16 Copernicus Scenes', note: 'Biebrza Marshes S2 L2A + S1 RTC' },
    { label: 'Cloud Formats', value: 'COG + Zarr v3', note: 'DEFLATE tiled COGs + CF-1.8 Zarr' },
    { label: 'Spatial API', value: 'FastAPI + PostGIS', note: 'Pydantic v2 + optional TiTiler' },
    { label: 'Cloud & CI', value: 'Terraform + Py 3.12', note: 'AWS S3/CORS/IAM + 10 pytest gates' },
  ],
  pipelineCaption:
    'End-to-end cloud-native EO architecture serving both dynamic map tiles (COG/TiTiler/QGIS) and multi-date scientific cubes (xarray/Zarr).',
  pipelineStages: [
    { step: '01', title: 'STAC Search', subtitle: 'pystac-client', detail: 'S1 RTC & S2 L2A items' },
    { step: '02', title: 'Radiometry', subtitle: 'eo_engine/indices', detail: 'SCL mask · NDVI · RVI' },
    { step: '03', title: 'COG & Zarr', subtitle: 'MinIO / AWS S3', detail: 'Tiled COGs + Zarr cube', accent: true },
    { step: '04', title: 'Serve & Query', subtitle: 'FastAPI + PostGIS', detail: 'Zonal SQL · TiTiler XYZ' },
  ],
  modules: [
    { path: 'eo_engine/indices.py', role: 'Sentinel-2 SCL cloud/shadow masking, NDVI/NDWI/NDMI & Sentinel-1 dB, VH/VV, RVI', stack: 'Python · NumPy' },
    { path: 'eo_engine/cog_writer.py', role: 'Internally tiled DEFLATE COG writer, structural validator (`verify_cog`) & S3 uploader', stack: 'rasterio · GDAL · boto3' },
    { path: 'eo_engine/zarr_cube.py', role: 'CF-1.8 multi-date xarray → Zarr v3 analytical cube builder, inspector & temporal slicer', stack: 'xarray · Zarr' },
    { path: 'eo_engine/zonal.py', role: 'Polygon-to-raster zonal statistics with automatic WGS84 → UTM CRS reprojection', stack: 'Shapely · PyProj · rasterio' },
    { path: 'api/', role: 'FastAPI + Pydantic v2 GeoJSON validation, PostGIS spatial SQL (GIST) & optional TiTiler router', stack: 'FastAPI · PostGIS · TiTiler' },
    { path: 'infra/terraform/', role: 'AWS S3 bucket, HTTP Range CORS (for TiTiler/QGIS), lifecycle tiering & least-privilege IAM', stack: 'Terraform · AWS' },
  ],
  decisions: [
    {
      title: 'Both COG and Zarr — each for what it does best',
      rationale:
        'Cloud-Optimized GeoTIFFs (internal tiles + overview pyramids + HTTP Range requests) power fast viewport map tiling in TiTiler and QGIS `/vsicurl/`; Zarr cubes power chunked multi-date temporal analysis across `(time, y, x)` arrays.',
    },
    {
      title: 'Optical + SAR complementarity over European wetlands',
      rationale:
        'When Sentinel-2 optical epochs lose >60% of valid pixels to spring/autumn cloud cover (verified via SCL masking), Sentinel-1 C-band RVI and backscatter maintain 100% valid spatial coverage.',
    },
    {
      title: 'Exact geometric pixel accounting in zonal stats',
      rationale:
        'Uses explicit `rasterio.features.geometry_mask` alongside `rio_mask` so `valid_pct` accurately distinguishes cloud-masked NaN pixels inside the AOI from outside-polygon fill pixels.',
    },
    {
      title: 'Lean 3-container local stack + zero-Docker CI',
      rationale:
        'Runs cleanly with PostGIS 16 + MinIO + FastAPI (`<500 MB`, zero heavy ML image bloat) while an automatic Shapely spatial repository fallback lets the entire FastAPI + COG + Zarr test suite pass in seconds in GitHub Actions.',
    },
  ],
  stack: ['Python 3.11 / 3.12', 'STAC (pystac-client)', 'COG (rasterio / GDAL)', 'xarray / Zarr v3', 'PostGIS', 'FastAPI', 'Pydantic v2', 'TiTiler', 'Shapely / PyProj', 'Docker Compose', 'Terraform (AWS S3 / IAM)', 'pytest', 'Ruff'],
  quickstartCommands: [
    'git clone https://github.com/AimenSayoud/swathforge.git && cd swathforge',
    'python3 -m venv .venv && source .venv/bin/activate && pip install -e ".[dev]"',
    'eo-atlas demo-export && pytest -q',
    'uvicorn api.main:app --reload   # OpenAPI docs at http://127.0.0.1:8000/docs',
  ],
  screenshots: [
    {
      src: '/screenshots/biebrza_s2_maps.png',
      title: 'Real 2025 Sentinel-2 L2A Maps — Biebrza Marshes, Poland',
      caption: 'Streamed from Microsoft Planetary Computer STAC (2025-07-02, 0.0% cloud): True-Color RGB (B04/B03/B02), SCL-masked NDVI, and NDWI surface water.',
    },
    {
      src: '/screenshots/biebrza_s1_sar_maps.png',
      title: 'Real 2025 Sentinel-1 C-band SAR Maps — All-Weather Coverage',
      caption: 'Real Sentinel-1 RTC dual-pol acquisition over Biebrza Marshes: VV Backscatter (dB) and Radar Vegetation Index (RVI) with 100% cloud-free coverage.',
    },
    {
      src: '/screenshots/biebrza_2025_timeseries.png',
      title: 'Real 2025 Multi-Sensor Zonal Time-Series (16 Acquisitions)',
      caption: 'Optical Sentinel-2 NDVI and valid clear-% vs all-weather Sentinel-1 SAR RVI across 2025. Raw CSV & GeoJSON datasets in `results/`.',
    },
  ],
  labTitle: 'Optical vs. SAR Continuity & Cloud-Format Explorer',
  labSubtitle: 'Swipe between cloud-masked Sentinel-2 NDVI and all-weather Sentinel-1 SAR RVI, and inspect exported zonal time-series across two EU wetlands.',
};
