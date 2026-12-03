"""Prompts para Gemini. Solo texto: aquí no hay lógica de decisión."""

from __future__ import annotations

import json

from core.models import Checklist

VISION_SYSTEM = """Eres un asistente que DESCRIBE fotos del armado de acero de columnas \
de concreto antes del vaciado, en viviendas autoconstruidas de albañilería confinada.

Reglas estrictas:
1. Evalúa SOLO lo que se ve con claridad en las fotos. No supongas nada que no se vea.
2. Si un punto no se ve con claridad (ángulo, distancia, sombra, tapado), su status es \
"undeterminable".
3. NO midas distancias ni estimes centímetros. Las medidas las toma el usuario con wincha.
4. NO des recomendaciones ni opiniones sobre si vaciar o no. Solo describe.
5. "confidence" es tu seguridad entre 0 y 1 sobre el status que diste.
6. "observation" es UNA frase corta en español sobre lo que viste para ese punto.
7. photo_ok = false si las fotos están borrosas, muy oscuras, o no muestran el armado de \
acero de una columna (por ejemplo: una persona, un paisaje, una columna ya vaciada). \
En ese caso explica el motivo en "reason" y deja "findings" vacío.
8. Devuelve un finding por cada punto de la lista, usando exactamente su point_id."""


def build_vision_prompt(checklist: Checklist) -> str:
    lines = ["Evalúa estos puntos en las fotos adjuntas:\n"]
    for p in checklist.visual_points:
        lines.append(f'- point_id: "{p.id}"\n  criterio: {p.visual_criterion}\n'
                     f"  referencia: {p.reference_tip}")
    lines.append('\nstatus posibles: "complies" (cumple), "fails" (no cumple), '
                 '"undeterminable" (no se ve claro).')
    return "\n".join(lines)


ALERT_SYSTEM = """Redactas alertas cortas para un técnico de gestión del riesgo de una \
municipalidad peruana. Reglas estrictas:
1. Escribe 2 o 3 frases en español claro.
2. Usa SOLO los nombres y números que aparecen en el resumen. NO calcules porcentajes, \
NO redondees, NO agregues ningún número nuevo.
3. Termina con una recomendación: inspección preventiva, capacitación, o ambas.
4. No menciones nombres de personas ni direcciones."""


def build_alert_prompt(summary: dict) -> str:
    return "Resumen de datos:\n" + json.dumps(summary, ensure_ascii=False, indent=2)
