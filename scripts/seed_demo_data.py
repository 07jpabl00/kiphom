"""Load demo data into Supabase: 6 sectors and 30 test reviews (owner: Juan M).

Usage (from the repository root):
    python scripts/seed_demo_data.py --dry-run   # only shows what it would load
    python scripts/seed_demo_data.py             # loads the data
    python scripts/seed_demo_data.py --reset     # deletes previous seed reviews and loads again
    python scripts/seed_demo_data.py --delete    # only deletes the seed reviews

All data is invented. Seed reviews have is_example = False and a user_hash
starting with "seed-", so they can be deleted without touching real ones.
The data is designed so that exactly one sector (Sector 4) triggers an alert
with the SPEC rule (min_reviews=5, fail_ratio=0.5).
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db import database  # noqa: E402

from engine.checklist import load_checklist  # noqa: E402

SEED_PREFIX = "seed-"
_CHECKLIST = load_checklist("column")
CHECKLIST_VERSION = _CHECKLIST.version

# Fictitious sectors of a test district. Coordinates are sector centers only.
SECTORS = [
    {"name": "Sector 1 - Norte", "center_lat": -11.930, "center_lon": -77.040},
    {"name": "Sector 2 - Noreste", "center_lat": -11.935, "center_lon": -77.020},
    {"name": "Sector 3 - Centro", "center_lat": -11.950, "center_lon": -77.035},
    {"name": "Sector 4 - Ladera", "center_lat": -11.955, "center_lon": -77.010},
    {"name": "Sector 5 - Sur", "center_lat": -11.970, "center_lon": -77.040},
    {"name": "Sector 6 - Suroeste", "center_lat": -11.975, "center_lon": -77.060},
]

# Points come from the REAL checklist (config/checklist_column.yaml), so ids,
# names and sources always match what the bot produces.
def _example_values(threshold) -> tuple[float, float]:
    """(value that complies, value that fails) for a measurement threshold."""
    v = threshold.value
    return (v, round(v * 1.5, 1)) if threshold.operator == "<=" else (round(v * 1.25, 1), round(v * 0.5, 1))


POINTS = []
for _p in _CHECKLIST.points:
    _entry = {"id": _p.id, "name": _p.name, "kind": _p.kind, "source": _p.source}
    if _p.kind == "measurement" and _p.threshold and _p.threshold.value is not None:
        _entry["ok"], _entry["bad"] = _example_values(_p.threshold)
    POINTS.append(_entry)

# Hand-designed scenario, one entry per review:
# (sector index, failing points, points to mark yellow, points to mark gray)
# Sector 4 (index 3): 7 of 10 reviews fail stirrup_spacing_end -> alert.
# Other sectors stay below 50 % on every point -> no alert.
SCENARIO: list[tuple[int, list[str], list[str], list[str]]] = [
    # Sector 1: 4 reviews
    (0, [], [], []),
    (0, ["stirrup_hooks"], [], []),
    (0, [], ["cover_spacers"], []),
    (0, [], [], []),
    # Sector 2: 5 reviews
    (1, ["stirrups_tied"], [], []),
    (1, ["concrete_cover"], [], []),
    (1, [], [], ["bar_alignment"]),
    (1, ["stirrup_hooks"], [], []),
    (1, [], [], []),
    # Sector 3: 6 reviews
    (2, ["stirrup_spacing_end"], [], []),
    (2, [], [], []),
    (2, ["stirrup_hooks"], ["cover_spacers"], []),
    (2, [], [], []),
    (2, ["concrete_cover"], [], []),
    (2, [], ["bar_alignment"], []),
    # Sector 4: 10 reviews, the problem sector
    (3, ["stirrup_spacing_end"], [], []),
    (3, ["stirrup_spacing_end", "stirrup_hooks"], [], []),
    (3, ["stirrup_spacing_end"], [], []),
    (3, [], [], []),
    (3, ["stirrup_spacing_end"], ["cover_spacers"], []),
    (3, ["stirrup_spacing_end", "concrete_cover"], [], []),
    (3, [], ["bar_alignment"], []),
    (3, ["stirrup_spacing_end"], [], []),
    (3, ["stirrup_spacing_end"], [], ["cover_spacers"]),
    (3, ["stirrup_hooks"], [], []),
    # Sector 5: 3 reviews
    (4, ["stirrup_spacing_center"], [], []),
    (4, [], [], []),
    (4, [], ["stirrup_hooks"], []),
    # Sector 6: 2 reviews
    (5, [], [], []),
    (5, ["concrete_cover"], [], []),
]

DETAILS = {
    "green": "Cumple (dato de prueba).",
    "yellow": "Revisar: la IA no está segura (dato de prueba).",
    "red": "No cumple (dato de prueba).",
    "gray": "No se puede determinar (dato de prueba).",
}


def _overall(lights: list[str]) -> str:
    """Same global rule as SPEC.md section 6."""
    if "red" in lights:
        return "red"
    if "yellow" in lights or "gray" in lights:
        return "yellow"
    return "green"


def build_reviews(sector_ids: list[int], now: datetime | None = None) -> list[dict]:
    """Build the seed reviews as dicts accepted by database.save_review()."""
    now = now or datetime.now(timezone.utc)
    reviews = []
    for n, (sector_idx, failing, yellow, gray) in enumerate(SCENARIO):
        verdicts, measurements, findings = [], [], []
        for p in POINTS:
            pid = p["id"]
            light = ("red" if pid in failing else "yellow" if pid in yellow
                     else "gray" if pid in gray else "green")
            if p["kind"] == "measurement":
                origin = "rule"
                if "ok" not in p:  # threshold still pending in the YAML
                    light = "gray"
                else:
                    value = p["bad"] if light == "red" else p["ok"]
                    measurements.append({"point_id": pid, "value": value, "unit": "cm"})
            else:
                origin = "ai"
                status = {"green": "complies", "red": "fails",
                          "gray": "undeterminable"}.get(light, "complies")
                confidence = 0.5 if light == "yellow" else 0.9
                findings.append({"point_id": pid, "status": status,
                                 "confidence": confidence, "observation": "Dato de prueba."})
            verdicts.append({"point_id": pid, "name": p["name"], "light": light,
                             "origin": origin, "detail": DETAILS[light], "source": p["source"]})

        corrections = {}
        if n % 7 == 3:  # a few reviews where the user corrected a point
            corrections = {"cover_spacers": {"from": "yellow", "to": "green"}}

        overall = _overall([v["light"] for v in verdicts])
        reviews.append({
            "user_hash": f"{SEED_PREFIX}{n:03d}",
            "sector_id": sector_ids[sector_idx],
            "element": "column",
            "is_example": False,
            "checklist_version": CHECKLIST_VERSION,
            "ai_raw": {"photo_ok": True, "reason": None, "findings": findings},
            "user_corrections": corrections,
            "measurements": measurements,
            "result": {"checklist_version": CHECKLIST_VERSION, "verdicts": verdicts,
                       "overall": overall, "recommendation": ""},
            # Spread over the last 30 days so the panel looks realistic.
            "created_at": (now - timedelta(days=30 - n)).isoformat(),
        })
    return reviews


def expected_alerts(reviews: list[dict], min_reviews: int = 5,
                    fail_ratio: float = 0.5) -> list[tuple[int, str, int, int]]:
    """(sector_id, point_id, n_reviews, n_failed) that should become alerts."""
    by_sector: dict[int, list[dict]] = {}
    for r in reviews:
        by_sector.setdefault(r["sector_id"], []).append(r)
    alerts = []
    for sector_id, rows in sorted(by_sector.items()):
        if len(rows) < min_reviews:
            continue
        for p in POINTS:
            failed = sum(1 for r in rows for v in r["result"]["verdicts"]
                         if v["point_id"] == p["id"] and v["light"] == "red")
            if failed / len(rows) >= fail_ratio:
                alerts.append((sector_id, p["id"], len(rows), failed))
    return alerts


# ---------------------------------------------------------------------------
# Database operations
# ---------------------------------------------------------------------------
def upsert_sectors() -> list[int]:
    """Create the sectors (or reuse them if they exist). Returns ids in order."""
    client = database.get_client()
    client.table("sectors").upsert(SECTORS, on_conflict="name").execute()
    rows = database.get_sectors()
    by_name = {r["name"]: r["id"] for r in rows}
    return [by_name[s["name"]] for s in SECTORS]


def count_seed_reviews() -> int:
    client = database.get_client()
    rows = client.table("reviews").select("id").like("user_hash", f"{SEED_PREFIX}%").execute()
    return len(rows.data or [])


def delete_seed_reviews() -> int:
    client = database.get_client()
    rows = client.table("reviews").delete().like("user_hash", f"{SEED_PREFIX}%").execute()
    return len(rows.data or [])


def insert_reviews(reviews: list[dict]) -> None:
    client = database.get_client()
    for r in reviews:
        review_id = database.save_review(r)
        # save_review lets the database set created_at; for seed data we
        # backdate it so the reviews are spread over the last month.
        client.table("reviews").update({"created_at": r["created_at"]}).eq("id", review_id).execute()


def main() -> None:
    parser = argparse.ArgumentParser(description="Datos de prueba para KIPHOM")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--dry-run", action="store_true", help="solo muestra qué cargaría")
    group.add_argument("--reset", action="store_true", help="borra las revisiones semilla y recarga")
    group.add_argument("--delete", action="store_true", help="solo borra las revisiones semilla")
    args = parser.parse_args()

    if args.dry_run:
        reviews = build_reviews(list(range(1, len(SECTORS) + 1)))
        print(f"Se cargarían {len(SECTORS)} sectores y {len(reviews)} revisiones.")
        for sector_id, point_id, n, failed in expected_alerts(reviews):
            print(f"Alerta esperada: sector {sector_id}, {point_id}: {failed} de {n}")
        return

    try:
        if args.delete or args.reset:
            print(f"Borradas {delete_seed_reviews()} revisiones semilla.")
            if args.delete:
                return
        elif count_seed_reviews() > 0:
            print("Ya hay datos semilla. Usa --reset para borrarlos y cargarlos de nuevo.")
            sys.exit(1)

        sector_ids = upsert_sectors()
        reviews = build_reviews(sector_ids)
        insert_reviews(reviews)
    except database.DatabaseError as exc:
        print(f"Error: {exc}")
        sys.exit(1)

    print(f"Listo: {len(SECTORS)} sectores y {len(reviews)} revisiones de prueba.")
    for sector_id, point_id, n, failed in expected_alerts(reviews):
        print(f"Alerta esperada: sector {sector_id}, {point_id}: {failed} de {n}")


if __name__ == "__main__":
    main()
