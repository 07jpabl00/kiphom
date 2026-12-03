# KIPHOM — proyecto integrado (bot + motor/Gemini + Supabase + panel)

## Cómo se conectan las partes
```
Telegram ─► bot/handlers_review.py ─► bot/services.py ─┬─► engine/  (checklist + reglas: decide el semáforo)
                                                       ├─► vision/  (Gemini: solo describe las fotos)
                                                       └─► db/      (Supabase: sectores, revisiones, decisiones)
panel/app.py ─► db/ (lee revisiones) ─► panel/aggregation.py ─► vision.write_alert_text (redacta alertas)
```
`bot/services.py` es la única puerta del bot hacia el resto: los handlers nunca llaman directo a vision/, engine/ ni db/.

## Correr el bot
1. `pip install -r requirements.txt`
2. Copiar `.env.example` como `.env` y completar TODAS las variables (el bot no arranca si falta una y dice cuál).
3. Supabase: ejecutar `db/schema.sql` en el SQL Editor y cargar datos con `python scripts/seed_demo_data.py`.
4. `python -m pytest` → todo debe pasar (`test_database_live` sale *skipped* sin claves de Supabase).
5. `python main.py` → en Telegram: `/start`, `/nueva`, `/ejemplo`, `/cancelar`, `/ayuda`.

## Panel
`pip install -r panel/requirements.txt` y `streamlit run panel/app.py`.

## Herramientas de prueba (no son parte del bot)
- `python demo_motor.py` → semáforos con datos simulados, sin internet.
- `python probar_gemini.py foto.jpg` / `--modelos` / `--alerta` → prueba real con Gemini.

## Cambios hechos al integrar (3 dic 2026)
| # | Conflicto | Solución |
|---|---|---|
| 1 | El bot usaba una copia provisional de los contratos (`bot/models_stub.py`) | Eliminada; todo usa `core/models.py` |
| 2 | Modo simulado (`bot/fakes.py`, `USE_FAKES`, `FAKE_VISION_MODE`) con un checklist inventado y `USE_FAKES=true` por defecto | Eliminado; `bot/services.py` llama solo a las funciones reales |
| 3 | Al guardar, el bot leía las correcciones como diccionario (`change["from"]`); en el contrato real son objetos → error al guardar una revisión corregida | `change.from_` / `change.to` |
| 4 | `save_review()` guardaba `from_` en vez de `from` en `user_corrections` | `CorrectionEntry` serializa por alias (`core/models.py`) |
| 5 | En modo manual el motor decía "La foto no sirve… toma otra foto"; y en correcciones repetía "(antes: rojo)" que el bot ya muestra | Textos del motor ajustados (lo anterior sigue guardado en `user_corrections`) |
| 6 | `/ejemplo` se caía si un umbral del YAML estaba pendiente (`null`) | Ese punto queda sin medida de ejemplo (gris) |
| 7 | Datos semilla del panel con IDs distintos al checklist (`stirrup_spacing_mid`, `spacers`, faltaba `stirrups_tied`) | El seed lee IDs, nombres, fuentes y umbrales del YAML real; prueba que lo verifica |
| 8 | Sin clave de Gemini/Supabase el bot arrancaba y fallaba a mitad de una revisión | `config.py` las exige al arrancar, con mensaje claro |
| 9 | `/ejemplo` no tenía fotos | Foto PROVISIONAL en `assets/examples/` (reemplazar antes de GitHub, ver LEEME) |
| 10 | `panel/fakes.py` parecía un modo de prueba pero es la plantilla de respaldo de alertas | Renombrado a `panel/alert_template.py` |
| 11 | Dependencias repartidas | `requirements.txt` único para el bot; `pydantic>=2.11` también en el panel |
