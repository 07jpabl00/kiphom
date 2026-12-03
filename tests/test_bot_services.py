"""bot/services.py conectado a las partes reales (sin Telegram, sin internet).

Gemini y Supabase se simulan solo aquí, en las pruebas; el bot siempre usa los reales.
"""

import asyncio
import json
from types import SimpleNamespace

from bot import example_data, services
from core.models import Checklist, Measurement, VisionFinding, VisionResult
from db import database
from tests.test_database import FakeClient
from vision import gemini_client as gc


def _init(salt="a" * 32):
    services.init(SimpleNamespace(user_hash_salt=salt))


def test_load_checklist_is_the_real_yaml():
    checklist = services.load_checklist()
    assert isinstance(checklist, Checklist)
    assert {"stirrup_hooks", "stirrup_spacing_end", "concrete_cover"} <= {p.id for p in checklist.points}
    assert all("TODO" not in p.source for p in checklist.points)


def test_get_sectors_reads_supabase(monkeypatch):
    client = FakeClient()
    client.store["sectors"] = [{"id": 1, "name": "Sector 1 - Norte", "center_lat": 0, "center_lon": 0}]
    monkeypatch.setattr(database, "_client", client)
    assert asyncio.run(services.get_sectors())[0]["name"] == "Sector 1 - Norte"


def test_analyze_photos_uses_gemini(monkeypatch):
    checklist = services.load_checklist()

    async def fake_model(system, parts, schema):
        return json.dumps({"photo_ok": True, "findings": [
            {"point_id": p.id, "status": "complies", "confidence": 0.9, "observation": "ok"}
            for p in checklist.visual_points]})
    monkeypatch.setattr(gc, "_call_model", fake_model)
    result = asyncio.run(services.analyze_photos([b"\xff\xd8x"], checklist))
    assert result.photo_ok and len(result.findings) == len(checklist.visual_points)


def test_manual_mode_answers_enter_as_user_corrections():
    """El bot manda photo_ok=False en modo manual y las respuestas como correcciones."""
    checklist = services.load_checklist()
    vision = VisionResult(photo_ok=False, reason="Modo manual: sin análisis de fotos.", findings=[])
    r = services.evaluate(vision, [], checklist, {"stirrup_hooks": "green"})
    lights = {v.point_id: (v.light, v.origin) for v in r.verdicts}
    assert lights["stirrup_hooks"] == ("green", "user")
    assert lights["bar_alignment"][0] == "gray"
    assert lights["concrete_cover"] == ("gray", "rule")  # "No puedo medir"
    assert r.overall == "yellow"


def test_user_hash_is_salted_and_stable():
    _init("a" * 32)
    h1 = services.user_hash(12345)
    assert len(h1) == 64 and "12345" not in h1
    assert services.user_hash(12345) == h1
    _init("b" * 32)
    assert services.user_hash(12345) != h1


def test_example_measurements_give_exactly_one_red_point():
    checklist = services.load_checklist()
    measures = example_data.example_measurements(checklist)
    assert {m.point_id for m in measures} == {p.id for p in checklist.measurement_points}
    good_vision = VisionResult(photo_ok=True, findings=[
        VisionFinding(point_id=p.id, status="complies", confidence=0.9, observation="ok")
        for p in checklist.visual_points])
    lights = [v.light for v in services.evaluate(good_vision, measures, checklist).verdicts]
    assert lights.count("red") == 1 and lights.count("green") == len(lights) - 1


def test_example_measurements_skip_pending_thresholds():
    checklist = services.load_checklist()
    p = checklist.measurement_points[0]
    pending = p.model_copy(update={"threshold": p.threshold.model_copy(update={"value": None})})
    c = checklist.model_copy(update={"points": [pending if x.id == p.id else x for x in checklist.points]})
    assert p.id not in {m.point_id for m in example_data.example_measurements(c)}


def test_save_review_and_log_decision_go_to_supabase(monkeypatch):
    client = FakeClient()
    monkeypatch.setattr(database, "_client", client)
    from tests.test_integration import make_review
    review_id = asyncio.run(services.save_review(make_review()))
    asyncio.run(services.log_decision("user", "correct_point", "review", review_id, {"point_id": "x"}))
    assert client.store["reviews"][0]["id"] == review_id
    assert client.store["decision_log"][0]["entity_id"] == review_id


def test_measurement_contract():
    m = Measurement(point_id="concrete_cover", value=2.5, unit="cm")
    assert m.value == 2.5
