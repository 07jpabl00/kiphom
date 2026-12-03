"""Prueba REAL con Gemini (gasta cuota gratuita). Uso, dentro de la carpeta kiphom:

    python probar_gemini.py foto1.jpg [foto2.jpg] [foto3.jpg]
    python probar_gemini.py --modelos          (lista los modelos disponibles con tu clave)
    python probar_gemini.py --alerta           (prueba la redacción de una alerta)
"""
import asyncio
import os
import sys

from core.models import Measurement
from engine.checklist import load_checklist
from engine.rules import evaluate
from vision import gemini_client as gc

EMOJI = {"green": "🟢", "yellow": "🟡", "red": "🔴", "gray": "⚪"}


def listar_modelos():
    client = gc._get_client()
    for m in client.models.list():
        if "flash" in m.name:
            print(m.name)


async def probar_fotos(rutas):
    checklist = load_checklist("column")
    fotos = [open(r, "rb").read() for r in rutas]
    print(f"Modelo: {gc._model_name()} | Enviando {len(fotos)} foto(s) a Gemini...\n")

    vision = await gc.analyze_photos(fotos, checklist)
    print(f"photo_ok = {vision.photo_ok}  {('motivo: ' + vision.reason) if vision.reason else ''}\n")
    print("--- Lo que dice Gemini (crudo) ---")
    for f in vision.findings:
        print(f"{f.point_id}: {f.status} (confianza {f.confidence:.0%}) - {f.observation}")

    # Medidas de ejemplo para completar la revisión
    medidas = [Measurement(point_id="stirrup_spacing_end", value=10, unit="cm"),
               Measurement(point_id="stirrup_spacing_center", value=20, unit="cm"),
               Measurement(point_id="concrete_cover", value=2.5, unit="cm")]
    r = evaluate(vision, medidas, checklist)
    print("\n--- Semáforo final (decidido por engine/rules.py) ---")
    for v in r.verdicts:
        print(f"{EMOJI[v.light]} {v.name} [{v.origin}] - {v.detail}")
    print(f"\nGLOBAL: {EMOJI[r.overall]} {r.recommendation}")


async def probar_alerta():
    resumen = {"sector_name": "Sector 4", "point_name": "Separación de estribos cerca de los extremos",
               "n_reviews": 10, "n_failed": 7}
    print(await gc.write_alert_text(resumen))


if __name__ == "__main__":
    if not os.getenv("GEMINI_API_KEY"):
        sys.exit("Falta GEMINI_API_KEY. Revisa que el archivo .env esté en la carpeta kiphom.")
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    try:
        if args[0] == "--modelos":
            listar_modelos()
        elif args[0] == "--alerta":
            asyncio.run(probar_alerta())
        else:
            asyncio.run(probar_fotos(args))
    except gc.VisionUnavailable as e:
        print(f"Gemini no disponible -> el bot pasaría a modo manual. Detalle: {e}")
        print("Detalle técnico en el log de arriba. Si dice NotFound, prueba otro modelo (--modelos).")
