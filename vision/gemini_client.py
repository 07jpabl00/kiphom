"""Única parte del proyecto que habla con Gemini (SPEC.md sección 5 y 9).

- analyze_photos(): Gemini DESCRIBE las fotos. No decide el semáforo (eso es engine/rules.py).
- write_alert_text(): Gemini REDACTA el texto de una alerta usando solo los datos recibidos.

Para cambiar de proveedor de IA basta con reescribir _call_model(); el resto no cambia.
Variables de entorno (.env): GEMINI_API_KEY, GEMINI_MODEL.
"""

from __future__ import annotations

import asyncio
import logging
import os
import re

from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError
from typing import Literal

from core.models import Checklist, VisionFinding, VisionResult
from vision import prompts

load_dotenv()
logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.5-flash"
TEMPERATURE = 0.1
TIMEOUT_SECONDS = 60
RATE_LIMIT_WAITS = [5, 15]  # segundos de espera antes de cada reintento por 429 (máx. 2)
MAX_PHOTOS = 3


class VisionUnavailable(Exception):
    """Gemini no respondió algo válido. El bot debe pasar a modo manual."""


# ---------------------------------------------------------------------------
# Esquema simple que se le pide a Gemini (sin restricciones que el API no soporta).
# Luego se valida con el contrato real VisionResult.
# ---------------------------------------------------------------------------
class _GeminiFinding(BaseModel):
    point_id: str
    status: Literal["complies", "fails", "undeterminable"]
    confidence: float
    observation: str


class _GeminiVisionOut(BaseModel):
    photo_ok: bool
    reason: str | None = None
    findings: list[_GeminiFinding] = []


# ---------------------------------------------------------------------------
# Acceso al modelo (aislado)
# ---------------------------------------------------------------------------
_client = None


def _get_client():
    global _client
    if _client is None:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise VisionUnavailable("Falta GEMINI_API_KEY en el archivo .env")
        from google import genai  # import aquí para no exigir el SDK en las pruebas

        _client = genai.Client(api_key=api_key)
    return _client


def _model_name() -> str:
    return os.getenv("GEMINI_MODEL", DEFAULT_MODEL)


def _mime_type(data: bytes) -> str:
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return "image/jpeg"  # Telegram envía las fotos en JPEG


async def _call_model(system: str, parts: list, schema: type[BaseModel] | None) -> str:
    """Hace UNA llamada a Gemini y devuelve el texto de la respuesta."""
    from google.genai import types

    contents = [
        types.Part.from_bytes(data=p, mime_type=_mime_type(p)) if isinstance(p, bytes) else p
        for p in parts
    ]
    config_kwargs = {"system_instruction": system, "temperature": TEMPERATURE}
    if schema is not None:
        config_kwargs["response_mime_type"] = "application/json"
        config_kwargs["response_schema"] = schema

    response = await asyncio.wait_for(
        _get_client().aio.models.generate_content(
            model=_model_name(),
            contents=contents,
            config=types.GenerateContentConfig(**config_kwargs),
        ),
        timeout=TIMEOUT_SECONDS,
    )
    return response.text or ""


def _is_rate_limit(exc: Exception) -> bool:
    return getattr(exc, "code", None) == 429 or "429" in str(exc)[:200]


async def _call_with_retries(system: str, parts: list, schema=None) -> str:
    """Reintenta solo por límite de uso (429), hasta 2 veces."""
    for attempt in range(len(RATE_LIMIT_WAITS) + 1):
        try:
            return await _call_model(system, parts, schema)
        except VisionUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001 - cualquier error del proveedor
            if _is_rate_limit(exc) and attempt < len(RATE_LIMIT_WAITS):
                wait = RATE_LIMIT_WAITS[attempt]
                logger.warning("Gemini 429 (límite). Reintento en %ss.", wait)
                await asyncio.sleep(wait)
                continue
            code = getattr(exc, "code", "")
            detail = str(exc).replace("\n", " ")[:300]
            logger.error("Error llamando a Gemini: %s %s - %s", type(exc).__name__, code, detail)
            raise VisionUnavailable(
                f"Gemini no disponible: {type(exc).__name__} {code} - {detail}") from exc
    raise VisionUnavailable("Gemini sigue con límite de uso (429)")


