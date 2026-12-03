"""KIPHOM data layer on Supabase (owner: Juan M).

Used by the bot (get_sectors, save_review, log_decision) and by the panel
(the rest). Signatures follow SPEC.md, section 5.

Secrets: SUPABASE_URL and SUPABASE_SERVICE_KEY are read from environment
variables / .env (bot, local panel) or from st.secrets (Streamlit Cloud).
The key must be the SECRET key (sb_secret_...), never the publishable one.

Errors: every call to Supabase is wrapped; on failure a DatabaseError is
raised with a clear Spanish message (safe to show to a user). Logs never
include keys, user hashes or review contents.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from dotenv import load_dotenv

if TYPE_CHECKING:  # core/models.py is Gaby's; only needed for type hints.
    from core.models import ReviewRecord

logger = logging.getLogger(__name__)

ALERT_STATUSES = {"pending", "validated", "dismissed"}
OVERALL_VALUES = {"green", "yellow", "red"}

# Columns the panel may read. user_hash and ai_raw are intentionally left out
# so no screen of the panel can ever show them.
REVIEW_PUBLIC_COLUMNS = (
    "id,created_at,sector_id,element,is_example,checklist_version,"
    "overall,verdicts,user_corrections,measurements"
)


class DatabaseError(Exception):
    """Raised when the database cannot complete an operation."""


_client: Any = None


# ---------------------------------------------------------------------------
# Connection
# ---------------------------------------------------------------------------
def _read_setting(name: str) -> str:
    """Environment / .env first; then Streamlit secrets if available."""
    value = os.getenv(name, "").strip()
    if value:
        return value
    try:
        import streamlit as st  # only present in the panel

        return str(st.secrets.get(name, "")).strip()
    except Exception:  # noqa: BLE001 - no streamlit or no secrets file
        return ""


def get_client() -> Any:
    """Create the Supabase client once and reuse it."""
    global _client
    if _client is not None:
        return _client

    load_dotenv()  # does not override variables that already exist
    url = _read_setting("SUPABASE_URL")
    key = _read_setting("SUPABASE_SERVICE_KEY")

    if not url or not key:
        raise DatabaseError(
            "Faltan SUPABASE_URL o SUPABASE_SERVICE_KEY. Revisa tu .env "
            "(o los secrets de Streamlit)."
        )
    if key.startswith("sb_publishable_"):
        raise DatabaseError(
            "SUPABASE_SERVICE_KEY tiene la clave publishable. Usa la clave "
            "secreta (sb_secret_...) de Project Settings -> API Keys."
        )

    try:
        from supabase import create_client

        _client = create_client(url, key)
    except Exception as exc:  # noqa: BLE001
        logger.error("Could not create Supabase client: %s", type(exc).__name__)
        raise DatabaseError("No se pudo conectar con la base de datos.") from exc
    return _client


def _run(description: str, query: Any) -> list[dict]:
    """Execute a query builder and return its rows, with clear errors."""
    try:
        response = query.execute()
    except Exception as exc:  # noqa: BLE001
        # Only the exception type is logged: messages may contain data.
        logger.error("Database error while %s: %s", description, type(exc).__name__)
        raise DatabaseError(
            f"La base de datos no respondió al {description}. Intenta de nuevo."
        ) from exc
    return response.data or []


# ---------------------------------------------------------------------------
# Used by the bot
# ---------------------------------------------------------------------------
def get_sectors() -> list[dict]:
    """Sectors for the bot buttons: [{id, name, center_lat, center_lon}]."""
    query = (
        get_client()
        .table("sectors")
        .select("id,name,center_lat,center_lon")
        .order("id")
    )
    return _run("leer los sectores", query)


def save_review(record: "ReviewRecord | dict") -> str:
    """Save one review and return its id.

    Accepts the pydantic ReviewRecord from core/models.py or an equivalent dict.
    """
    data = record.model_dump(mode="json") if hasattr(record, "model_dump") else dict(record)

    try:
        result = data["result"]
        row = {
            "user_hash": data["user_hash"],
            "sector_id": int(data["sector_id"]),
            "element": data["element"],
            "is_example": bool(data["is_example"]),
            "checklist_version": data["checklist_version"],
            "overall": result["overall"],
            "verdicts": result["verdicts"],
            # ai_raw may be empty when Gemini failed and the bot went manual.
            "ai_raw": data.get("ai_raw") or {},
            "user_corrections": data.get("user_corrections") or {},
            "measurements": data.get("measurements") or [],
        }
    except (KeyError, TypeError, ValueError) as exc:
        raise DatabaseError("La revisión está incompleta y no se guardó.") from exc

    if not row["user_hash"]:
        raise DatabaseError("La revisión no tiene user_hash y no se guardó.")
    if row["overall"] not in OVERALL_VALUES:
        raise DatabaseError("La revisión tiene un resultado global inválido.")

    rows = _run("guardar la revisión", get_client().table("reviews").insert(row))
    if not rows:
        raise DatabaseError("La base de datos no confirmó el guardado de la revisión.")
    review_id = str(rows[0]["id"])
    logger.info("Review saved (sector %s, overall %s)", row["sector_id"], row["overall"])
    return review_id


def log_decision(actor: str, action: str, entity: str, entity_id: str, payload: dict) -> None:
    """Record a human decision in decision_log."""
    row = {
        "actor": actor,
        "action": action,
        "entity": entity,
        "entity_id": str(entity_id),
        "payload": payload or {},
    }
    _run("registrar la decisión", get_client().table("decision_log").insert(row))
    logger.info("Decision logged: %s %s", action, entity)


# ---------------------------------------------------------------------------
# Used by the panel
# ---------------------------------------------------------------------------
def get_reviews(sector_id: int | None = None, include_examples: bool = False) -> list[dict]:
    """Reviews without personal data (no user_hash), newest first."""
    query = get_client().table("reviews").select(REVIEW_PUBLIC_COLUMNS)
    if sector_id is not None:
        query = query.eq("sector_id", sector_id)
    if not include_examples:
        query = query.eq("is_example", False)
    query = query.order("created_at", desc=True)
    return _run("leer las revisiones", query)


def save_alert(sector_id: int, point_id: str, n_reviews: int, n_failed: int, text: str) -> str:
    """Create a pending alert and return its id.

    The numbers come from the panel's code, never from the AI.
    """
    if n_reviews <= 0 or not 0 <= n_failed <= n_reviews:
        raise DatabaseError("Los números de la alerta no son válidos.")
    row = {
        "sector_id": int(sector_id),
        "point_id": point_id,
        "n_reviews": int(n_reviews),
        "n_failed": int(n_failed),
        "text": text,
        "status": "pending",
    }
    rows = _run("guardar la alerta", get_client().table("alerts").insert(row))
    if not rows:
        raise DatabaseError("La base de datos no confirmó el guardado de la alerta.")
    return str(rows[0]["id"])


def get_alerts(status: str | None = None) -> list[dict]:
    """Alerts, newest first; optionally only one status."""
    if status is not None and status not in ALERT_STATUSES:
        raise DatabaseError(f"Estado de alerta inválido: {status}.")
    query = get_client().table("alerts").select("*")
    if status is not None:
        query = query.eq("status", status)
    query = query.order("created_at", desc=True)
    return _run("leer las alertas", query)


def update_alert_status(alert_id: str, status: str, actor: str) -> None:
    """Validate or dismiss a pending alert and record it in decision_log."""
    if status not in {"validated", "dismissed"}:
        raise DatabaseError("Una alerta solo se puede validar o descartar.")

    values = {"status": status, "decided_at": datetime.now(timezone.utc).isoformat()}
    query = (
        get_client()
        .table("alerts")
        .update(values)
        .eq("id", alert_id)
        .eq("status", "pending")  # an alert is decided only once
    )
    rows = _run("actualizar la alerta", query)
    if not rows:
        raise DatabaseError("Esa alerta no existe o ya fue decidida.")

    log_decision(
        actor=actor,
        action=f"alert_{status}",
        entity="alert",
        entity_id=alert_id,
        payload={"from": "pending", "to": status},
    )
