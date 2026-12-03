"""All user-facing texts (Spanish). Plain text, no parse_mode."""

WELCOME = (
    "👷 ¡Hola! Soy KIPHOM, el asistente «Antes del Vaciado».\n\n"
    "Te ayudo a revisar el armado de acero de una columna ANTES de vaciar el concreto, "
    "que es el único momento en que los errores se corrigen fácil y barato.\n\n"
    "Qué hago:\n"
    "• Reviso tus fotos con un checklist de 6 a 8 puntos.\n"
    "• Te pido algunas medidas con la wincha.\n"
    "• Te doy un semáforo por punto, con la norma de donde sale cada criterio.\n\n"
    "Qué NO hago:\n"
    "• No certifico la obra ni reemplazo a un ingeniero.\n"
    "• La decisión de vaciar siempre es tuya."
)

CONSENT_REQUEST = (
    "🔒 Antes de empezar:\n\n"
    "Tus revisiones se guardan de forma anónima: sin tu nombre, sin tu teléfono y sin "
    "la ubicación exacta, solo el sector. Sirven para que la municipalidad sepa dónde "
    "enfocar capacitaciones e inspecciones.\n\n"
    "¿Aceptas?"
)

CONSENT_ACCEPTED = "✅ Gracias. Empecemos la revisión."

CONSENT_DECLINED = (
    "Entendido. Sin tu consentimiento no puedo hacer la revisión.\n\n"
    "Si cambias de opinión, escribe /start."
)

CONSENT_REQUIRED = "Primero necesito tu consentimiento. Escribe /start para empezar."

HELP = (
    "📖 Cómo usar KIPHOM\n\n"
    "📸 Cómo tomar las fotos:\n"
    "1. Un acercamiento a los estribos, con buena luz y sin movimiento.\n"
    "2. Una toma completa de la columna con la wincha visible a un lado.\n"
    "Puedes enviar de 1 a 3 fotos.\n\n"
    "🚦 Qué significa cada color:\n"
    "🟢 Verde: cumple.\n"
    "🟡 Amarillo: revisar (la IA no está segura).\n"
    "🔴 Rojo: no cumple. No vacíes todavía.\n"
    "⚪ Gris: no se puede determinar; toma otra foto.\n\n"
    "Cada punto muestra de dónde sale el criterio y si lo evaluó la IA, tú o una regla. "
    "Puedes corregir cualquier punto.\n\n"
    "Comandos:\n"
    "/start — empezar\n"
    "/nueva — nueva revisión\n"
    "/ejemplo — prueba el bot con fotos y medidas precargadas\n"
    "/cancelar — cancelar la revisión en curso\n"
    "/ayuda — esta guía\n\n"
    "Recuerda: la decisión es tuya; ante la duda, consulta a un ingeniero."
)

# --- Review flow -----------------------------------------------------------

ASK_ELEMENT = "¿Qué elemento vas a revisar?"

LOADING_SECTORS_ERROR = (
    "😕 No pude cargar la lista de sectores en este momento. Pulsa «Reintentar»."
)

ASK_SECTOR = (
    "📍 ¿En qué sector está la obra?\n"
    "Solo guardamos el sector, nunca la dirección ni la ubicación exacta."
)

SECTOR_CHOSEN = "Sector elegido: {sector}"

ASK_PHOTOS = (
    "📸 Ahora envíame de 1 a 3 fotos de la columna:\n\n"
    "1. Un acercamiento a los estribos (con buena luz, sin movimiento).\n"
    "2. Una toma completa de la columna con la wincha visible a un lado.\n\n"
    "Puedes enviarlas como foto o como archivo (el archivo conserva mejor la calidad)."
)

ASK_PHOTOS_AGAIN = (
    "📸 La foto no sirve para revisar: {reason}\n\n"
    "Envíame otra, por favor (intento {attempt} de {max_attempts}). "
    "Consejo: acércate más, busca buena luz y mantén el celular quieto."
)

