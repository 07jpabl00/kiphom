# Guía rápida de Antigravity para el equipo KIPHOM (10 minutos)

Esta guía resume cómo abrir KIPHOM en Antigravity, cómo funcionan las reglas compartidas del proyecto y cómo trabajar por etapas sin pisar archivos de otros compañeros.

---

## 1. Cómo abrir el proyecto correctamente

1. Abre **Antigravity**.
2. Usa **File → Open Folder** y selecciona la carpeta que contiene `main.py`, `CONTEXTO.md` y `SPEC.md` (en el repositorio clonado, la raíz del proyecto; evita abrir una carpeta contenedora externa si descargaste el proyecto comprimido).
3. Verifica en el explorador lateral que ves `main.py`, `config.py`, `bot/`, `core/`, `engine/`, `vision/`, `db/`, `panel/` y `GEMINI.md`.

---

## 2. Reglas automáticas del proyecto (`GEMINI.md`)

En la raíz del repositorio está [GEMINI.md](../GEMINI.md). Antigravity lo carga automáticamente para cualquier conversación dentro de este proyecto y obliga al agente a:

- Leer `CONTEXTO.md` y `SPEC.md` antes de trabajar.
- Resumir su plan y **esperar tu confirmación** antes de editar código.
- Respetar las carpetas de cada dueño:
  - **Nico:** `main.py`, `config.py`, `bot/`
  - **Gaby:** `core/`, `vision/`, `engine/`, `config/`, `requirements.txt`
  - **Juan M:** `db/`, `panel/`, `scripts/`
  - **Juan D:** `render.yaml`, `.env.example`, `.gitignore`, `assets/examples/`, `docs/`, `README.md`, `GEMINI.md`
- No leer ni exponer secretos de `.env` ni guardar datos personales.

---

## 3. Cómo trabajar en cada sesión (flujo recomendado)

1. Crea o cámbiate a tu propia rama de Git antes de empezar (`git checkout -b tu-nombre/tarea`). No trabajes directo sobre `main`.
2. En tu primer mensaje en Antigravity, **indica quién eres y qué etapa vas a hacer**, por ejemplo:
   > "Soy Nico. Lee `CONTEXTO.md`, `SPEC.md` y `GEMINI.md`. Vamos a revisar el handler de `/ejemplo` en `bot/`."
3. Revisa el plan que propone el agente antes de aprobar cambios.
4. Después de cada cambio, ejecuta las pruebas indicadas (`python -m pytest`) y verifica que todo pase antes de hacer `commit`.
5. Avisa al equipo cuando vayas a integrar cambios hacia `main` (o si necesitas algún ajuste en `core/models.py`, coordínalo primero con Gaby).

---

## 4. Plan, modelo y límites de uso

- **Plan utilizado:** gratuito de Antigravity.
- **Modelo usado en la configuración del equipo:** `Gemini 4 Hydrogen (High)`.
- **Límites de uso / cuota:** Antigravity aplica cuotas según el plan gratuito vigente. Antes de sesiones intensivas (especialmente el sábado del evento), revisa el estado de cuota/límites directamente en la configuración de tu cuenta en Antigravity o en su documentación oficial para evitar quedarte sin capacidad a mitad de una tarea.

---

## 5. Buenas prácticas rápidas

- Nunca pegues tokens o claves reales en el chat ni los subas a archivos distintos a `.env` (que está ignorado en `.gitignore`).
- Si vas a probar cambios con Gemini o Supabase en tu PC, copia `.env.example` a `.env` y completa tus credenciales locales antes de ejecutar `python main.py` o `streamlit run panel/app.py`.
