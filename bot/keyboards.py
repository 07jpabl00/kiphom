"""All bot buttons and their callback data."""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

# Consent
CB_CONSENT_YES = "consent:yes"
CB_CONSENT_NO = "consent:no"
CONSENT_YES_PATTERN = r"^consent:yes$"
CONSENT_NO_PATTERN = r"^consent:no$"

# Review flow
CB_ELEMENT_COLUMN = "element:column"
ELEMENT_PATTERN = r"^element:column$"

CB_SECTOR_PREFIX = "sector:"
SECTOR_PATTERN = r"^sector:\d+$"
CB_SECTORS_RETRY = "sectors:retry"
SECTORS_RETRY_PATTERN = r"^sectors:retry$"

CB_ANALYZE = "photos:analyze"
ANALYZE_PATTERN = r"^photos:analyze$"

CB_ANALYSIS_RETRY = "analysis:retry"
CB_ANALYSIS_MANUAL = "analysis:manual"
ANALYSIS_RETRY_PATTERN = r"^analysis:retry$"
ANALYSIS_MANUAL_PATTERN = r"^analysis:manual$"

# Callback data carries the point id, so a button of an old question is ignored.
MANUAL_PATTERN = r"^manual:[a-z0-9_]+:(green|red|unknown)$"
SKIP_PATTERN = r"^skip:[a-z0-9_]+$"

# Result: one set of buttons per point
POINT_PATTERN = r"^pt:[a-z0-9_]+:(ok|fix|back|green|red)$"
CB_FINISH = "review:finish"
FINISH_PATTERN = r"^review:finish$"
CB_CONFIRM_ALL = "review:confirm_all"
CONFIRM_ALL_PATTERN = r"^review:confirm_all$"
CB_SAVE_RETRY = "save:retry"
SAVE_RETRY_PATTERN = r"^save:retry$"


def consent_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("✅ Acepto", callback_data=CB_CONSENT_YES),
                InlineKeyboardButton("❌ No acepto", callback_data=CB_CONSENT_NO),
            ]
        ]
    )


def element_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("🏗️ Columna", callback_data=CB_ELEMENT_COLUMN)]]
    )


def sectors_keyboard(sectors: list[dict]) -> InlineKeyboardMarkup:
    """One button per row; callback data carries only the sector id."""
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(s["name"], callback_data=f"{CB_SECTOR_PREFIX}{s['id']}")]
            for s in sectors
        ]
    )


def sectors_retry_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("🔄 Reintentar", callback_data=CB_SECTORS_RETRY)]]
    )


def analyze_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("✅ Analizar", callback_data=CB_ANALYZE)]]
    )


def analysis_error_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("🔄 Reintentar", callback_data=CB_ANALYSIS_RETRY)],
            [InlineKeyboardButton("✍️ Seguir en modo manual", callback_data=CB_ANALYSIS_MANUAL)],
        ]
    )


def manual_visual_keyboard(point_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("✅ Está bien", callback_data=f"manual:{point_id}:green"),
                InlineKeyboardButton("❌ Hay que corregir", callback_data=f"manual:{point_id}:red"),
            ],
            [InlineKeyboardButton("🤷 No sé", callback_data=f"manual:{point_id}:unknown")],
        ]
    )


def skip_measurement_keyboard(point_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("🤷 No puedo medir", callback_data=f"skip:{point_id}")]]
    )


def point_keyboard(point_id: str, mode: str) -> InlineKeyboardMarkup:
    """mode: "pending" (not reviewed), "choose" (correcting), "done" (reviewed)."""
    if mode == "choose":
        rows = [
            [
                InlineKeyboardButton("✅ Está bien", callback_data=f"pt:{point_id}:green"),
                InlineKeyboardButton("❌ Hay que corregir", callback_data=f"pt:{point_id}:red"),
            ],
            [InlineKeyboardButton("↩️ Volver", callback_data=f"pt:{point_id}:back")],
        ]
    elif mode == "done":
        rows = [[InlineKeyboardButton("✏️ Cambiar", callback_data=f"pt:{point_id}:fix")]]
    else:
        rows = [
            [
                InlineKeyboardButton("👍 De acuerdo", callback_data=f"pt:{point_id}:ok"),
                InlineKeyboardButton("✏️ No es así", callback_data=f"pt:{point_id}:fix"),
            ]
        ]
    return InlineKeyboardMarkup(rows)


def confirm_all_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("👍 Estoy de acuerdo con todos", callback_data=CB_CONFIRM_ALL)]]
    )


def finish_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("✅ Terminar revisión", callback_data=CB_FINISH)]]
    )


def save_retry_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("🔄 Reintentar", callback_data=CB_SAVE_RETRY)]]
    )
