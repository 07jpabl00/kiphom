import pytest
from pydantic import ValidationError

from core.models import (
    Checklist,
    ChecklistPoint,
    Measurement,
    PointVerdict,
    ReviewRecord,
    ReviewResult,
    Threshold,
    VisionFinding,
    VisionResult,
)


def visual_point(pid="stirrup_hooks"):
    return ChecklistPoint(
        id=pid, name="Ganchos a 135°", kind="visual",
        visual_criterion="Ganchos doblados a 135°", source="TODO", reference_tip="Hacia adentro",
    )


def measurement_point(pid="stirrup_spacing_end", value=10.0):
    return ChecklistPoint(
        id=pid, name="Separación de estribos", kind="measurement",
        question="Mide la separación (cm)", threshold=Threshold(operator="<=", value=value, unit="cm"),
        source="TODO", reference_tip="Más juntos cerca de los nudos",
    )


def test_valid_checklist():
    c = Checklist(element="column", version="column-v1", confidence_min=0.7,
                  points=[visual_point(), measurement_point()])
    assert len(c.visual_points) == 1 and len(c.measurement_points) == 1
    assert c.get_point("stirrup_hooks").kind == "visual"


def test_pending_threshold_allowed():
    p = measurement_point(value=None)
    assert p.threshold.is_pending


def test_visual_without_criterion_fails():
    with pytest.raises(ValidationError):
        ChecklistPoint(id="x", name="x", kind="visual", source="s", reference_tip="t")


def test_measurement_without_threshold_fails():
    with pytest.raises(ValidationError):
        ChecklistPoint(id="x", name="x", kind="measurement", question="q", source="s", reference_tip="t")


def test_repeated_ids_fail():
    with pytest.raises(ValidationError):
        Checklist(element="column", version="v", confidence_min=0.7,
                  points=[visual_point(), visual_point()])


@pytest.mark.parametrize("conf", [-0.1, 1.5])
def test_confidence_out_of_range_fails(conf):
    with pytest.raises(ValidationError):
        VisionFinding(point_id="a", status="complies", confidence=conf, observation="o")


def test_invalid_light_fails():
    with pytest.raises(ValidationError):
        PointVerdict(point_id="a", name="n", light="blue", origin="ai", detail="d", source="s")


def test_overall_cannot_be_gray():
    with pytest.raises(ValidationError):
        ReviewResult(checklist_version="v", verdicts=[], overall="gray", recommendation="r")


def test_negative_measurement_fails():
    with pytest.raises(ValidationError):
        Measurement(point_id="a", value=-1, unit="cm")


def test_review_record_serializes_from_to():
    result = ReviewResult(checklist_version="column-v1", verdicts=[], overall="green", recommendation="ok")
    vision = VisionResult(photo_ok=True, findings=[])
    rec = ReviewRecord(
        user_hash="abc", sector_id=1, checklist_version="column-v1",
        ai_raw=vision.model_dump(), user_corrections={"stirrup_hooks": {"from": "yellow", "to": "green"}},
        result=result,
    )
    d = rec.to_db_dict()
    assert d["user_corrections"]["stirrup_hooks"] == {"from": "yellow", "to": "green"}
