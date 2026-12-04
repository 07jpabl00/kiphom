"""All user-facing texts (Spanish). Plain text, no parse_mode."""

WELCOME = (
    " ¡Hola! Soy KIPHOM.\n\n"
    "Reviso los elementos de tu contrucción , cuando todavía es fácil "
    "y barato corregir. Me mandas fotos, y a partir del elemento a evaluar "
    "se pueden pedir ciertas medidas, según lo que me mandes puedo decirte "
    "si está bien, qué falta y cómo arreglarlo. Toma unos 5 minutos.\n\n"
    "Ten en cuenta que yo no reemplazo a un ingeniero, simplemente sirvo de guía."
    "La ayuda de un profesional siempre será al final tu mejor herramienta."
)

CONSENT_REQUEST = (
    "Antes de empezar:\n\n"
    "Tu revisión es anónima: no guardamos tu nombre, tu teléfono ni tu dirección, "
    "solo el sector de la obra.\n\n"
    "Con los resultados de muchas obras sabemos en qué zonas hay más problemas, para "
    "llevar capacitaciones y asesoría a donde más se necesitan.\n\n"
    "¿Aceptas?"
)

CONSENT_ACCEPTED = (
    "✅ Gracias. Empecemos la revisión.\n"
    "Si en algún momento tienes dudas, escribe /ayuda."
)

CONSENT_DECLINED = (
    "Entendido. Sin tu consentimiento no puedo hacer la revisión.\n\n"
    "Si cambias de opinión, escribe /start."
)

CONSENT_REQUIRED = "Primero necesito tu consentimiento. Escribe /start para empezar."

HELP = (
    "📖 Cómo usar KIPHOM\n\n"
    "🔤 Palabras que uso:\n"
    "• Estribos: los anillos de fierro que abrazan a los fierros verticales.\n"
    "• Encofrado: la madera que da forma a la columna.\n"
    "• Dados: cubitos de concreto que separan el fierro de la madera.\n"
    "• Recubrimiento: el espacio que debe quedar entre el fierro y la madera.\n"
    "• Vaciar: echar el concreto.\n\n"
    "📸 Cómo tomar las fotos:\n"
    "1. Un acercamiento a los estribos, con buena luz y sin movimiento.\n"
    "2. Una toma completa de la columna con la wincha visible a un lado.\n"
    "Puedes enviar de 1 a 3 fotos.\n\n"
    "🚦 Qué significa cada color:\n"
    "🟢 Está bien.\n"
    "🟡 Revísalo tú: con la foto no estoy seguro.\n"
    "🔴 Hay que corregir antes de echar el concreto. Te digo cómo.\n"
    "⚪ No pude verlo: manda otra foto o mídelo.\n\n"
    "En cada punto te digo qué norma lo pide y cómo lo revisé (con tu foto o con tu "
    "medida). Si ves que me equivoqué, puedes cambiarlo.\n\n"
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
    "Envíalas como foto normal. Si tienes buena señal, también puedes mandarlas como "
    "archivo, que conserva mejor la calidad.\n\n"
    "¿Dudas? Escribe /ayuda."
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
    "Mira la columna y responde: ¿está bien?"
)

MANUAL_ANSWER_LABELS = {
    "green": "Está bien",
    "red": "Hay que corregir",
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
    "green": "🟢 TODO BIEN",
    "yellow": "🟡 HAY PUNTOS POR REVISAR",
    "red": "🔴 HAY PUNTOS POR CORREGIR",
}

ORIGIN_LABELS = {
    "ai": "con tu foto (la revisó la inteligencia artificial)",
    "user": "lo decidiste tú",
    "rule": "con tu medida",
}

RESULT_INTRO = (
    "🚦 Esto encontré, punto por punto. En cada uno pulsa «De acuerdo» o, si ves que "
    "me equivoqué, «No es así». Si estás de acuerdo con todos, usa el botón del final.\n\n"
    "¿No entiendes un color o una palabra? Escribe /ayuda."
)

LIGHT_WORDS = {
    "green": "Está bien",
    "yellow": "Revísalo tú",
    "red": "Hay que corregir",
    "gray": "No pude verlo",
}

POINT_RESULT = (
    "{emoji} {word}\n"
    "{name}\n\n"
    "{detail}"
)
POINT_SOURCE = "\n\n📚 Lo pide: {source}"
POINT_HOW_TO_FIX = "\n\n🛠️ Qué hacer: {fix}"

POINT_CORRECTED_FROM = " (antes: {emoji})"
POINT_CONFIRMED = "\n✅ Revisado por ti"
POINT_CHOOSE = "\n✏️ ¿Cómo está en realidad este punto?"

OVERALL_RESULT = "Resultado final: {label}\n\n{recommendation}"
ALL_CONFIRMED = "Listo: confirmaste todos los puntos que faltaban."
PENDING_POINTS = (
    "\n\n👉 Te faltan {n} puntos: en cada uno pulsa «De acuerdo» o «No es así»."
)
PENDING_ONE_POINT = "\n\n👉 Te falta 1 punto: pulsa «De acuerdo» o «No es así»."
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
