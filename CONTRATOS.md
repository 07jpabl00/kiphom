# Contratos de KIPHOM — para la socialización (Gaby)

Archivo: `core/models.py`. Son los "moldes" de datos que todos usamos para pasarnos información.
Implementa SPEC.md sección 4 tal cual, más estas decisiones que el SPEC no definía:

## Decisiones tomadas
1. **Umbral pendiente:** en el YAML, un umbral sin dato se deja vacío (`value: null`). Ese punto sale siempre en **gris** y `load_checklist` muestra un aviso.
2. **Falta un dato** (Gemini no evaluó un punto visual, o el usuario no dio una medida) → **gris**, origen `rule`, detalle "no se recibió dato".
3. **"undeterminable"** siempre da **gris**, aunque la confianza sea baja.
4. **Origen de cada punto:** visual → `ai`; medición → `rule`; corregido por el usuario → `user`.
5. **Unidades:** la medida debe venir en la unidad del umbral (cm). El bot de Nico pide y valida la unidad; el motor no convierte unidades.
6. **Correcciones:** `evaluate()` recibe `{"stirrup_hooks": "green"}`. Para guardar, el bot arma `{"stirrup_hooks": {"from": "yellow", "to": "green"}}` en `ReviewRecord.user_corrections`.
7. `overall` nunca es gris (solo green / yellow / red).
8. Los modelos son **inmutables**: no se modifican, se crea uno nuevo.

## Qué usa cada uno
| Quién | Modelos que usa |
|---|---|
| Nico (bot) | `Checklist`, `Measurement`, `VisionResult`, `ReviewResult`, `ReviewRecord` |
| Juan M (db/panel) | `ReviewRecord` (usar `record.to_db_dict()` para insertar en Supabase), `ReviewResult` |
| Gaby (engine/vision) | todos |

## Ejemplo rápido (para datos simulados)
```python
from core.models import *

vision = VisionResult(photo_ok=True, findings=[
    VisionFinding(point_id="stirrup_hooks", status="complies", confidence=0.9,
                  observation="Ganchos doblados hacia adentro"),
])
meds = [Measurement(point_id="stirrup_spacing_end", value=12, unit="cm")]
```

## Cómo probar
```
pip install -r requirements.txt
python -m pytest tests/test_models.py
```
Resultado esperado: `11 passed`.
