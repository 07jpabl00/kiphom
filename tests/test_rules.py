"""Pruebas del motor de reglas: todos los casos de SPEC.md sección 6."""

import logging
from pathlib import Path

import pytest
import yaml

from core.models import (
    Checklist, ChecklistPoint, Measurement, Threshold, VisionFinding, VisionResult,
)
from engine.checklist import ChecklistError, load_checklist
from engine.rules import RECOMMENDATIONS, evaluate


# ---------- Checklist de prueba: 1 visual + 1 medición (umbral 10 cm) ----------
@pytest.fixture
def checklist():
    return Checklist(
        element="column", version="test-v1", confidence_min=0.7,
        points=[
            ChecklistPoint(id="hooks", name="Ganchos", kind="visual",
                           visual_criterion="ganchos a 135", source="Fuente A", reference_tip="t"),
            ChecklistPoint(id="spacing", name="Separación", kind="measurement",
                           question="¿cm?", threshold=Threshold(operator="<=", value=10, unit="cm"),
                           source="Fuente B", reference_tip="t"),
        ],
    )


def vision(status="complies", conf=0.9, photo_ok=True):
    return VisionResult(photo_ok=photo_ok, reason=None if photo_ok else "borrosa", findings=[
        VisionFinding(point_id="hooks", status=status, confidence=conf, observation="obs"),
    ])


def med(value, unit="cm"):
    return [Measurement(point_id="spacing", value=value, unit=unit)]


def light_of(result, pid):
    return next(v for v in result.verdicts if v.point_id == pid)


# ---------------------------- Puntos visuales ----------------------------
def test_visual_complies_green(checklist):
    v = light_of(evaluate(vision("complies"), med(8), checklist), "hooks")
    assert (v.light, v.origin, v.source) == ("green", "ai", "Fuente A")


def test_visual_fails_red(checklist):
    assert light_of(evaluate(vision("fails"), med(8), checklist), "hooks").light == "red"


def test_visual_low_confidence_yellow(checklist):
    assert light_of(evaluate(vision("complies", conf=0.5), med(8), checklist), "hooks").light == "yellow"


def test_confidence_exactly_min_is_accepted(checklist):
    assert light_of(evaluate(vision("complies", conf=0.7), med(8), checklist), "hooks").light == "green"


def test_visual_undeterminable_gray(checklist):
    assert light_of(evaluate(vision("undeterminable"), med(8), checklist), "hooks").light == "gray"


def test_undeterminable_low_confidence_still_gray(checklist):
    assert light_of(evaluate(vision("undeterminable", conf=0.2), med(8), checklist), "hooks").light == "gray"


def test_bad_photo_all_visual_gray(checklist):
    r = evaluate(vision("complies", photo_ok=False), med(8), checklist)
    assert light_of(r, "hooks").light == "gray"
    assert light_of(r, "spacing").light == "green"  # la medición no depende de la foto


def test_missing_finding_gray(checklist):
    r = evaluate(VisionResult(photo_ok=True, findings=[]), med(8), checklist)
    v = light_of(r, "hooks")
    assert (v.light, v.origin) == ("gray", "rule")


# ---------------------------- Mediciones ----------------------------
def test_measurement_complies_green(checklist):
    v = light_of(evaluate(vision(), med(10), checklist), "spacing")  # igual al límite: cumple
    assert (v.light, v.origin) == ("green", "rule")


def test_measurement_fails_red(checklist):
    assert light_of(evaluate(vision(), med(15), checklist), "spacing").light == "red"


def test_measurement_ge_operator(checklist):
    p = checklist.points[1].model_copy(update={"threshold": Threshold(operator=">=", value=4, unit="cm")})
    c = checklist.model_copy(update={"points": [checklist.points[0], p]})
    assert light_of(evaluate(vision(), med(3), c), "spacing").light == "red"
    assert light_of(evaluate(vision(), med(5), c), "spacing").light == "green"


def test_missing_measurement_gray(checklist):
    assert light_of(evaluate(vision(), [], checklist), "spacing").light == "gray"


def test_wrong_unit_gray(checklist):
    assert light_of(evaluate(vision(), med(80, unit="mm"), checklist), "spacing").light == "gray"


