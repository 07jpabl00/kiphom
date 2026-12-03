"""Single access point from the bot to the rest of KIPHOM.

The handlers only call these functions, never vision/, engine/ or db/ directly,
so the bot does not depend on how each part is implemented.

- Checklist + rules engine: engine/ (Gaby). The light of every point comes from here.
- Photo analysis: vision/gemini_client.py (Gaby). Raises VisionUnavailable on failure.
- Database: db/database.py (Juan M). Its functions are synchronous (they wait for
  Supabase), so they run in a thread: one slow request must not freeze other users.
"""

import asyncio
import hashlib
import logging

from db import database
from engine.checklist import load_checklist as _load_checklist
from engine.rules import evaluate as _evaluate
from vision.gemini_client import analyze_photos as _analyze_photos

logger = logging.getLogger(__name__)

_salt = ""


def init(settings) -> None:
    global _salt
    _salt = settings.user_hash_salt
    logger.info("Services ready (Gemini + rules engine + Supabase)")


async def get_sectors() -> list[dict]:
    return await asyncio.to_thread(database.get_sectors)


def load_checklist(element: str = "column"):
    return _load_checklist(element)


async def analyze_photos(photos: list[bytes], checklist):
    return await _analyze_photos(photos, checklist)


def evaluate(vision, measurements, checklist, corrections=None):
    """Deterministic engine (Gaby). The light of every point comes from here."""
    return _evaluate(vision, measurements, checklist, corrections)


def user_hash(telegram_user_id: int) -> str:
    """SHA-256 of salt + Telegram id. The raw id is never stored or logged."""
    return hashlib.sha256(f"{_salt}{telegram_user_id}".encode()).hexdigest()


async def save_review(record) -> str:
    return await asyncio.to_thread(database.save_review, record)


async def log_decision(actor: str, action: str, entity: str, entity_id: str, payload: dict) -> None:
    await asyncio.to_thread(database.log_decision, actor, action, entity, entity_id, payload)
