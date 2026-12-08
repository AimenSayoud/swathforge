"""Public STAC API discovery client for Sentinel-2 L2A & Sentinel-1 RTC."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pystac_client import Client


@dataclass(frozen=True)
class StacSceneSummary:
    stac_id: str
    sensor: str
    collection: str
    acquired_at: str
    cloud_pct: float | None
    bbox: tuple[float, float, float, float]
    assets: dict[str, str]


def search_stac_scenes(
    *,
    bbox: tuple[float, float, float, float],
    start_date: str,
    end_date: str,
    collections: tuple[str, ...] = ("sentinel-2-l2a", "sentinel-1-rtc"),
    max_cloud_pct: float = 35.0,
    limit: int = 20,
    stac_url: str = "https://planetarycomputer.microsoft.com/api/stac/v1",
    sign_planetary_computer: bool = True,
) -> list[StacSceneSummary]:
    """Query a public STAC API for Sentinel-1 RTC and Sentinel-2 L2A scenes over an AOI bbox."""
    modifier = None
    if sign_planetary_computer and "planetarycomputer" in stac_url:
        try:
            import planetary_computer

            modifier = planetary_computer.sign_inplace
        except ImportError:
            modifier = None

    catalog = Client.open(stac_url, modifier=modifier)
    results: list[StacSceneSummary] = []

    for col in collections:
        query: dict[str, Any] | None = None
        if "sentinel-2" in col:
            query = {"eo:cloud_cover": {"lt": max_cloud_pct}}

        search = catalog.search(
            collections=[col],
            bbox=list(bbox),
            datetime=f"{start_date}/{end_date}",
            query=query,
            max_items=limit,
        )
        for item in search.items():
            sensor = "sentinel-2" if "sentinel-2" in col else "sentinel-1"
            cloud = item.properties.get("eo:cloud_cover")
            raw_bbox = item.bbox or list(bbox)
            results.append(
                StacSceneSummary(
                    stac_id=item.id,
                    sensor=sensor,
                    collection=col,
                    acquired_at=str(item.properties.get("datetime", "")),
                    cloud_pct=float(cloud) if cloud is not None else None,
                    bbox=(
                        float(raw_bbox[0]),
                        float(raw_bbox[1]),
                        float(raw_bbox[2]),
                        float(raw_bbox[3]),
                    ),
                    assets={k: v.href for k, v in item.assets.items() if v.href},
                )
            )

    results.sort(key=lambda s: s.acquired_at)
    return results
