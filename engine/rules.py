"""Motor de reglas determinista (SPEC.md sección 6).

Aquí, y solo aquí, se decide el semáforo. La IA solo aporta lo que ve (VisionResult).
"""

from __future__ import annotations

from core.models import (
    Checklist,
    ChecklistPoint,
    Light,
    Measurement,
    PointVerdict,
    ReviewResult,
    VisionFinding,
    VisionResult,
)

VALID_LIGHTS = {"green", "yellow", "red", "gray"}

USER_LABEL_ES = {"green": "está bien", "red": "hay que corregir", "yellow": "revísalo",
                 "gray": "no se pudo ver"}

RECOMMENDATIONS = {
    "red": (
        "Todavía no eches el concreto. Primero arregla los puntos en rojo: debajo de cada "
        "uno te digo cómo. Si puedes, pide a un ingeniero o a un maestro con experiencia "
        "que lo vea."
    ),
    "yellow": "Antes de echar el concreto, mira bien los puntos en amarillo o en blanco.",
    "green": (
        "Todo lo que revisamos está bien. La decisión de echar el concreto es tuya: "
        "esta revisión no reemplaza a un profesional."
    ),
}


def _verdict(point: ChecklistPoint, light: Light, origin: str, detail: str) -> PointVerdict:
    return PointVerdict(
        point_id=point.id, name=point.name, light=light,
        origin=origin, detail=detail, source=point.source,
    )


def _evaluate_visual(point: ChecklistPoint, vision: VisionResult,
                     findings: dict[str, VisionFinding], confidence_min: float) -> PointVerdict:
    if not vision.photo_ok:
        reason = f" ({vision.reason})" if vision.reason else ""
        return _verdict(point, "gray", "ai",
                        f"No pude ver este punto en tus fotos{reason}.")

    finding = findings.get(point.id)
    if finding is None:
        return _verdict(point, "gray", "rule", "No tengo información de este punto.")

    obs = f" En la foto se ve: {finding.observation}" if finding.observation else ""

    if finding.status == "undeterminable":
        return _verdict(point, "gray", "ai", f"No se ve bien en la foto. Si puedes, toma otra más de cerca.{obs}")
    if finding.confidence < confidence_min:
        return _verdict(point, "yellow", "ai",
                        f"No estoy seguro con la foto (seguridad {finding.confidence:.0%}); "
                        f"míralo tú con la referencia.{obs}")
    if finding.status == "complies":
        return _verdict(point, "green", "ai", f"Se ve bien.{obs}")
    return _verdict(point, "red", "ai", f"Se ve un problema.{obs}")


def _evaluate_measurement(point: ChecklistPoint,
                          measurements: dict[str, Measurement]) -> PointVerdict:
    th = point.threshold
    if th is None or th.is_pending:
        return _verdict(point, "gray", "rule",
                        "Todavía no tenemos la medida permitida confirmada para este punto.")

    m = measurements.get(point.id)
    if m is None:
        return _verdict(point, "gray", "rule", "No tengo la medida de este punto.")
    if m.unit.strip().lower() != th.unit.strip().lower():
        return _verdict(point, "gray", "rule",
                        f"La medida vino en {m.unit} y el límite está en {th.unit}; vuelve a medir.")

    ok = m.value <= th.value if th.operator == "<=" else m.value >= th.value
    limit = "como máximo" if th.operator == "<=" else "como mínimo"
    detail = f"Mediste {m.value:g} {th.unit} y debe ser {limit} {th.value:g} {th.unit}."
    return _verdict(point, "green" if ok else "red", "rule", detail)


def _overall(verdicts: list[PointVerdict]) -> str:
    lights = {v.light for v in verdicts}
    if "red" in lights:
        return "red"
    if lights & {"yellow", "gray"}:
        return "yellow"
    return "green"


def evaluate(vision: VisionResult, measurements: list[Measurement], checklist: Checklist,
             corrections: dict[str, str] | None = None) -> ReviewResult:
    """Calcula el semáforo por punto y el resultado global (SPEC.md sección 6).

    corrections: {point_id: light} elegido por el usuario. Sobrescribe el resultado
    del punto con origin="user". Puntos o colores inválidos lanzan ValueError.
    """
    findings = {f.point_id: f for f in vision.findings}
    meds = {m.point_id: m for m in measurements}
    corrections = corrections or {}

    for pid, light in corrections.items():
        if checklist.get_point(pid) is None:
            raise ValueError(f"Corrección para un punto que no existe: '{pid}'")
        if light not in VALID_LIGHTS:
            raise ValueError(f"Color inválido en la corrección de '{pid}': '{light}'")

    verdicts: list[PointVerdict] = []
    for point in checklist.points:
        if point.kind == "visual":
            v = _evaluate_visual(point, vision, findings, checklist.confidence_min)
        else:
            v = _evaluate_measurement(point, meds)

        if point.id in corrections:
            new = corrections[point.id]
            # The previous light is kept in ReviewRecord.user_corrections (traceability).
            v = _verdict(point, new, "user", f"Lo marcaste tú como «{USER_LABEL_ES[new]}».")
        verdicts.append(v)

    overall = _overall(verdicts)
    return ReviewResult(
        checklist_version=checklist.version,
        verdicts=verdicts,
        overall=overall,
        recommendation=RECOMMENDATIONS[overall],
    )
