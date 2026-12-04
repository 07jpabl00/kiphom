"""Contratos de datos compartidos de KIPHOM (SPEC.md, sección 4).

Todos los módulos (bot, vision, engine, db, panel) intercambian datos usando
estos modelos. No cambiar sin avisar al grupo (dueña: Gaby).

Decisiones tomadas sobre lo que el SPEC no definía (ver CONTRATOS.md):
  - Threshold.value puede ser None = umbral pendiente (TODO) -> punto en gray.
  - Los modelos son inmutables (frozen): para "cambiar" uno se crea otro.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

# ---------------------------------------------------------------------------
# Tipos cerrados
# ---------------------------------------------------------------------------
Light = Literal["green", "yellow", "red", "gray"]
Overall = Literal["green", "yellow", "red"]
Origin = Literal["ai", "user", "rule"]
FindingStatus = Literal["complies", "fails", "undeterminable"]
PointKind = Literal["visual", "measurement"]
Operator = Literal["<=", ">="]
Element = Literal["column"]


class _Frozen(BaseModel):
    """Base: inmutable y sin campos extra no declarados."""

    model_config = ConfigDict(frozen=True, extra="forbid")


# ---------------------------------------------------------------------------
# Checklist
# ---------------------------------------------------------------------------
class Threshold(_Frozen):
    operator: Operator
    value: float | None = Field(
        default=None,
        description="None = umbral pendiente (TODO en el YAML). El punto se evalúa en gray.",
    )
    unit: str = Field(min_length=1)

    @property
    def is_pending(self) -> bool:
        return self.value is None


class ChecklistPoint(_Frozen):
    id: str = Field(min_length=1, pattern=r"^[a-z0-9_]+$")
    name: str = Field(min_length=1)
    kind: PointKind
    visual_criterion: str | None = None
    question: str | None = None
    threshold: Threshold | None = None
    source: str = Field(min_length=1)
    reference_tip: str = Field(min_length=1)
    how_to_fix: str | None = Field(
        default=None,
        description="Cómo corregirlo, en lenguaje simple. El bot lo muestra si el punto sale rojo o amarillo.",
    )

    @model_validator(mode="after")
    def _check_kind_fields(self) -> "ChecklistPoint":
        if self.kind == "visual":
            if not self.visual_criterion:
                raise ValueError(f"Punto '{self.id}': un punto visual necesita visual_criterion")
        else:  # measurement
            if not self.question:
                raise ValueError(f"Punto '{self.id}': un punto measurement necesita question")
            if self.threshold is None:
                raise ValueError(f"Punto '{self.id}': un punto measurement necesita threshold")
        return self


class Checklist(_Frozen):
    element: Element
    version: str = Field(min_length=1)
    confidence_min: float = Field(ge=0.0, le=1.0)
    points: list[ChecklistPoint] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_unique_ids(self) -> "Checklist":
        ids = [p.id for p in self.points]
        repeated = {i for i in ids if ids.count(i) > 1}
        if repeated:
            raise ValueError(f"IDs de punto repetidos en el checklist: {sorted(repeated)}")
        return self

    def get_point(self, point_id: str) -> ChecklistPoint | None:
        return next((p for p in self.points if p.id == point_id), None)

    @property
    def visual_points(self) -> list[ChecklistPoint]:
        return [p for p in self.points if p.kind == "visual"]

    @property
    def measurement_points(self) -> list[ChecklistPoint]:
        return [p for p in self.points if p.kind == "measurement"]


# ---------------------------------------------------------------------------
# Visión (lo que devuelve Gemini)
# ---------------------------------------------------------------------------
class VisionFinding(_Frozen):
    point_id: str = Field(min_length=1)
    status: FindingStatus
    confidence: float = Field(ge=0.0, le=1.0)
    observation: str


class VisionResult(_Frozen):
    photo_ok: bool
    reason: str | None = None
    findings: list[VisionFinding] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Mediciones del usuario
# ---------------------------------------------------------------------------
class Measurement(_Frozen):
    point_id: str = Field(min_length=1)
    value: float = Field(ge=0.0)
    unit: str = Field(min_length=1)


# ---------------------------------------------------------------------------
# Resultado de la evaluación (lo produce engine/rules.py)
# ---------------------------------------------------------------------------
class PointVerdict(_Frozen):
    point_id: str
    name: str
    light: Light
    origin: Origin
    detail: str
    source: str


class ReviewResult(_Frozen):
    checklist_version: str
    verdicts: list[PointVerdict]
    overall: Overall
    recommendation: str


# ---------------------------------------------------------------------------
# Registro que se guarda en Supabase
# ---------------------------------------------------------------------------
class CorrectionEntry(_Frozen):
    """Una corrección del usuario: de qué color a qué color."""

    # serialize_by_alias: cualquier model_dump() escribe "from" (no "from_"),
    # así db/database.py lo guarda bien sin pasar by_alias=True.
    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True,
                              serialize_by_alias=True)

    from_: Light = Field(alias="from")
    to: Light


class ReviewRecord(_Frozen):
    user_hash: str = Field(min_length=1)
    sector_id: int = Field(ge=1)
    element: Element = "column"
    is_example: bool = False
    checklist_version: str
    ai_raw: dict = Field(default_factory=dict)
    user_corrections: dict[str, CorrectionEntry] = Field(default_factory=dict)
    measurements: list[Measurement] = Field(default_factory=list)
    result: ReviewResult

    def to_db_dict(self) -> dict:
        """Dict listo para Supabase (claves 'from'/'to' en las correcciones)."""
        return self.model_dump(mode="json", by_alias=True)