def test_pending_threshold_gray(checklist):
    p = checklist.points[1].model_copy(update={"threshold": Threshold(operator="<=", value=None, unit="cm")})
    c = checklist.model_copy(update={"points": [checklist.points[0], p]})
    assert light_of(evaluate(vision(), med(1), c), "spacing").light == "gray"


# ---------------------------- Correcciones ----------------------------
def test_user_correction_overrides(checklist):
    r = evaluate(vision("fails"), med(8), checklist, corrections={"hooks": "green"})
    v = light_of(r, "hooks")
    assert (v.light, v.origin) == ("green", "user")
    assert "está bien" in v.detail
    assert r.overall == "green"


def test_correction_unknown_point_raises(checklist):
    with pytest.raises(ValueError):
        evaluate(vision(), med(8), checklist, corrections={"nope": "green"})


def test_correction_invalid_light_raises(checklist):
    with pytest.raises(ValueError):
        evaluate(vision(), med(8), checklist, corrections={"hooks": "blue"})


# ---------------------------- Resultado global ----------------------------
def test_overall_red(checklist):
    r = evaluate(vision("complies"), med(20), checklist)
    assert (r.overall, r.recommendation) == ("red", RECOMMENDATIONS["red"])


def test_overall_yellow(checklist):
    r = evaluate(vision("complies", conf=0.3), med(8), checklist)
    assert (r.overall, r.recommendation) == ("yellow", RECOMMENDATIONS["yellow"])


def test_overall_yellow_from_gray(checklist):
    assert evaluate(vision("undeterminable"), med(8), checklist).overall == "yellow"


def test_overall_green(checklist):
    r = evaluate(vision("complies"), med(8), checklist)
    assert (r.overall, r.recommendation) == ("green", RECOMMENDATIONS["green"])
    assert r.checklist_version == "test-v1"


# ---------------------------- Checklist YAML ----------------------------
def test_real_yaml_loads_with_warnings(caplog):
    with caplog.at_level(logging.WARNING):
        c = load_checklist("column")
    assert 6 <= len(c.points) <= 8
    assert "TODO" not in caplog.text  # todas las fuentes completas


def test_real_checklist_typical_cases():
    """Con los umbrales reales de la E.070: estribos a 12 cm en el extremo -> rojo."""
    c = load_checklist("column")
    v = VisionResult(photo_ok=True, findings=[
        VisionFinding(point_id=p.id, status="complies", confidence=0.95, observation="ok")
        for p in c.visual_points
    ])
    good = [Measurement(point_id="stirrup_spacing_end", value=10, unit="cm"),
            Measurement(point_id="stirrup_spacing_center", value=20, unit="cm"),
            Measurement(point_id="concrete_cover", value=2.5, unit="cm")]
    assert evaluate(v, good, c).overall == "green"

    bad = [good[0].model_copy(update={"value": 12}), *good[1:]]
    r = evaluate(v, bad, c)
    assert r.overall == "red"
    assert light_of(r, "stirrup_spacing_end").light == "red"


def test_changing_yaml_threshold_changes_result(tmp_path: Path):
    """Criterio de aceptación: cambiar un umbral en el YAML cambia el resultado sin tocar código."""
    data = yaml.safe_load(Path("config/checklist_column.yaml").read_text(encoding="utf-8"))
    point = next(p for p in data["points"] if p["id"] == "stirrup_spacing_end")
    m = [Measurement(point_id="stirrup_spacing_end", value=12, unit="cm")]
    v = VisionResult(photo_ok=True, findings=[])

    def light_with(limit):
        point["threshold"]["value"] = limit
        (tmp_path / "checklist_column.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
        r = evaluate(v, m, load_checklist("column", config_dir=tmp_path))
        return light_of(r, "stirrup_spacing_end").light

    assert light_with(15) == "green"
    assert light_with(10) == "red"


def test_yaml_missing_field_clear_error(tmp_path: Path):
    (tmp_path / "checklist_column.yaml").write_text(
        "element: column\nversion: v\nconfidence_min: 0.7\npoints:\n  - id: a\n    name: A\n    kind: visual\n",
        encoding="utf-8")
    with pytest.raises(ChecklistError, match="inválido"):
        load_checklist("column", config_dir=tmp_path)


def test_missing_file_error(tmp_path: Path):
    with pytest.raises(ChecklistError, match="No existe"):
        load_checklist("beam", config_dir=tmp_path)
