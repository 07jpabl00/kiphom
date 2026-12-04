# KIPHOM — Asistente preventivo "Antes del Vaciado"

KIPHOM ayuda a prevenir errores estructurales ocultos en la autoconstrucción revisando el armado de acero de columnas **antes de vaciar el concreto**. Combina un bot de Telegram (que evalúa fotos con visión por IA y preguntas guiadas de medición mediante un motor determinista basado en normas peruanas) con un panel municipal web que agrupa revisiones anónimas por sector para orientar inspecciones y capacitaciones. Fortalece el criterio humano sin reemplazar la evaluación de un ingeniero civil.

---

## 1. Problema y a quién sirve

En Perú y Latinoamérica gran parte de las viviendas se autoconstruyen sin supervisión profesional (`[PENDIENTE: cifra oficial de autoconstrucción con fuente]`). Los errores más críticos ante un sismo ocurren en el armado de acero —ganchos de estribos mal cerrados, falta de amarres, barras desalineadas, ausencia de separadores, estribos muy separados o poco recubrimiento— y solo pueden detectarse y corregirse a bajo costo **antes** de vaciar el concreto. Al mismo tiempo, las municipalidades carecen de visibilidad sobre en qué sectores se repiten estas fallas para focalizar inspecciones preventivas o capacitaciones.

- **Usuario principal (maestro de obra o familia que construye):** recibe una revisión guiada, gratuita y verificable en Telegram antes de vaciar.
- **Usuario secundario (técnico de gestión del riesgo municipal):** visualiza en un panel web los sectores con mayor incidencia de fallas y valida o descarta alertas tempranas, sin acceder a nombres, teléfonos ni coordenadas de viviendas.

---

## 2. Cómo probarlo en 2 minutos

### Bot de Telegram ("Antes del Vaciado")
- **Enlace al bot:** `[PENDIENTE: enlace de Telegram, ej. https://t.me/tu_bot]`
1. Abre el bot en Telegram y presiona **Iniciar** (`/start`).
2. Acepta el consentimiento breve (datos anonimizados).
3. Escribe `/ejemplo` para probar el flujo completo de principio a fin usando fotos y medidas precargadas, sin necesidad de estar en una obra.
4. En los resultados verás el semáforo por punto, **🛠️ Qué hacer** cuando hay algo por corregir/revisar y botones simples (**👍 De acuerdo**, **✏️ No es así**, o **👍 Estoy de acuerdo con todos**).
5. *(Opcional)* Usa `/nueva` para enviar tus propias fotos (1 a 3 fotos) e ingresar medidas reales con wincha. Otros comandos: `/ayuda`, `/cancelar`.

### Panel municipal (web)
- **Enlace al panel:** `[PENDIENTE: enlace de Streamlit Community Cloud]`
1. En **Mapa**, haz clic en los círculos de cada sector para ver cantidad de revisiones, porcentaje en rojo y punto con más fallas (puedes ampliar el mapa a pantalla completa).
2. En **En vivo**, observa el feed en tiempo real: se actualiza solo cada **5 segundos** sin recargar la página y marca con `🔔 NUEVA` cualquier revisión recién guardada desde el bot (incluyendo `/ejemplo`).
3. En **Revisiones**, filtra por sector o resultado y marca **"Incluir revisiones de /ejemplo"** si quieres ver tus pruebas en la tabla histórica.

---

## 3. Cómo funciona

```text
Foto(s) + sector en Telegram
       │
       ▼
Gemini (visión) ──► Describe solo lo observable por punto + confianza
       │            (si falla o hay límite de cuota, pasa a modo manual)
       ▼
Medidas con wincha (usuario) + Motor determinista (engine/rules.py + checklist YAML)
       │
       ▼
Semáforo por punto (verde / amarillo / rojo / gris) + cómo corregirlo + norma
       │
       ▼
Confirmación o corrección del usuario ──► Supabase (anonimizado: user_hash + sector)
       │
       ▼
Panel municipal (Streamlit + Folium) ──► Mapa por sector + feed En vivo cada 5 s
```

