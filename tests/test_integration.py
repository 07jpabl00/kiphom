"""Pruebas de integración entre partes (Gaby + Juan M), sin internet.

Flujo: evaluate() -> ReviewRecord -> save_review() -> panel -> write_alert_text().
"""

import asyncio
import json

from core.models import Measurement, ReviewRecord, VisionFinding, VisionResult
from db import database
from engine.checklist import load_checklist
from engine.rules import evaluate
from panel import aggregation
from tests.test_database import FakeClient
from vision import gemini_client as gc


def make_review(corrections=None, spacing_end=12):
    c = load_checklist("column")
    vision = VisionResult(photo_ok=True, findings=[
        VisionFinding(point_id=p.id, status="complies", confidence=0.9, observation="ok")
        for p in c.visual_points])
    meds = [Measurement(point_id="stirrup_spacing_end", value=spacing_end, unit="cm"),
            Measurement(point_id="stirrup_spacing_center", value=20, unit="cm"),
            Measurement(point_id="concrete_cover", value=2.5, unit="cm")]
    result = evaluate(vision, meds, c, corrections)
    return ReviewRecord(
        user_hash="hash-de-prueba", sector_id=4, checklist_version=c.version,
        ai_raw=vision.model_dump(mode="json"),
        user_corrections={pid: {"from": "red", "to": new} for pid, new in (corrections or {}).items()},
        measurements=meds, result=result,
    )


def test_real_record_is_saved_by_database(monkeypatch):
    client = FakeClient()
    monkeypatch.setattr(database, "_client", client)
    review_id = database.save_review(make_review())
    row = client.store["reviews"][0]
    assert review_id and row["overall"] == "red"
    assert {v["point_id"] for v in row["verdicts"]} >= {"stirrup_hooks", "stirrup_spacing_end"}


def test_user_corrections_keep_from_to_keys(monkeypatch):
    """save_review() usa model_dump(): las correcciones deben guardarse como 'from'/'to'."""
    client = FakeClient()
    monkeypatch.setattr(database, "_client", client)
    database.save_review(make_review(corrections={"stirrup_spacing_end": "green"}))
    stored = client.store["reviews"][0]["user_corrections"]["stirrup_spacing_end"]
    assert stored == {"from": "red", "to": "green"}


def test_saved_verdicts_feed_the_panel_alerts(monkeypatch):
    """7 de 10 revisiones con estribos separados -> alerta, con texto de write_alert_text()."""
    client = FakeClient()
    monkeypatch.setattr(database, "_client", client)
    client.store["sectors"] = [{"id": 4, "name": "Sector 4 - Ladera",
                                "center_lat": -11.9, "center_lon": -77.0}]
    for i in range(10):
        database.save_review(make_review(spacing_end=12 if i < 7 else 8))

    async def fake_model(system, parts, schema):
        return "En el Sector 4 - Ladera, 7 de 10 revisiones fallan en la separación de estribos. Se recomienda capacitación."
    monkeypatch.setattr(gc, "_call_model", fake_model)

    alerts = aggregation.detect_alerts(writer=gc.write_alert_text)
    assert len(alerts) == 1
    a = alerts[0]
    assert (a["point_id"], a["n_failed"], a["n_reviews"]) == ("stirrup_spacing_end", 7, 10)
    assert "7 de 10" in a["text"]


def test_alert_summary_from_panel_is_accepted_by_write_alert_text(monkeypatch):
    """El resumen que arma Juan M trae claves extra (fail_ratio, recommendation): no debe romper."""
    summary = {"sector_id": 4, "sector_name": "Sector 4 - Ladera", "point_id": "stirrup_spacing_end",
               "point_name": "Separación de estribos cerca de los extremos", "n_reviews": 10,
               "n_failed": 7, "fail_ratio": 0.7, "recommendation": "Se recomienda capacitación."}

    async def invents(system, parts, schema):
        return "En el Sector 4, el 70% de las columnas falla."
    monkeypatch.setattr(gc, "_call_model", invents)
    text = asyncio.run(gc.write_alert_text(summary))
    assert "70" not in text and "7 de 10" in text
