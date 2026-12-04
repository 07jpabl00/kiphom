"""Pure display helpers for the panel (no Streamlit here, so they are testable)."""

from __future__ import annotations

import html
import math
from datetime import datetime, timedelta, timezone

LIMA_TZ = timezone(timedelta(hours=-5))  # Peru has no daylight saving time

OVERALL_LABELS = {
    "green": "🟢 Cumple",
    "yellow": "🟡 Revisar",
    "red": "🔴 No cumple",
}

# Map colors by share of red reviews in the sector.
COLOR_NO_DATA = "#9e9e9e"
COLOR_LOW = "#2e7d32"     # < 30 % red
COLOR_MEDIUM = "#f9a825"  # 30 % to < 60 % red
COLOR_HIGH = "#c62828"    # >= 60 % red


def sector_color(n_reviews: int, red_ratio: float) -> str:
    if n_reviews == 0:
        return COLOR_NO_DATA
    if red_ratio >= 0.6:
        return COLOR_HIGH
    if red_ratio >= 0.3:
        return COLOR_MEDIUM
    return COLOR_LOW


def circle_radius(n_reviews: int, max_reviews: int) -> float:
    """Between 8 and 30 pixels; area grows with the number of reviews."""
    if max_reviews <= 0 or n_reviews <= 0:
        return 8.0
    return 8.0 + 22.0 * math.sqrt(n_reviews / max_reviews)


def map_center(summary: list[dict]) -> tuple[float, float]:
    points = [(s["center_lat"], s["center_lon"]) for s in summary
              if s.get("center_lat") is not None and s.get("center_lon") is not None]
    if not points:
        return (-12.046, -77.043)  # Lima, as a neutral default
    return (sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points))


def popup_html(s: dict) -> str:
    name = html.escape(s["name"])
    if s["n_reviews"] == 0:
        return f"<b>{name}</b><br>Sin revisiones todavía."
    lines = [
        f"<b>{name}</b>",
        f"Revisiones: {s['n_reviews']}",
        f"En rojo: {s['n_red']} ({s['red_ratio']:.0%})",
    ]
    if s.get("top_point_name"):
        lines.append(
            f"Punto que más falla: {html.escape(s['top_point_name'])} "
            f"({s['top_point_failed']} de {s['n_reviews']})"
        )
    return "<br>".join(lines)


def format_date(created_at: str | None) -> str:
    if not created_at:
        return ""
    try:
        dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    except ValueError:
        return created_at
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(LIMA_TZ).strftime("%d/%m/%Y %H:%M")


def reviews_table(reviews: list[dict], sectors: list[dict]) -> list[dict]:
    """Rows for the reviews table. Only non-personal fields are copied."""
    names = {s["id"]: s["name"] for s in sectors}
    rows = []
    for r in reviews:
        red_points = [v.get("name", v["point_id"]) for v in (r.get("verdicts") or [])
                      if v.get("light") == "red"]
        rows.append({
            "Fecha (Lima)": format_date(r.get("created_at")),
            "Sector": names.get(r["sector_id"], f"Sector {r['sector_id']}"),
            "Resultado": OVERALL_LABELS.get(r.get("overall"), r.get("overall", "")),
            "Puntos en rojo": ", ".join(red_points) if red_points else "—",
            "Corregida por el usuario": "Sí" if r.get("user_corrections") else "No",
            "Tipo": "Ejemplo" if r.get("is_example") else "Revisión",
            "Checklist": r.get("checklist_version", ""),
        })
    return rows


# --------------------------------------------------------------------------- live feed
LIVE_OVERALL = {
    "green": "🟢 Todo bien",
    "yellow": "🟡 Hay puntos por revisar",
    "red": "🔴 Hay puntos por corregir",
}
LIVE_NEW_SECONDS = 120  # a review younger than this is marked as new


def seconds_since(created_at: str | None, now: datetime | None = None) -> float | None:
    if not created_at:
        return None
    try:
        dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    now = now or datetime.now(timezone.utc)
    return max(0.0, (now - dt).total_seconds())


def time_ago(created_at: str | None, now: datetime | None = None) -> str:
    seconds = seconds_since(created_at, now)
    if seconds is None:
        return ""
    if seconds < 60:
        n = int(seconds)
        return "hace un momento" if n < 5 else f"hace {n} segundos"
    if seconds < 3600:
        n = int(seconds // 60)
        return "hace 1 minuto" if n == 1 else f"hace {n} minutos"
    if seconds < 86400:
        n = int(seconds // 3600)
        return "hace 1 hora" if n == 1 else f"hace {n} horas"
    n = int(seconds // 86400)
    return "hace 1 día" if n == 1 else f"hace {n} días"


def live_card(review: dict, sector_names: dict, now: datetime | None = None) -> dict:
    """Texts of one card of the live feed. Only non-personal fields are used."""
    sector = sector_names.get(review["sector_id"], f"Sector {review['sector_id']}")
    seconds = seconds_since(review.get("created_at"), now)
    is_new = seconds is not None and seconds < LIVE_NEW_SECONDS
    red_points = [v.get("name", v["point_id"]) for v in (review.get("verdicts") or [])
                  if v.get("light") == "red"]
    body = LIVE_OVERALL.get(review.get("overall"), review.get("overall", ""))
    if red_points:
        body += ": " + ", ".join(red_points)
    kind = "Revisión de ejemplo" if review.get("is_example") else "Revisión en obra"
    if review.get("user_corrections"):
        kind += " · la persona corrigió algún punto"
    return {
        "title": f"{'🔔 NUEVA · ' if is_new else ''}**{sector}** · {time_ago(review.get('created_at'), now)}",
        "body": body,
        "meta": kind,
        "is_new": is_new,
    }
