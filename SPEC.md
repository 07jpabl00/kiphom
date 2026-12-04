ESPECIFICACIÓN TÉCNICA — KIPHOM
Uso: guardar en el repositorio como SPEC.md. Es la base técnica común: cada prompt individual pide a la IA leer este archivo. Se basa en el prompt de Nico, adaptado a KIPHOM. Si se cambia algo de aquí, se avisa al grupo.

====================================================================
1. PRINCIPIOS NO NEGOCIABLES
====================================================================
1. El resultado de cada punto (semáforo) lo calcula código determinista propio (engine/). NUNCA lo decide la IA.
2. Gemini solo:
   a) describe lo que se ve en las fotos, punto por punto, con su confianza, y marca lo no determinable;
   b) redacta en lenguaje claro las alertas del panel, usando solo los datos que le entrega el código.
   No puede cambiar umbrales, semáforos ni recomendaciones.
3. Trazabilidad: cada resultado guarda su origen (IA, usuario o regla), la fuente del criterio y la versión del checklist.
4. Los umbrales y las fuentes se leen de config/checklist_column.yaml. No se inventan valores: si falta uno, va un TODO explícito.
5. Solo datos de prueba o públicos. No se guardan nombres, teléfonos ni coordenadas exactas. El id de Telegram se guarda como hash.
6. Ningún secreto en el código: .env con .env.example, y .env en .gitignore.
7. Cada decisión relevante (corregir un punto, validar o descartar una alerta) queda registrada en decision_log.

====================================================================
2. STACK
====================================================================
- Python 3.12+.
- python-telegram-bot v20+ (asíncrono, modo polling).
- SDK google-genai con clave de Google AI Studio. El nombre del modelo va en la variable de entorno GEMINI_MODEL (un modelo Flash con visión del nivel gratuito; consultar la documentación vigente). Temperatura baja. Salida en JSON validada con pydantic.
- supabase (cliente oficial de Python).
- pydantic, PyYAML, python-dotenv, pytest y logging estándar.
- Panel: streamlit, folium y streamlit-folium.
- Servidor de salud para Render: aiohttp, con un endpoint GET /health que responde "ok" en el mismo proceso del bot.
- Convención: código y nombres en inglés; mensajes al usuario en español.

====================================================================
3. ESTRUCTURA DEL REPOSITORIO Y DUEÑOS
====================================================================
kiphom/
  main.py                      (Nico) arranca el bot en polling y el /health
  config.py                    (Nico) lee variables de entorno
  bot/                         (Nico)
    handlers_start.py            /start, /ayuda, consentimiento
    handlers_review.py           flujo de revisión: elemento, sector, fotos, mediciones, resultado
    handlers_example.py          /ejemplo
    keyboards.py                 botones
    messages.py                  textos en español
  core/                        (Gaby, se acuerda entre todos)
    models.py                    contratos pydantic compartidos (sección 4)
  vision/                      (Gaby)
    gemini_client.py             analyze_photos(), write_alert_text()
    prompts.py                   prompts para Gemini
  engine/                      (Gaby)
    checklist.py                 load_checklist()
    rules.py                     evaluate()
  config/                      (Gaby)
    checklist_column.yaml        puntos, umbrales y fuentes
  db/                          (Juan M)
    schema.sql                   creación de tablas
    database.py                  save_review(), get_sectors(), etc.
  panel/                       (Juan M)
    app.py                       app de Streamlit
    aggregation.py               build_sector_summary(), detect_alerts()
  scripts/                     (Juan M)
    seed_demo_data.py            sectores y unas 30 revisiones de prueba
  assets/examples/             (Juan D) fotos de ejemplo para /ejemplo
  docs/                        (Juan D) guías internas, ej. antigravity.md
  tests/                       (cada dueño escribe las pruebas de su parte; Gaby incluye eval_vision.py)
  README.md                    (Juan D)
  requirements.txt             (Gaby integra)
  .env.example                 (Juan D)
  render.yaml                  (Juan D)

====================================================================
4. CONTRATOS COMPARTIDOS (core/models.py)
====================================================================
Se acuerdan el miércoles y luego no se cambian sin avisar. Mientras otra parte no esté lista, cada quien trabaja con datos simulados que respeten estos contratos.

ChecklistPoint
  id: str                     ej. "stirrup_hooks"
  name: str                   texto para el usuario, ej. "Ganchos de estribos a 135°"
  kind: "visual" | "measurement"
  visual_criterion: str | None    qué debe observar la IA (solo visual)
  question: str | None            pregunta al usuario (solo measurement)
  threshold: {operator: "<=" | ">=", value: float, unit: str} | None
  source: str                 norma y artículo, o guía y página
  reference_tip: str          cómo debería verse

Checklist
  element: "column"
  version: str                ej. "column-v1"
  confidence_min: float       confianza mínima para aceptar lo que dice la IA (ej. 0.7)
  points: list[ChecklistPoint]

VisionFinding                 (lo que devuelve Gemini por cada punto visual)
  point_id: str
  status: "complies" | "fails" | "undeterminable"
  confidence: float (0 a 1)
  observation: str            qué vio, en una frase

VisionResult
  photo_ok: bool              False si la foto es borrosa o no muestra el elemento
  reason: str | None
  findings: list[VisionFinding]

Measurement
  point_id: str
  value: float
  unit: str

PointVerdict
  point_id: str
  name: str
  light: "green" | "yellow" | "red" | "gray"
  origin: "ai" | "user" | "rule"
  detail: str                 explicación corta para el usuario
  source: str

ReviewResult
  checklist_version: str
  verdicts: list[PointVerdict]
  overall: "green" | "yellow" | "red"
  recommendation: str

