"""Pruebas de vision/gemini_client.py SIN llamar a Gemini (se simula la respuesta)."""

import asyncio
import json

import pytest

from engine.checklist import load_checklist
from vision import gemini_client as gc
from vision.gemini_client import VisionUnavailable, analyze_photos, write_alert_text

FAKE_JPEG = b"\xff\xd8\xff\xe0fake"


class RateLimitError(Exception):
    code = 429


def fake_model(responses):
    """Devuelve un _call_model falso que entrega las respuestas en orden."""
    calls = {"n": 0}

    async def _fake(system, parts, schema):
        r = responses[min(calls["n"], len(responses) - 1)]
        calls["n"] += 1
        if isinstance(r, Exception):
            raise r
        return r

    return _fake, calls


@pytest.fixture(autouse=True)
def no_wait(monkeypatch):
    monkeypatch.setattr(gc, "RATE_LIMIT_WAITS", [0, 0])


@pytest.fixture
def checklist():
    return load_checklist("column")


def good_json(checklist, status="complies"):
    return json.dumps({"photo_ok": True, "reason": None, "findings": [
        {"point_id": p.id, "status": status, "confidence": 0.9, "observation": "se ve bien"}
        for p in checklist.visual_points
    ]})


def run(coro):
    return asyncio.run(coro)


def test_valid_response(monkeypatch, checklist):
    fake, _ = fake_model([good_json(checklist)])
    monkeypatch.setattr(gc, "_call_model", fake)
    r = run(analyze_photos([FAKE_JPEG], checklist))
    assert r.photo_ok and len(r.findings) == len(checklist.visual_points)


def test_bad_photo(monkeypatch, checklist):
    fake, _ = fake_model([json.dumps({"photo_ok": False, "reason": "no es una columna", "findings": []})])
    monkeypatch.setattr(gc, "_call_model", fake)
    r = run(analyze_photos([FAKE_JPEG], checklist))
    assert r.photo_ok is False and r.reason == "no es una columna"


def test_invalid_json_retries_once_then_ok(monkeypatch, checklist):
    fake, calls = fake_model(["esto no es json", good_json(checklist)])
    monkeypatch.setattr(gc, "_call_model", fake)
    assert run(analyze_photos([FAKE_JPEG], checklist)).photo_ok
    assert calls["n"] == 2


def test_invalid_json_twice_raises(monkeypatch, checklist):
    fake, _ = fake_model(["{malo", "{malo"])
    monkeypatch.setattr(gc, "_call_model", fake)
    with pytest.raises(VisionUnavailable):
        run(analyze_photos([FAKE_JPEG], checklist))


def test_confidence_out_of_range_counts_as_invalid(monkeypatch, checklist):
    bad = json.dumps({"photo_ok": True, "findings": [
        {"point_id": "stirrup_hooks", "status": "complies", "confidence": 7, "observation": "x"}]})
    fake, calls = fake_model([bad, good_json(checklist)])
    monkeypatch.setattr(gc, "_call_model", fake)
    run(analyze_photos([FAKE_JPEG], checklist))
    assert calls["n"] == 2


def test_unknown_point_ignored(monkeypatch, checklist):
    data = json.loads(good_json(checklist))
    data["findings"].append({"point_id": "inventado", "status": "fails", "confidence": 1, "observation": "x"})
    fake, _ = fake_model([json.dumps(data)])
    monkeypatch.setattr(gc, "_call_model", fake)
    r = run(analyze_photos([FAKE_JPEG], checklist))
    assert "inventado" not in {f.point_id for f in r.findings}


def test_rate_limit_retries_twice_then_ok(monkeypatch, checklist):
    fake, calls = fake_model([RateLimitError("429"), RateLimitError("429"), good_json(checklist)])
    monkeypatch.setattr(gc, "_call_model", fake)
    assert run(analyze_photos([FAKE_JPEG], checklist)).photo_ok
    assert calls["n"] == 3


def test_rate_limit_three_times_raises(monkeypatch, checklist):
    fake, _ = fake_model([RateLimitError("429")])
    monkeypatch.setattr(gc, "_call_model", fake)
    with pytest.raises(VisionUnavailable):
        run(analyze_photos([FAKE_JPEG], checklist))


def test_other_error_raises_vision_unavailable(monkeypatch, checklist):
    fake, _ = fake_model([ConnectionError("sin internet")])
    monkeypatch.setattr(gc, "_call_model", fake)
    with pytest.raises(VisionUnavailable):
        run(analyze_photos([FAKE_JPEG], checklist))


@pytest.mark.parametrize("n", [0, 4])
def test_photo_count_limits(checklist, n):
    with pytest.raises(ValueError):
        run(analyze_photos([FAKE_JPEG] * n, checklist))


# ---------------------------- Alertas ----------------------------
SUMMARY = {"sector_name": "Sector 4", "point_name": "Separación de estribos cerca de los extremos",
           "n_reviews": 10, "n_failed": 7}


def test_alert_uses_gemini_text_when_numbers_ok(monkeypatch):
    text = "En el Sector 4, 7 de 10 revisiones fallan. Se recomienda capacitación."
    fake, _ = fake_model([text])
    monkeypatch.setattr(gc, "_call_model", fake)
    assert run(write_alert_text(SUMMARY)) == text


def test_alert_with_invented_number_uses_template(monkeypatch):
    fake, _ = fake_model(["En el Sector 4, el 70% de las columnas falla. Inspección preventiva."])
    monkeypatch.setattr(gc, "_call_model", fake)
    out = run(write_alert_text(SUMMARY))
    assert "70" not in out and "7 de 10" in out


def test_alert_gemini_down_uses_template(monkeypatch):
    fake, _ = fake_model([ConnectionError("x")])
    monkeypatch.setattr(gc, "_call_model", fake)
    assert "7 de 10" in run(write_alert_text(SUMMARY))


def test_missing_key_raises(monkeypatch, checklist):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(gc, "_client", None)
    with pytest.raises(VisionUnavailable):
        gc._get_client()