---

## 4. Dónde se usa la IA y qué decide el código

La arquitectura separa estrictamente la descripción visual (IA) de la evaluación normativa y la visualización de datos (código determinista + usuario):

| Etapa | Responsable | Qué hace exactamente |
|---|---|---|
| Observación de fotos | **IA — Gemini (`vision/gemini_client.py`)** | Evalúa cada punto visual del checklist devolviendo `complies`, `fails` o `undeterminable`, su confianza (`0` a `1`) y una observación corta. **No** fija umbrales ni decide semáforos. |
| Umbrales y semáforo por punto | **Código (`engine/rules.py` + `config/checklist_column.yaml`)** | Compara la confianza visual contra `confidence_min` (`0.7`) y las mediciones del usuario contra los umbrales del YAML. |
| Semáforo global y guía de corrección | **Código (`engine/rules.py` + `checklist_column.yaml`)** | Si hay algún punto rojo → global **rojo** (*"Todavía no eches el concreto..."*); si hay amarillo/gris sin rojo → **amarillo**; si todo cumple → **verde**. Muestra `how_to_fix` solo donde hace falta corregir o revisar. |
| Confirmación y corrección | **Persona (usuario del bot)** | Confirma todos o corrige punto por punto antes de guardar; las correcciones quedan trazadas en `user_corrections` y `decision_log`. |
| Mapa y feed en tiempo real | **Código (`panel/app.py`, `panel/aggregation.py`, `panel/display.py`)** | Agrega revisiones por sector para el mapa y actualiza el feed **En vivo** cada 5 segundos sin intervención de IA, manteniendo los datos anonimizados. *(El módulo `panel/aggregation.py` + `vision/gemini_client.py` también incluye detección y redacción de alertas con respaldo en plantilla).* |

---

## 5. Fuentes del checklist (`config/checklist_column.yaml`)

Alcance del MVP: **columnas de confinamiento de vivienda de albañilería confinada** (`version: column-v1`). *(Nota del archivo de configuración: pendiente validación formal por un ingeniero civil).*

| ID | Punto | Tipo | Criterio / Umbral | Fuente normativa citada |
|---|---|---|---|---|
| `stirrup_hooks` | Ganchos de los estribos (anillos) doblados hacia adentro | Visual (IA) | Doblados a 135° hacia el interior | Norma E.070 Albañilería (2006), Art. 11.4 y 27.3 a.3 |
| `stirrups_tied` | Estribos (anillos) amarrados con alambre | Visual (IA) | Amarrados con alambre, sin desplazamiento | Norma E.060 Concreto Armado (2009), Art. 7.5.1 |
| `bar_alignment` | Fierros verticales rectos y parejos | Visual (IA) | Longitudinales rectas y estribos horizontales | Norma E.060 Concreto Armado (2009), Art. 7.5.1 y 7.5.2 |
| `cover_spacers` | Dados que separan el fierro de la madera | Visual (IA) | Dados o separadores entre acero y encofrado | Norma E.070 Albañilería (2006), Art. 11.10 |
| `stirrup_spacing_end` | Distancia entre estribos cerca de los extremos | Medición | `<= 10 cm` (primeros 45 cm) | Norma E.070 Albañilería (2006), Art. 27.3 a.3 y 27.4 e |
| `stirrup_spacing_center` | Distancia entre estribos en el centro | Medición | `<= 25 cm` | Norma E.070 Albañilería (2006), Art. 27.3 a.3 y 27.4 e |
| `concrete_cover` | Espacio entre el fierro y la madera (recubrimiento) | Medición | `>= 2 cm` (3 cm en muros caravista) | Norma E.070 Albañilería (2006), Art. 11.10 |

Ampliar KIPHOM a otros elementos (vigas, losas, muros) o a normas de otro país requiere editar/agregar un archivo YAML sin reentrenar modelos de IA.

---

## 6. Costo, viabilidad y límites