ReviewRecord                  (lo que se guarda en Supabase)
  user_hash: str
  sector_id: int
  element: "column"
  is_example: bool
  checklist_version: str
  ai_raw: dict                el VisionResult original
  user_corrections: dict      {point_id: {"from": light, "to": light}}
  measurements: list[Measurement]
  result: ReviewResult

====================================================================
5. FUNCIONES ENTRE MÓDULOS (firmas acordadas)
====================================================================
Gaby:
  load_checklist(element: str = "column") -> Checklist
  async analyze_photos(photos: list[bytes], checklist: Checklist) -> VisionResult
  evaluate(vision: VisionResult, measurements: list[Measurement], checklist: Checklist, corrections: dict[str, str] | None = None) -> ReviewResult
  async write_alert_text(summary: dict) -> str

Juan M:
  get_sectors() -> list[dict]          [{id, name}] para los botones del bot
  save_review(record: ReviewRecord) -> str     devuelve el id
  log_decision(actor: str, action: str, entity: str, entity_id: str, payload: dict) -> None
  (panel) build_sector_summary() / detect_alerts()  — internas del panel

Nico: no expone funciones a los demás; usa las anteriores.

====================================================================
6. REGLAS DE EVALUACIÓN (engine/rules.py)
====================================================================
Por punto:
- Visual:
  - "complies" con confianza >= confidence_min → green.
  - "fails" con confianza >= confidence_min → red.
  - Confianza menor que confidence_min → yellow ("revisar: la IA no está segura").
  - "undeterminable" → gray ("no se puede determinar; toma otra foto").
  - Si photo_ok es False → todos los visuales en gray.
- Measurement: se compara value con threshold → green si cumple, red si no.
- Corrección del usuario: si el usuario cambia un punto, el valor final es el del usuario, con origin = "user". Se conserva el original en user_corrections.

Global:
- Algún red → overall red. Recomendación: "No vacíes todavía. Corrige los puntos en rojo y consulta a un ingeniero."
- Sin red pero con algún yellow o gray → overall yellow. Recomendación: "Revisa los puntos marcados antes de vaciar."
- Todo green → overall green. Recomendación: "Los puntos revisados cumplen. La decisión de vaciar es tuya; esta revisión no reemplaza a un profesional."

====================================================================
7. FORMATO DEL CHECKLIST (config/checklist_column.yaml)
====================================================================
element: column
version: column-v1
confidence_min: 0.7
points:
  - id: stirrup_hooks
    name: Ganchos de estribos a 135°
    kind: visual
    visual_criterion: "Los estribos cierran con ganchos doblados a 135° hacia el interior del núcleo"
    source: "TODO: norma y artículo"
    reference_tip: "Los extremos del estribo se doblan hacia adentro, no quedan en ángulo recto"
  - id: stirrup_spacing_end
    name: Separación de estribos cerca de los extremos
    kind: measurement
    question: "Mide con la wincha la distancia entre estribos cerca del extremo de la columna (en cm)"
    threshold: {operator: "<=", value: TODO, unit: cm}
    source: "TODO: norma y artículo"
    reference_tip: "Cerca de los nudos los estribos van más juntos"
  # ... de 6 a 8 puntos en total. Gaby los completa con fuentes reales.

====================================================================
8. BASE DE DATOS (db/schema.sql)
====================================================================
sectors(id serial pk, name text, center_lat float, center_lon float)
  Sectores ficticios de un distrito de prueba. Las coordenadas son del centro del sector, nunca de una vivienda.
reviews(id uuid pk, created_at timestamptz default now(), user_hash text, sector_id int fk, element text, is_example bool, checklist_version text, overall text, verdicts jsonb, ai_raw jsonb, user_corrections jsonb, measurements jsonb)
alerts(id uuid pk, created_at timestamptz, sector_id int fk, point_id text, n_reviews int, n_failed int, text text, status text default 'pending' check (status in ('pending','validated','dismissed')), decided_at timestamptz)
decision_log(id uuid pk, created_at timestamptz, actor text, action text, entity text, entity_id text, payload jsonb)

Seguridad: la clave service_role solo va en el servidor (bot y panel), en variables de entorno. Se activa RLS sin políticas públicas, así que solo el servidor accede.

====================================================================
9. ROBUSTEZ
====================================================================
- try/except en toda llamada a Gemini y a Supabase, con mensajes claros al usuario.
- Gemini: si el JSON es inválido, reintenta una vez. Si hay error 429 (límite), espera y reintenta hasta 2 veces. Si aun así falla, el bot pasa a modo manual y pregunta todos los puntos al usuario.
- Fotos: aceptar de 1 a 3 por revisión, máximo 20 MB cada una. Manejar álbumes.
- Mensajes de más de 4096 caracteres se parten.
- Logging con niveles, sin datos personales.
- El bot atiende a varios usuarios a la vez (estado por usuario en context.user_data).

====================================================================
10. CRITERIOS DE ACEPTACIÓN DEL PRODUCTO
====================================================================
- Cambiar un umbral en el YAML cambia el resultado sin tocar código.
- Ningún semáforo depende solo de la IA: siempre pasa por engine/rules.py.
- Cada punto muestra al usuario su fuente y su origen (IA, usuario o regla).
- /ejemplo completa el flujo entero sin necesidad de fotos propias.
- Una revisión hecha en el bot aparece en el panel en menos de 1 minuto.
- El panel genera al menos una alerta con los datos de prueba, y el técnico puede validarla o descartarla (queda en decision_log).
- Corre con: pip install -r requirements.txt y python main.py (bot) / streamlit run panel/app.py (panel).
- Pruebas con pytest para engine/rules.py que cubren todos los casos de la sección 6.
