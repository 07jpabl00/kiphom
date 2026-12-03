"""Demo rápida del motor de reglas: simula una revisión y muestra los semáforos.
Uso (dentro de la carpeta kiphom):  python demo_motor.py
Cambia los números de MEDIDAS o los estados de la IA y vuelve a correrlo.
"""
from core.models import Measurement, VisionFinding, VisionResult
from engine.checklist import load_checklist
from engine.rules import evaluate

# --- Lo que "diría" Gemini de la foto (simulado) ---
IA = {
    "stirrup_hooks": ("complies", 0.92),   # complies / fails / undeterminable
    "stirrups_tied": ("complies", 0.85),
    "bar_alignment": ("complies", 0.55),   # confianza baja -> amarillo
    "cover_spacers": ("fails", 0.88),
}

# --- Lo que mide el usuario con la wincha (en cm) ---
MEDIDAS = {
    "stirrup_spacing_end": 12,     # límite: <= 10  -> rojo
    "stirrup_spacing_center": 20,  # límite: <= 25  -> verde
    "concrete_cover": 2.5,         # límite: >= 2   -> verde
}

EMOJI = {"green": "🟢", "yellow": "🟡", "red": "🔴", "gray": "⚪"}

checklist = load_checklist("column")
vision = VisionResult(photo_ok=True, findings=[
    VisionFinding(point_id=pid, status=st, confidence=conf, observation="(simulado)")
    for pid, (st, conf) in IA.items()
])
medidas = [Measurement(point_id=pid, value=v, unit="cm") for pid, v in MEDIDAS.items()]

resultado = evaluate(vision, medidas, checklist)

for v in resultado.verdicts:
    print(f"{EMOJI[v.light]} {v.name}  [origen: {v.origin}]")
    print(f"   {v.detail}")
    print(f"   Fuente: {v.source}\n")
print(f"RESULTADO GLOBAL: {EMOJI[resultado.overall]} {resultado.overall.upper()}")
print(resultado.recommendation)
