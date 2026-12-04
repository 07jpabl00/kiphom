# Reglas del proyecto KIPHOM (Antigravity)

Antes de responder o modificar cualquier archivo en este repositorio, **lee siempre `CONTEXTO.md` y `SPEC.md`** (son la fuente única de verdad).

## Reglas obligatorias para cualquier agente IA

1. **Leer contratos y configuración:** consulta `SPEC.md`, `CONTRATOS.md` y `config/checklist_column.yaml` antes de proponer cambios.
2. **Confirmar antes de editar:** antes de escribir o modificar código, resume qué archivo(s) vas a tocar, qué harás y por qué, y espera confirmación del usuario.
3. **Respetar las carpetas por integrante:** modifica únicamente los archivos del integrante que está trabajando contigo.
   - **Nico:** `main.py`, `config.py`, `bot/`
   - **Gaby:** `core/`, `vision/`, `engine/`, `config/`, `requirements.txt` (si se requiere cambiar `core/`, avisar y esperar aprobación de Gaby)
   - **Juan M:** `db/`, `panel/`, `scripts/`
   - **Juan D:** `render.yaml`, `.env.example`, `.gitignore`, `assets/examples/`, `docs/`, `README.md`, `GEMINI.md`, material del pitch
   - **Pruebas (`tests/`):** cada dueño escribe o actualiza solo las pruebas de su módulo.
4. **No inventar fuera de la especificación:** si falta algo (validaciones, manejo de errores, cambios de diseño), propónlo con justificación y espera aprobación. Si algo es ambiguo, pregunta.
5. **Seguridad y privacidad:**
   - Nunca pongas claves, tokens ni contraseñas en el código ni en commits; todo va en `.env` (local) o variables/secrets de plataforma.
   - No leas ni imprimas valores reales de `.env` ni `.streamlit/secrets.toml`.
   - No guardes nombres, teléfonos ni coordenadas exactas de viviendas.
6. **Principios técnicos clave:**
   - El semáforo (`green`, `yellow`, `red`, `gray`) siempre lo calcula código determinista en `engine/rules.py`; la IA nunca decide umbrales ni resultados finales.
   - Toda salida al usuario muestra la fuente de la norma y su origen (`ai`, `user`, `rule`).
   - En cada cambio indica qué se implementó, por qué y cómo probarlo (pasos y resultado esperado).
