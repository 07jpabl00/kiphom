"""Carga y valida el checklist desde config/<archivo>.yaml (SPEC.md sección 7)."""

from __future__ import annotations

import logging
from pathlib import Path

import yaml
from pydantic import ValidationError

from core.models import Checklist

logger = logging.getLogger(__name__)

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


class ChecklistError(Exception):
    """El checklist no existe o tiene un formato inválido."""


def load_checklist(element: str = "column", config_dir: Path | None = None) -> Checklist:
    """Lee config/checklist_<element>.yaml y lo valida con el modelo Checklist.

    Avisa (warning) por cada umbral pendiente (value: null) o fuente "TODO".
    Lanza ChecklistError con un mensaje claro si falta un campo o el archivo no existe.
    """
    path = (config_dir or CONFIG_DIR) / f"checklist_{element}.yaml"
    if not path.exists():
        raise ChecklistError(f"No existe el checklist: {path}")

    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ChecklistError(f"El YAML {path.name} tiene un error de formato: {exc}") from exc

    try:
        checklist = Checklist.model_validate(data)
    except ValidationError as exc:
        problems = "; ".join(
            f"{'.'.join(str(x) for x in e['loc'])}: {e['msg']}" for e in exc.errors()
        )
        raise ChecklistError(f"Checklist {path.name} inválido -> {problems}") from exc

    for p in checklist.points:
        if p.threshold is not None and p.threshold.is_pending:
            logger.warning("Punto '%s': umbral pendiente (TODO). Se evaluará en gris.", p.id)
        if p.source.strip().upper().startswith("TODO"):
            logger.warning("Punto '%s': falta la fuente del criterio (TODO).", p.id)

    return checklist