# ---------------------------------------------------------------------------
# analyze_photos
# ---------------------------------------------------------------------------
def _parse_vision(text: str, checklist: Checklist) -> VisionResult:
    """Convierte el JSON de Gemini en un VisionResult válido. Lanza ValueError si no se puede."""
    raw = _GeminiVisionOut.model_validate_json(text)
    valid_ids = {p.id for p in checklist.visual_points}
    findings = []
    for f in raw.findings:
        if f.point_id not in valid_ids:
            logger.warning("Gemini devolvió un punto desconocido: %s (ignorado)", f.point_id)
            continue
        findings.append(VisionFinding(
            point_id=f.point_id, status=f.status,
            confidence=f.confidence, observation=f.observation.strip(),
        ))
    return VisionResult(photo_ok=raw.photo_ok, reason=raw.reason,
                        findings=findings if raw.photo_ok else [])


async def analyze_photos(photos: list[bytes], checklist: Checklist) -> VisionResult:
    """Envía 1 a 3 fotos a Gemini y devuelve lo que ve en cada punto visual.

    Lanza VisionUnavailable si Gemini falla tras los reintentos (el bot pasa a modo manual).
    """
    if not 1 <= len(photos) <= MAX_PHOTOS:
        raise ValueError(f"Se esperan de 1 a {MAX_PHOTOS} fotos, llegaron {len(photos)}")
    if not checklist.visual_points:
        return VisionResult(photo_ok=True, findings=[])

    parts = [*photos, prompts.build_vision_prompt(checklist)]
    for attempt in (1, 2):  # JSON inválido -> 1 reintento
        text = await _call_with_retries(prompts.VISION_SYSTEM, parts, _GeminiVisionOut)
        try:
            return _parse_vision(text, checklist)
        except (ValidationError, ValueError) as exc:
            logger.warning("Respuesta de Gemini inválida (intento %s): %s", attempt, exc)
    raise VisionUnavailable("Gemini devolvió un JSON inválido dos veces")


# ---------------------------------------------------------------------------
# write_alert_text
# ---------------------------------------------------------------------------
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def _numbers_in(text: str) -> set[str]:
    return {n.replace(",", ".") for n in _NUMBER.findall(text)}


def template_alert(summary: dict) -> str:
    """Texto de respaldo, sin IA."""
    sector = summary.get("sector_name", "el sector")
    point = summary.get("point_name", "un mismo punto")
    n_failed = summary.get("n_failed", "?")
    n_reviews = summary.get("n_reviews", "?")
    return (f"{sector}: {n_failed} de {n_reviews} revisiones de columnas tienen en rojo "
            f"el punto «{point}». Se recomienda una inspección preventiva y una "
            f"capacitación a maestros de obra en este sector.")


async def write_alert_text(summary: dict) -> str:
    """Redacta una alerta de 2-3 frases usando SOLO los datos de `summary`.

    Claves esperadas: sector_name, point_name, n_reviews, n_failed (otras se permiten).
    Si Gemini falla o inventa un número que no está en el resumen, devuelve la plantilla.
    """
    try:
        text = (await _call_with_retries(
            prompts.ALERT_SYSTEM, [prompts.build_alert_prompt(summary)])).strip()
    except VisionUnavailable:
        return template_alert(summary)

    allowed = _numbers_in(" ".join(str(v) for v in summary.values()))
    invented = _numbers_in(text) - allowed
    if not text or invented:
        logger.warning("Alerta de Gemini descartada (vacía o con cifras inventadas: %s)", invented)
        return template_alert(summary)
    return text