- **MVP a costo cero:** opera con planes gratuitos de Telegram Bot API, Google AI Studio (Gemini Flash), Supabase, Render (Web Service + ping de UptimeRobot a `/health`) y Streamlit Community Cloud.
- **Costo estimado de piloto:** centavos por revisión al pasar a un plan pago de API de Gemini según volumen de uso, manteniendo infraestructura ligera y desacoplada (el proveedor de IA está aislado en `vision/gemini_client.py`).
- **Límites conocidos:**
  - El MVP cubre únicamente columnas de confinamiento y **no sustituye** el criterio ni la firma de un profesional de ingeniería civil.
  - La observación visual depende de iluminación, enfoque y encuadre (1 a 3 fotos de hasta 20 MB); las medidas con wincha dependen del dato ingresado por el usuario.
  - Bajo el nivel gratuito de Gemini existen límites de tasa/cuota (mitigados con reintentos ante error 429, cambio automático a modo manual en el bot y plantilla de respaldo en el panel).
  - Los datos precargados del panel corresponden a sectores ficticios de prueba (`scripts/seed_demo_data.py`), sin nombres, teléfonos ni coordenadas exactas (`user_hash` con sal secreta).

---

## 7. Stack, IA y librerías utilizadas

- **Lenguaje:** Python 3.12+
- **Bot de Telegram y salud HTTP:** `python-telegram-bot` (v20+, modo *polling*), `aiohttp` (`GET /health`)
- **IA, contratos y reglas:** `google-genai` (Gemini Flash con visión para observación y redacción de alertas), `pydantic` (esquemas tipados en `core/models.py`), `PyYAML`
- **Base de datos:** Supabase (`supabase` cliente oficial de Python, PostgreSQL con RLS habilitado y acceso solo vía `service_role`)
- **Panel web:** `streamlit`, `folium`, `streamlit-folium`, `pandas`
- **Pruebas y utilidades:** `pytest`, `python-dotenv`
- **Herramientas de desarrollo y despliegue:** Antigravity (asistente de desarrollo en el repositorio), Claude Pro (planificación y revisión; no forma parte del sistema en ejecución), GitHub, Render, UptimeRobot y Streamlit Community Cloud.

---

## 8. Cómo ejecutarlo localmente

1. Clona el repositorio y entra a la carpeta raíz del proyecto (`KIPHOM/`):
   ```bash
   pip install -r requirements.txt
   pip install -r panel/requirements.txt
   ```
2. Copia `.env.example` como `.env` y completa todas las variables requeridas (`TELEGRAM_BOT_TOKEN`, `USER_HASH_SALT`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`).
3. En **Supabase → SQL Editor**, ejecuta [`db/schema.sql`](db/schema.sql) y luego carga los 6 sectores y 30 revisiones de prueba:
   ```bash
   python scripts/seed_demo_data.py
   ```
4. Verifica la suite de pruebas (`test_database_live` se omite si no hay conexión/claves configuradas):
   ```bash
   python -m pytest
   ```
5. Inicia el bot (terminal 1) y el panel web (terminal 2):
   ```bash
   python main.py
   streamlit run panel/app.py
   ```

*(Herramientas adicionales de verificación en la raíz: `python demo_motor.py` para probar el motor sin internet y `python probar_gemini.py --modelos` para listar modelos disponibles en Gemini).*

---

## 9. Equipo

- **Nico:** Bot de Telegram y punto de entrada (`main.py`, `config.py`, `bot/`)
- **Gaby:** Visión con Gemini, motor determinista de reglas, contratos e integración (`core/`, `vision/`, `engine/`, `config/`, `requirements.txt`)
- **Juan M:** Base de datos en Supabase, datos de prueba y panel municipal (`db/`, `panel/`, `scripts/`)
- **Juan D:** Configuración de Antigravity, despliegue en la nube, documentación y entrega (`render.yaml`, `.env.example`, `.gitignore`, `assets/examples/`, `docs/`, `README.md`)
