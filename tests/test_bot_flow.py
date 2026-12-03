"""Recorrido completo del bot con las partes reales conectadas (motor, Gemini, Supabase).

Telegram, Gemini y Supabase se simulan SOLO aquí (sin internet ni claves):
- Telegram: objetos falsos de Update/Context que registran lo que el bot envía.
- Gemini: se reemplaza vision.gemini_client._call_model.
- Supabase: el FakeClient de tests/test_database.py.
"""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

pytest.importorskip("telegram")

from telegram.ext import ConversationHandler  # noqa: E402

from bot import handlers_review as hr  # noqa: E402
from bot import services  # noqa: E402
from db import database  # noqa: E402
from tests.test_database import FakeClient  # noqa: E402
from vision import gemini_client as gc  # noqa: E402

SECTORS = [{"id": 1, "name": "Sector 1 - Norte", "center_lat": -11.9, "center_lon": -77.0},
           {"id": 4, "name": "Sector 4 - Ladera", "center_lat": -11.95, "center_lon": -77.01}]


class Chat:
    """Registra todo lo que el bot escribe."""

    def __init__(self):
        self.sent: list[str] = []
        self._id = 0

    async def send_message(self, text, reply_markup=None):
        self.sent.append(text)
        self._id += 1
        return SimpleNamespace(message_id=self._id)

    async def send_media_group(self, media):
        self.sent.append(f"[{len(media)} fotos]")

    @property
    def id(self):
        return 999


def make_update(chat, data=None, text=None, photo=False):
    query = None
    if data is not None:
        query = SimpleNamespace(data=data, answer=AsyncMock(), edit_message_text=AsyncMock(),
                                edit_message_reply_markup=AsyncMock())
    message = SimpleNamespace(
        text=text, reply_text=AsyncMock(side_effect=lambda t, **k: chat.sent.append(t)),
        photo=[SimpleNamespace(file_id="foto-1", file_size=1000)] if photo else [],
        document=None, media_group_id=None)
    return SimpleNamespace(callback_query=query, effective_chat=chat, effective_message=message,
                           effective_user=SimpleNamespace(id=12345))


def make_context():
    bot = MagicMock()
    bot.get_file = AsyncMock(return_value=SimpleNamespace(
        download_as_bytearray=AsyncMock(return_value=bytearray(b"\xff\xd8fake-jpeg"))))
    bot.edit_message_text = AsyncMock()
    bot.edit_message_reply_markup = AsyncMock()
    return SimpleNamespace(user_data={}, bot=bot)


@pytest.fixture
def world(monkeypatch):
    client = FakeClient()
    client.store["sectors"] = [dict(s) for s in SECTORS]
    monkeypatch.setattr(database, "_client", client)
    services.init(SimpleNamespace(user_hash_salt="s" * 32))
    gemini = {"calls": 0, "answer": "ok"}

    async def fake_model(system, parts, schema):
        gemini["calls"] += 1
        if gemini["answer"] == "down":
            raise ConnectionError("sin internet")
        checklist = services.load_checklist()
        if gemini["answer"] == "dog":
            return json.dumps({"photo_ok": False, "reason": "Es un perro.", "findings": []})
        return json.dumps({"photo_ok": True, "findings": [
            {"point_id": p.id, "status": "complies", "confidence": 0.95, "observation": "Se ve bien."}
            for p in checklist.visual_points]})
    monkeypatch.setattr(gc, "_call_model", fake_model)
    return SimpleNamespace(client=client, gemini=gemini)


def run(coro):
    return asyncio.run(coro)


def answer_measurements(chat, ctx, values):
    state = None
    for v in values:
        state = run(hr.measurement_received(make_update(chat, text=v), ctx))
    return state


def confirm_all_and_finish(chat, ctx, corrections=None):
    corrections = corrections or {}
    for pid in list(ctx.user_data["point_msgs"]):
        action = corrections.get(pid, "ok")
        if action != "ok":
            run(hr.point_action(make_update(chat, data=f"pt:{pid}:fix"), ctx))
        run(hr.point_action(make_update(chat, data=f"pt:{pid}:{action}"), ctx))
    return run(hr.finish_review(make_update(chat, data="review:finish"), ctx))


def test_full_review_with_ai_is_saved_to_supabase(world):
    chat, ctx = Chat(), make_context()
    assert run(hr.consent_accepted(make_update(chat, data="consent:yes"), ctx)) == hr.ELEMENT
    assert run(hr.element_chosen(make_update(chat, data="element:column"), ctx)) == hr.SECTOR
    assert run(hr.sector_chosen(make_update(chat, data="sector:4"), ctx)) == hr.PHOTOS
    assert run(hr.photo_received(make_update(chat, photo=True), ctx)) == hr.PHOTOS
    assert run(hr.analyze_pressed(make_update(chat, data="photos:analyze"), ctx)) == hr.MEASUREMENT
    assert world.gemini["calls"] == 1

    # Medidas: extremos 12 cm (falla, máx 10), centro 20, recubrimiento 2,5
    assert answer_measurements(chat, ctx, ["12", "20", "2,5"]) == hr.RESULT
    result = ctx.user_data["result"]
    lights = {v.point_id: (v.light, v.origin) for v in result.verdicts}
    assert lights["stirrup_spacing_end"] == ("red", "rule")
    assert lights["stirrup_hooks"] == ("green", "ai")
    assert result.overall == "red"
    assert any("E.070" in t for t in chat.sent)  # cada punto muestra su fuente real

    # El usuario corrige un punto (vuelve a medir) y confirma el resto
    assert confirm_all_and_finish(chat, ctx, {"stirrup_spacing_end": "green"}) == ConversationHandler.END
    row = world.client.store["reviews"][0]
    assert row["sector_id"] == 4 and row["overall"] == "green" and row["is_example"] is False
    assert row["user_corrections"] == {"stirrup_spacing_end": {"from": "red", "to": "green"}}
    assert row["ai_raw"]["photo_ok"] is True
    assert row["user_hash"] != "12345" and len(row["user_hash"]) == 64
    log = world.client.store["decision_log"][0]
    assert (log["action"], log["entity_id"]) == ("correct_point", row["id"])
    assert log["payload"] == {"point_id": "stirrup_spacing_end", "from": "red", "to": "green"}


