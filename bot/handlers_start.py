"""/start, /ayuda, consent decline and the global error handler.

Accepting the consent starts the review, so that button is handled in
handlers_review.py (entry point of the conversation).

State lives in context.user_data, which python-telegram-bot keeps per user,
so two people using the bot at once never share data.
Logs never include Telegram ids, names or message contents.
"""

import logging

from telegram import Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

from bot import keyboards, messages

logger = logging.getLogger(__name__)

CONSENT_KEY = "consent_given"


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    # /start always begins from scratch for this user.
    album_task = context.user_data.get("album_task")
    if album_task:
        album_task.cancel()
    context.user_data.clear()
    await update.effective_message.reply_text(messages.WELCOME)
    await update.effective_message.reply_text(
        messages.CONSENT_REQUEST, reply_markup=keyboards.consent_keyboard()
    )
    logger.info("start: consent requested")


async def consent_declined(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    context.user_data[CONSENT_KEY] = False
    await query.edit_message_text(messages.CONSENT_DECLINED)
    logger.info("consent: declined")


async def help_command(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(messages.HELP)


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    # Full trace goes to the log only; the user gets a clear message, no trace.
    logger.error("Unhandled error", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(messages.GENERIC_ERROR)
        except Exception:  # noqa: BLE001 - never let the error handler crash
            logger.warning("Could not send error message to user")


def register_start_handlers(application: Application) -> None:
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("ayuda", help_command))
    application.add_handler(
        CallbackQueryHandler(consent_declined, pattern=keyboards.CONSENT_NO_PATTERN)
    )
    application.add_error_handler(error_handler)
