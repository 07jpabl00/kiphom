"""Aggregation agent of the municipal panel (owner: Juan M).

- build_sector_summary(): per sector, how many reviews, how many red and
  which checklist point fails the most.
- detect_alerts(): finds sectors where the same point fails repeatedly and
  stores a pending alert. All numbers are computed HERE, by code; the AI
  (write_alert_text) only turns those numbers into a readable sentence.

"Fails" means the FINAL light of the point is red (after any user
correction). Yellow and gray do not count: they do not confirm an error.
Example reviews (/ejemplo, is_example = True) are never counted.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Callable

from db import database
from panel.alert_template import template_alert_text

logger = logging.getLogger(__name__)

# The recommendation is fixed by code, never chosen by the AI.
ALERT_RECOMMENDATION = (
    "Se recomienda capacitación e inspección preventiva en el sector. "
    "El técnico decide si valida o descarta esta alerta."
)


def _resolve_writer() -> Callable:
    """Gaby's real write_alert_text() if it exists; the template otherwise."""
    try:
        from vision.gemini_client import write_alert_text

        return write_alert_text
    except Exception as exc:  # noqa: BLE001 - missing file, missing key, etc.
        if not isinstance(exc, ImportError):
            logger.warning("vision.gemini_client unavailable (%s); using template",
                           type(exc).__name__)
        from panel.alert_template import write_alert_text

        return write_alert_text


def _group_by_sector(reviews: list[dict]) -> dict[int, list[dict]]:
    grouped: dict[int, list[dict]] = {}
    for r in reviews:
        if r.get("is_example"):
            continue
        grouped.setdefault(r["sector_id"], []).append(r)
    return grouped


def _failures_by_point(rows: list[dict]) -> dict[str, dict]:
    """{point_id: {"name": str, "n_failed": int}} counting red final lights."""
    counts: dict[str, dict] = {}
    for r in rows:
        for v in r.get("verdicts") or []:
            entry = counts.setdefault(v["point_id"], {"name": v.get("name", v["point_id"]), "n_failed": 0})
            if v.get("light") == "red":
                entry["n_failed"] += 1
    return counts


def build_sector_summary(
    reviews: list[dict] | None = None, sectors: list[dict] | None = None
) -> list[dict]:
    """One dict per sector (also sectors without reviews).

    Keys: sector_id, name, center_lat, center_lon, n_reviews, n_red,
    red_ratio, top_point_id, top_point_name, top_point_failed.
    """
    reviews = database.get_reviews() if reviews is None else reviews
    sectors = database.get_sectors() if sectors is None else sectors
    grouped = _group_by_sector(reviews)

    summary = []
    for s in sectors:
        rows = grouped.get(s["id"], [])
        n_reviews = len(rows)
        n_red = sum(1 for r in rows if r.get("overall") == "red")
        failures = _failures_by_point(rows)
        top_id, top = max(
            failures.items(), key=lambda item: item[1]["n_failed"], default=(None, None)
        )
        has_top = top is not None and top["n_failed"] > 0
        summary.append({
            "sector_id": s["id"],
            "name": s["name"],
            "center_lat": s.get("center_lat"),
            "center_lon": s.get("center_lon"),
            "n_reviews": n_reviews,
            "n_red": n_red,
            "red_ratio": (n_red / n_reviews) if n_reviews else 0.0,
            "top_point_id": top_id if has_top else None,
            "top_point_name": top["name"] if has_top else None,
            "top_point_failed": top["n_failed"] if has_top else 0,
        })
    return summary


def find_alert_candidates(
    reviews: list[dict], sectors: list[dict], min_reviews: int = 5, fail_ratio: float = 0.5
) -> list[dict]:
    """Pure calculation: sector/point pairs that meet the alert rule."""
    names = {s["id"]: s["name"] for s in sectors}
    candidates = []
    for sector_id, rows in sorted(_group_by_sector(reviews).items()):
        n_reviews = len(rows)
        if n_reviews < min_reviews:
            continue
        for point_id, info in sorted(_failures_by_point(rows).items()):
            if info["n_failed"] / n_reviews >= fail_ratio:
                candidates.append({
                    "sector_id": sector_id,
                    "sector_name": names.get(sector_id, f"Sector {sector_id}"),
                    "point_id": point_id,
                    "point_name": info["name"],
                    "n_reviews": n_reviews,
                    "n_failed": info["n_failed"],
                    "fail_ratio": round(info["n_failed"] / n_reviews, 2),
                    "recommendation": ALERT_RECOMMENDATION,
                })
    return candidates


def _write_text(summary: dict, writer: Callable | None) -> str:
    """Ask the writer (AI) for the sentence; fall back to the template."""
    writer = writer or _resolve_writer()
    try:
        text = asyncio.run(writer(summary))
        if isinstance(text, str) and text.strip():
            return text.strip()
        logger.warning("Alert writer returned empty text; using template")
    except Exception as exc:  # noqa: BLE001 - AI failure must not stop the panel
        logger.warning("Alert writer failed (%s); using template", type(exc).__name__)
    return template_alert_text(summary)


def detect_alerts(
    min_reviews: int = 5,
    fail_ratio: float = 0.5,
    reviews: list[dict] | None = None,
    sectors: list[dict] | None = None,
    writer: Callable | None = None,
) -> list[dict]:
    """Create the new alerts and return them (empty list if none).

    Skipped:
    - a pending alert already exists for the same sector and point;
    - the technician already decided an alert for the same sector and point
      and there are no new reviews since then (same n_reviews), so a
      dismissed alert does not come back on every "Recalcular alertas".
    """
    reviews = database.get_reviews() if reviews is None else reviews
    sectors = database.get_sectors() if sectors is None else sectors
    existing = database.get_alerts()

    created = []
    for c in find_alert_candidates(reviews, sectors, min_reviews, fail_ratio):
        same = [a for a in existing
                if a["sector_id"] == c["sector_id"] and a["point_id"] == c["point_id"]]
        if any(a["status"] == "pending" for a in same):
            continue
        if any(a["status"] != "pending" and a["n_reviews"] == c["n_reviews"] for a in same):
            continue

        text = _write_text(c, writer)
        alert_id = database.save_alert(
            c["sector_id"], c["point_id"], c["n_reviews"], c["n_failed"], text
        )
        created.append({**c, "id": alert_id, "text": text})
        logger.info("Alert created for sector %s, point %s", c["sector_id"], c["point_id"])
    return created