PHOTO_RECEIVED = "📷 Recibí {count} de 3 fotos. Puedes enviar otra o pulsar «Analizar»."

PHOTO_TOO_BIG = "⚠️ Esa foto pesa más de 20 MB. Envíala como foto normal o reduce su tamaño."

PHOTO_LIMIT_REACHED = "Ya tengo 3 fotos, que es el máximo. Uso solo las 3 primeras."

NO_PHOTOS_YET = "Primero envía al menos una foto."

ONLY_PHOTOS_HERE = "Estoy esperando fotos de la columna. Envíame una foto o escribe /cancelar."

USE_BUTTONS = "Usa los botones del mensaje anterior, o escribe /cancelar."

ANALYZING = "🔍 Analizando las fotos… (puede tardar unos segundos)"

ALREADY_ANALYZING = "Ya estoy analizando, espera un momento."

ANALYSIS_ERROR = (
    "😕 No pude analizar las fotos en este momento.\n"
    "Puedes reintentar o seguir en modo manual (te pregunto cada punto)."
)

PHOTO_DOWNLOAD_ERROR = "😕 No pude descargar tus fotos de Telegram. Envíalas otra vez, por favor."

ANALYSIS_DONE = (
    "✅ Análisis de fotos listo: la IA revisó {n_visual} puntos visuales.\n"
    "Ahora te pediré algunas medidas con la wincha."
)

ANALYSIS_DONE_EXAMPLE = "✅ Análisis de fotos listo: la IA revisó {n_visual} puntos visuales."

MANUAL_MODE = "✍️ Seguiremos en modo manual: te preguntaré cada punto, sin análisis de fotos."

MANUAL_MODE_AFTER_BAD_PHOTOS = (
    "Las fotos no fueron suficientes después de varios intentos. No pasa nada.\n\n"
    + MANUAL_MODE
)

CHECKLIST_ERROR = (
    "😕 No pude cargar el checklist de revisión. Intenta de nuevo con /nueva en un momento."
)

# --- Manual visual questions (manual mode only) ------------------------------

ASK_MANUAL_VISUAL = (
    "👀 Punto {index} de {total}: {name}\n\n"
    "Qué revisar: {criterion}\n"
    "💡 Cómo debería verse: {tip}\n\n"
    "Mira la columna y responde: ¿cumple?"
)

MANUAL_ANSWER_LABELS = {
    "green": "Cumple",
    "red": "No cumple",
    "unknown": "No sé",
}

MANUAL_ANSWERED = "{name}: {answer}"

# --- Measurements ------------------------------------------------------------

ASK_MEASUREMENT = (
    "📏 Medida {index} de {total}: {name}\n\n"
    "{question}\n"
    "💡 {tip}\n\n"
    "Escribe solo el número en {unit}, por ejemplo 12 o 12,5."
)

INVALID_NUMBER = (
    "No entendí la medida. Escribe solo el número en {unit}, por ejemplo 12 o 12,5.\n"
    "Si no puedes medir, pulsa «No puedo medir»."
)

OUT_OF_RANGE = (
    "⚠️ Esa medida no parece real para este punto: debe ser mayor que 0 y como máximo "
    "100 cm. Revisa la wincha y escríbela de nuevo."
)

MEASUREMENT_SAVED = "✔️ {name}: {value} {unit}"

MEASUREMENT_SKIPPED = "⚪ {name}: no se pudo medir. Quedará como «no se puede determinar»."

ONLY_NUMBERS_HERE = "Estoy esperando una medida. Escribe el número o pulsa «No puedo medir»."

# --- Result (stage 4) ----------------------------------------------------------

LIGHT_EMOJI = {"green": "🟢", "yellow": "🟡", "red": "🔴", "gray": "⚪"}

OVERALL_LABELS = {
    "green": "🟢 CUMPLE",
    "yellow": "🟡 REVISAR",
    "red": "🔴 NO CUMPLE",
}