def test_gemini_down_goes_to_manual_mode_and_still_saves(world):
    world.gemini["answer"] = "down"
    chat, ctx = Chat(), make_context()
    run(hr.consent_accepted(make_update(chat, data="consent:yes"), ctx))
    run(hr.element_chosen(make_update(chat, data="element:column"), ctx))
    run(hr.sector_chosen(make_update(chat, data="sector:1"), ctx))
    run(hr.photo_received(make_update(chat, photo=True), ctx))
    assert run(hr.analyze_pressed(make_update(chat, data="photos:analyze"), ctx)) == hr.ANALYSIS_ERROR
    assert run(hr.analysis_manual(make_update(chat, data="analysis:manual"), ctx)) == hr.MANUAL_VISUAL

    checklist = services.load_checklist()
    for p in checklist.visual_points:
        run(hr.manual_answer(make_update(chat, data=f"manual:{p.id}:green"), ctx))
    # "No puedo medir" el recubrimiento
    answer_measurements(chat, ctx, ["8", "20"])
    assert run(hr.measurement_skipped(make_update(chat, data="skip:concrete_cover"), ctx)) == hr.RESULT

    lights = {v.point_id: v.light for v in ctx.user_data["result"].verdicts}
    assert lights["concrete_cover"] == "gray" and ctx.user_data["result"].overall == "yellow"
    assert confirm_all_and_finish(chat, ctx) == ConversationHandler.END
    row = world.client.store["reviews"][0]
    assert row["ai_raw"] == {} and row["overall"] == "yellow"
    assert all(v["origin"] == "user" for v in row["verdicts"] if v["point_id"] in
               {p.id for p in checklist.visual_points})


def test_photo_that_is_not_a_column_asks_again(world):
    world.gemini["answer"] = "dog"
    chat, ctx = Chat(), make_context()
    run(hr.consent_accepted(make_update(chat, data="consent:yes"), ctx))
    run(hr.element_chosen(make_update(chat, data="element:column"), ctx))
    run(hr.sector_chosen(make_update(chat, data="sector:1"), ctx))
    run(hr.photo_received(make_update(chat, photo=True), ctx))
    assert run(hr.analyze_pressed(make_update(chat, data="photos:analyze"), ctx)) == hr.PHOTOS
    assert any("Es un perro" in t for t in chat.sent)
    assert ctx.user_data["photos"] == []  # pide fotos nuevas antes de cualquier medida
    assert "reviews" not in world.client.store


def test_example_command_runs_whole_flow_without_user_photos(world):
    chat, ctx = Chat(), make_context()
    ctx.user_data[hr.CONSENT_KEY] = True
    assert run(hr.example_command(make_update(chat, text="/ejemplo"), ctx)) == hr.RESULT
    assert world.gemini["calls"] == 1  # las fotos de assets/examples van a Gemini
    result = ctx.user_data["result"]
    assert result.overall == "red"  # el ejemplo siempre trae un punto en rojo
    assert confirm_all_and_finish(chat, ctx) == ConversationHandler.END
    assert world.client.store["reviews"][0]["is_example"] is True


def test_supabase_down_offers_retry_and_keeps_result(world, monkeypatch):
    chat, ctx = Chat(), make_context()
    run(hr.consent_accepted(make_update(chat, data="consent:yes"), ctx))
    run(hr.element_chosen(make_update(chat, data="element:column"), ctx))
    run(hr.sector_chosen(make_update(chat, data="sector:1"), ctx))
    run(hr.photo_received(make_update(chat, photo=True), ctx))
    run(hr.analyze_pressed(make_update(chat, data="photos:analyze"), ctx))
    answer_measurements(chat, ctx, ["8", "20", "3"])

    def broken(_record):
        raise database.DatabaseError("caído")
    monkeypatch.setattr(database, "save_review", broken)
    assert confirm_all_and_finish(chat, ctx) == hr.SAVE_ERROR
    monkeypatch.undo()
    world.client.store.setdefault("sectors", SECTORS)
    monkeypatch.setattr(database, "_client", world.client)
    assert run(hr.save_retry(make_update(chat, data="save:retry"), ctx)) == ConversationHandler.END
    assert world.client.store["reviews"][0]["overall"] == "green"
