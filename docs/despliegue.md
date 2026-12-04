# Guía paso a paso de despliegue — KIPHOM

Esta guía reúne los pasos de **Etapas 2, 3 y 4** para dejar el bot y el panel web en línea gratis, sin subir ningún secreto a GitHub.

> **Nota importante:** Render, Streamlit Community Cloud y UptimeRobot pueden actualizar su interfaz o reglas del plan gratuito. Si algún botón o campo aparece con otro nombre, verifícalo en la documentación oficial de cada plataforma antes de continuar.

---

## Paso 0 — Antes de subir a GitHub (obligatorio)

1. **Reemplaza la foto provisional** en `assets/examples/01_columna.png` por fotos propias del equipo (sin personas) antes de publicar el repositorio en GitHub.
2. **Verifica que tus claves no se suban** ejecutando en `KIPHOM/`:
   ```powershell
   git status -s
   ```
   Asegúrate de que `.env` **no** aparezca en la lista (debe seguir ignorado por `.gitignore`).

---

## Paso 1 — Subir el repositorio a GitHub

1. Entra a [github.com](https://github.com) y crea un repositorio nuevo (por ejemplo `kiphom`).
2. Conecta tu carpeta local con ese repositorio y sube los archivos:
   ```powershell
   git add .
   git commit -m "Configuracion inicial y archivos de despliegue"
   git branch -M main
   git remote add origin https://github.com/TU_USUARIO/kiphom.git
   git push -u origin main
   ```
3. **Invitar a AECODE:** en GitHub ve a **Settings → Collaborators** del repositorio e invita a la cuenta oficial que comparta la organización de ConstruThon.

---

## Paso 2 — Desplegar el bot en Render (plan gratuito)

El bot (`python main.py`) corre en modo *polling* y al mismo tiempo abre un servidor mínimo con la ruta `/health` para que Render sepa que está vivo.

1. Crea o abre tu cuenta gratuita en [render.com](https://render.com) conectada con tu GitHub.
2. Haz clic en **New + → Blueprint** (si usas `render.yaml`) o **New + → Web Service** seleccionando el repositorio `kiphom`.
   - Verifica en la documentación oficial de Render que los campos de `render.yaml` (`runtime: python`, `plan: free`, `healthCheckPath: /health`) coinciden con el formato vigente de Blueprints.
   - Si creas el *Web Service* manualmente sin Blueprint, usa estos valores:
     - **Build Command:** `pip install -r requirements.txt`
     - **Start Command:** `python main.py`
     - **Instance Type:** `Free`
     - **Health Check Path:** `/health`
3. **Cargar variables de entorno:** en la sección **Environment** de Render, agrega una por una las mismas claves de tu `.env` local (copiándolas con cuidado, sin espacios extra):
   - `TELEGRAM_BOT_TOKEN`
   - `USER_HASH_SALT` *(debe ser exactamente la misma que usa el equipo)*
   - `GEMINI_API_KEY`
   - `GEMINI_MODEL` *(la que probaste que funciona en tu entorno)*
   - `SUPABASE_URL`
   - `SUPABASE_SERVICE_KEY` *(la clave secreta `sb_secret_...`)*
   - `LOG_LEVEL` = `INFO`
   *(No hace falta definir `PORT`: Render lo asigna automáticamente).*
4. **¡Muy importante antes de probar!** Apaga el bot en tu PC (Ctrl+C en tu terminal local). Telegram **no permite** dos procesos haciendo *polling* con el mismo `TELEGRAM_BOT_TOKEN` al mismo tiempo; si lo dejas prendido en tu PC y en Render a la vez, habrá conflicto.
5. Cuando Render muestre **Live**, abre en tu navegador `https://TU-SERVICIO.onrender.com/health`. Debe responder `ok`.
6. Prueba escribir `/ejemplo` al bot en Telegram con tu laptop sin correr `main.py`.

---

## Paso 3 — Mantener despierto el bot con UptimeRobot

En el plan gratuito de Render, el servicio se suspende tras unos minutos sin tráfico HTTP entrante.

1. Crea una cuenta gratuita en [uptimerobot.com](https://uptimerobot.com) (o `cron-job.org`).
2. Crea un monitor nuevo:
   - **Monitor Type:** `HTTP(s)`
   - **URL:** `https://TU-SERVICIO.onrender.com/health`
   - **Monitoring Interval:** `5 minutes` (verifica en la documentación/panel de UptimeRobot cuál es el intervalo mínimo del plan gratuito actual).
3. Guarda el monitor. Con esto UptimeRobot visitará `/health` periódicamente para evitar que el bot se duerma.
4. **Prueba de aceptación:** deja pasar 30 minutos sin usar el bot y vuelve a escribirle en Telegram; debe responder en menos de 10 segundos.

---

## Paso 4 — Desplegar el panel municipal en Streamlit Community Cloud

1. Entra a [share.streamlit.io](https://share.streamlit.io) e inicia sesión con tu cuenta de GitHub.
2. Haz clic en **Create app** (o **Deploy an app**) y selecciona:
   - **Repository:** tu repo `kiphom`
   - **Branch:** `main`
   - **Main file path:** `panel/app.py`
   *(Streamlit Community Cloud instalará automáticamente `panel/requirements.txt` o `requirements.txt`; verifica en la documentación oficial de Streamlit Cloud la ruta/prioridad de `requirements.txt` si hubiera dudas).*
3. Antes o justo al desplegar, abre **Advanced settings → Secrets** y pega tus claves en formato TOML (con comillas):
   ```toml
   SUPABASE_URL = "https://tu-proyecto.supabase.co"
   SUPABASE_SERVICE_KEY = "sb_secret_..."
   GEMINI_API_KEY = "AIza..."
   GEMINI_MODEL = "gemini-3.5-flash-lite"
   ```
   *(Nota: `db/database.py` lee `st.secrets` directamente; si en Streamlit Cloud las variables de `st.secrets` no pasan a `os.environ` para Gemini, el panel usará automáticamente la plantilla de respaldo de `panel/alert_template.py` sin caerse).*
4. Abre la URL pública que genera Streamlit y comprueba:
   - Se ven los sectores en el mapa y las revisiones de prueba.
   - Al completar una revisión en el bot de Telegram, aparece sola en la pestaña **En vivo** en ~5 segundos (o al pulsar **Actualizar datos** para actualizar el mapa y la tabla).

---

## Plan B — Si Render falla el día del evento

Si por cualquier razón Render se cae, se queda sin horas gratuitas o tarda en responder durante la evaluación o el Demo Day:

1. **Detén o pausa el servicio en Render** (para evitar conflictos de *polling* con el mismo token de Telegram).
2. En una laptop conectada a internet estable y a la corriente, abre la carpeta `KIPHOM/` con el `.env` completo y ejecuta:
   ```powershell
   python main.py
   ```
3. Verifica en consola que aparezca `Bot running in polling mode` y prueba `/ejemplo` en Telegram.
4. Mantén esa ventana abierta hasta terminar el Demo Day (el panel en Streamlit Cloud seguirá funcionando conectado al mismo Supabase).