ORIGIN_LABELS = {
    "ai": "IA (análisis de la foto)",
    "user": "Tú",
    "rule": "Regla (tu medida comparada con el criterio)",
}

RESULT_INTRO = (
    "🚦 Resultado por punto. Revisa cada uno: pulsa «Confirmo» si estás de acuerdo "
    "o «Corregir» si no."
)

POINT_RESULT = (
    "{emoji} {name}\n"
    "{detail}\n"
    "📚 Fuente: {source}\n"
    "🔎 Origen: {origin}"
)

POINT_CORRECTED_FROM = " (antes: {emoji})"
POINT_CONFIRMED = "\n✅ Revisado por ti"
POINT_CHOOSE = "\n✏️ ¿Cómo está este punto en realidad?"

OVERALL_RESULT = "Resultado global: {label}\n\n{recommendation}"
PENDING_POINTS = "\n\n👉 Te faltan {n} puntos por confirmar o corregir."
PENDING_ONE_POINT = "\n\n👉 Te falta 1 punto por confirmar o corregir."
ALL_REVIEWED = "\n\n✅ Ya revisaste todos los puntos. Pulsa «Terminar revisión»."
NOT_FINISHED_YET = "Primero confirma o corrige todos los puntos."

SAVING = "💾 Guardando tu revisión de forma anónima…"

REVIEW_SAVED = (
    "💾 Revisión guardada de forma anónima (solo el sector, sin tu nombre ni teléfono).\n\n"
    "Recuerda: la decisión es tuya; ante la duda, consulta a un ingeniero.\n\n"
    "Escribe /nueva para otra revisión."
)

EXAMPLE_SAVED = (
    "🧪 Revisión de ejemplo guardada. Queda marcada como ejemplo, así que no cuenta "
    "en las estadísticas de la municipalidad.\n\n"
    "Recuerda: la decisión es tuya; ante la duda, consulta a un ingeniero.\n\n"
    "Escribe /nueva para revisar una columna real o /ejemplo para repetir el ejemplo."
)

SAVE_ERROR = (
    "😕 No pude guardar tu revisión en este momento. Tu resultado sigue arriba. "
    "Pulsa «Reintentar» para intentarlo de nuevo."
)

EVALUATION_ERROR = (
    "😕 No pude calcular el resultado en este momento. Intenta de nuevo con /nueva."
)

# --- /ejemplo ------------------------------------------------------------------

EXAMPLE_NEEDS_CONSENT = (
    "🧪 El ejemplo usa fotos y medidas precargadas, y guarda una revisión anónima marcada "
    "como ejemplo.\n\n" + CONSENT_REQUEST
)

EXAMPLE_INTRO = (
    "🧪 Modo ejemplo: revisaremos una columna en «{sector}» con fotos y medidas precargadas.\n"
    "Al final tú confirmas o corriges cada punto, igual que en una revisión real."
)

EXAMPLE_SECTORS_ERROR = "😕 No pude cargar los sectores en este momento. Intenta /ejemplo de nuevo en un momento."

EXAMPLE_PHOTOS_CAPTION = "📸 Estas son las fotos de ejemplo que se van a analizar."

EXAMPLE_NO_PHOTOS = (
    "😕 No encontré las fotos de ejemplo. Avísale al equipo (carpeta assets/examples) "
    "o usa /nueva con tus propias fotos."
)

EXAMPLE_MEASUREMENTS = "📏 Medidas de ejemplo (como si las hubieras tomado con la wincha):"
EXAMPLE_MEASUREMENT_LINE = "• {name}: {value} {unit}"

CANCELLED = "Revisión cancelada. Escribe /nueva cuando quieras empezar otra."

NOTHING_TO_CANCEL = "No hay ninguna revisión en curso. Escribe /nueva para empezar una."

STALE_BUTTON = "Este botón ya no está activo."

GENERIC_ERROR = (
    "😕 Algo salió mal de nuestro lado. Intenta de nuevo en un momento o escribe /start."
)
