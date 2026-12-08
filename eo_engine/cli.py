"""Command-line interface for eo-cloud-atlas."""

from __future__ import annotations

import argparse
import json
import sys

from eo_engine.cog_writer import verify_cog
from eo_engine.demo_pipeline import run_demo_export
from eo_engine.stac_client import search_stac_scenes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="eo-atlas",
        description="Cloud-native Sentinel-1 & Sentinel-2 EO pipeline CLI (STAC, COG, Zarr, Zonal Stats).",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_demo = sub.add_parser("demo-export", help="Run deterministic multi-sensor COG + Zarr + Zonal demo")
    p_demo.add_argument("--work-dir", default="data/processed")
    p_demo.add_argument("--json-out", default="site/public/data/demo_atlas.json")

    p_cog = sub.add_parser("verify-cog", help="Validate internal tiling, CRS, compression & overviews")
    p_cog.add_argument("path")

    p_stac = sub.add_parser("stac-search", help="Query public Planetary Computer STAC API")
    p_stac.add_argument("--bbox", nargs=4, type=float, required=True, metavar=("MINX", "MINY", "MAXX", "MAXY"))
    p_stac.add_argument("--start", required=True)
    p_stac.add_argument("--end", required=True)
    p_stac.add_argument("--max-cloud", type=float, default=35.0)
    p_stac.add_argument("--limit", type=int, default=10)

    args = parser.parse_args(argv)

    if args.cmd == "demo-export":
        res = run_demo_export(work_dir=args.work_dir, site_data_out=args.json_out)
        print(
            f"[OK] Exported {len(res['aois'])} AOIs, {len(res['zarr_cubes'])} Zarr cubes, "
            f"and {len(res['cog_validation'])} verified COGs -> {args.json_out}"
        )
        return 0

    if args.cmd == "verify-cog":
        rep = verify_cog(args.path)
        print(json.dumps(rep.__dict__, indent=2))
        return 0 if rep.is_valid else 1

    if args.cmd == "stac-search":
        scenes = search_stac_scenes(
            bbox=tuple(args.bbox),
            start_date=args.start,
            end_date=args.end,
            max_cloud_pct=args.max_cloud,
            limit=args.limit,
        )
        print(json.dumps([s.__dict__ for s in scenes], indent=2))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
