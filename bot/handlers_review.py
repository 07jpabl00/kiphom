"""Review flow: element -> sector -> photos -> analysis -> questions -> result -> save.

Also /ejemplo: the same flow with preloaded photos and measurements (is_example=True).

Implemented as a ConversationHandler. Per-user state lives in
context.user_data, so several users can review at the same time.
The bot never decides a light here: it only collects inputs and calls
analyze_photos(); the verdicts come from engine/rules.py in stage 4.
"""

import asyncio
import logging
import warnings

from telegram import InputMediaPhoto, Update
from telegram.error import BadRequest
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)
from telegram.warnings import PTBUserWarning

from bot import example_data, keyboards, messages, services
from core.models import Measurement, ReviewRecord, VisionResult
from bot.validation import INVALID, format_value, parse_measurement
from bot.handlers_start import CONSENT_KEY, start

logger = logging.getLogger(__name__)

# Conversation states
ELEMENT, SECTOR, PHOTOS, ANALYSIS_ERROR, MANUAL_VISUAL, MEASUREMENT, RESULT, SAVE_ERROR = range(8)

MAX_PHOTOS = 3
MAX_PHOTO_BYTES = 20 * 1024 * 1024  # SPEC: 20 MB per photo (also Telegram's download limit)
MAX_BAD_PHOTO_RETRIES = 2  # after this many "photo not usable", go to manual mode
ALBUM_WAIT_SECONDS = 1.5  # photos of one album arrive as separate messages

# user_data keys of the review in progress (consent is kept separately)
REVIEW_KEYS = (
    "element", "sector_id", "sector_name", "sectors", "photos", "bad_photo_count",
    "checklist", "vision", "manual_mode", "busy", "album_task",
    "visual_queue", "measure_queue", "measurements", "skipped_measurements", "manual_answers",
    "corrections", "baseline_lights", "result", "reviewed", "point_msgs", "overall_msg",
    "user_corrections", "is_example", "example_photos", "record",
)
PENDING_EXAMPLE_KEY = "pending_example"
TELEGRAM_MAX_CHARS = 4096


# --------------------------------------------------------------------------- helpers
def _reset_review(user_data: dict) -> None:
    task = user_data.get("album_task")
    if task:
        task.cancel()
    for key in REVIEW_KEYS:
        user_data.pop(key, None)


async def _send(update: Update, text: str, reply_markup=None):
    """Send text, split in parts if longer than Telegram's limit. Returns the last message."""
    parts = [text[i:i + TELEGRAM_MAX_CHARS] for i in range(0, len(text), TELEGRAM_MAX_CHARS)] or [""]
    message = None
    for i, part in enumerate(parts):
        markup = reply_markup if i == len(parts) - 1 else None
        message = await update.effective_chat.send_message(part, reply_markup=markup)
    return message


async def _remove_buttons(update: Update) -> None:
    """Remove the buttons of the pressed message so it can't be pressed twice."""
    try:
        await update.callback_query.edit_message_reply_markup(reply_markup=None)
    except BadRequest:
        pass  # message too old or already without buttons


async def _ask_element(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    _reset_review(context.user_data)
    await _send(update, messages.ASK_ELEMENT, keyboards.element_keyboard())
    return ELEMENT


async def _ask_sector(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        sectors = await services.get_sectors()
        if not sectors:
            raise ValueError("empty sector list")
    except Exception as exc:  # noqa: BLE001 - Supabase down, no keys, etc.
        logger.error("Could not load sectors: %s", type(exc).__name__)
        await _send(update, messages.LOADING_SECTORS_ERROR, keyboards.sectors_retry_keyboard())
        return SECTOR

    context.user_data["sectors"] = {int(s["id"]): s["name"] for s in sectors}
    await _send(update, messages.ASK_SECTOR, keyboards.sectors_keyboard(sectors))
    return SECTOR


async def _ask_photos(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["photos"] = []
    await _send(update, messages.ASK_PHOTOS)
    return PHOTOS


# --------------------------------------------------------------------------- entry points
async def consent_accepted(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    context.user_data[CONSENT_KEY] = True
    await query.edit_message_text(messages.CONSENT_ACCEPTED)
    logger.info("consent: accepted")
    if context.user_data.pop(PENDING_EXAMPLE_KEY, False):
        return await _start_example(update, context)
    return await _ask_element(update, context)


async def new_review(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not context.user_data.get(CONSENT_KEY):
        await _send(update, messages.CONSENT_REQUIRED)
        return ConversationHandler.END
    logger.info("review: new")
    return await _ask_element(update, context)


# --------------------------------------------------------------------------- element & sector
async def element_chosen(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.callback_query.answer()
    await _remove_buttons(update)
    context.user_data["element"] = "column"
    return await _ask_sector(update, context)


async def sectors_retry(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.callback_query.answer()
    await _remove_buttons(update)
    return await _ask_sector(update, context)


async def sector_chosen(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    sector_id = int(query.data.removeprefix(keyboards.CB_SECTOR_PREFIX))
    sectors = context.user_data.get("sectors") or {}
    if sector_id not in sectors:
        await query.answer(messages.STALE_BUTTON)
        return SECTOR

    await query.answer()
    context.user_data["sector_id"] = sector_id
    context.user_data["sector_name"] = sectors[sector_id]
    # Replace the buttons with the choice, so the chat shows what was picked.
    await query.edit_message_text(messages.SECTOR_CHOSEN.format(sector=sectors[sector_id]))
    logger.info("review: sector %s chosen", sector_id)
    return await _ask_photos(update, context)


# --------------------------------------------------------------------------- photos
async def _announce_after_album(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Runs a moment after the last photo of an album, so we answer once."""
    try:
        await asyncio.sleep(ALBUM_WAIT_SECONDS)
        count = len(context.user_data.get("photos", []))
        await _send(update, messages.PHOTO_RECEIVED.format(count=count), keyboards.analyze_keyboard())
    except asyncio.CancelledError:
        pass
    except Exception as exc:  # noqa: BLE001
        logger.warning("Album announcement failed: %s", type(exc).__name__)


async def photo_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    message = update.effective_message
    photos: list[str] = context.user_data.setdefault("photos", [])

    if context.user_data.get("busy") or len(photos) >= MAX_PHOTOS:
        await message.reply_text(messages.PHOTO_LIMIT_REACHED)
        return PHOTOS

    # Photo sent as photo (several sizes: take the largest) or as a file.
    media = message.photo[-1] if message.photo else message.document
    if media.file_size and media.file_size > MAX_PHOTO_BYTES:
        await message.reply_text(messages.PHOTO_TOO_BIG)
        return PHOTOS

    # Store only the Telegram file id; bytes are downloaded at analysis time.
    photos.append(media.file_id)

    previous_task = context.user_data.pop("album_task", None)
    if previous_task:
        previous_task.cancel()

    if len(photos) >= MAX_PHOTOS:
        return await _run_analysis(update, context)

    if message.media_group_id:
        context.user_data["album_task"] = asyncio.create_task(
            _announce_after_album(update, context)
        )
    else:
        await message.reply_text(
            messages.PHOTO_RECEIVED.format(count=len(photos)),
            reply_markup=keyboards.analyze_keyboard(),
        )
    return PHOTOS


async def analyze_pressed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if context.user_data.get("busy"):
        await query.answer(messages.ALREADY_ANALYZING)
        return PHOTOS
    if not context.user_data.get("photos"):
        await query.answer(messages.NO_PHOTOS_YET, show_alert=True)
        return PHOTOS
    await query.answer()
    await _remove_buttons(update)
    return await _run_analysis(update, context)


async def text_instead_of_photo(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.effective_message.reply_text(messages.ONLY_PHOTOS_HERE)
    return PHOTOS


# --------------------------------------------------------------------------- analysis
async def _download_photos(context: ContextTypes.DEFAULT_TYPE, file_ids: list[str]) -> list[bytes]:
    result = []
    for file_id in file_ids:
        telegram_file = await context.bot.get_file(file_id)
        result.append(bytes(await telegram_file.download_as_bytearray()))
    return result


async def _go_manual(update: Update, context: ContextTypes.DEFAULT_TYPE, text: str) -> int:
    context.user_data["manual_mode"] = True
    context.user_data["vision"] = None
    logger.info("review: manual mode")
    await _send(update, text)
    return await _start_questions(update, context)


async def _run_analysis(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["busy"] = True
    try:
        await _send(update, messages.ANALYZING)

        try:
            photo_bytes = context.user_data.get("example_photos")
            if photo_bytes is None:
                photo_bytes = await _download_photos(context, context.user_data["photos"])
        except Exception as exc:  # noqa: BLE001
            logger.error("Photo download failed: %s", type(exc).__name__)
            await _send(update, messages.PHOTO_DOWNLOAD_ERROR)
            return await _ask_photos(update, context)

        try:
            checklist = services.load_checklist(context.user_data.get("element", "column"))
            context.user_data["checklist"] = checklist
            vision = await services.analyze_photos(photo_bytes, checklist)
        except Exception as exc:  # noqa: BLE001 - Gemini down, 429, invalid JSON...
            logger.error("Photo analysis failed: %s", type(exc).__name__)
            await _send(update, messages.ANALYSIS_ERROR, keyboards.analysis_error_keyboard())
            return ANALYSIS_ERROR

        logger.info("analysis: photo_ok=%s, findings=%s", vision.photo_ok, len(vision.findings))

        if not vision.photo_ok:
            bad_count = context.user_data.get("bad_photo_count", 0) + 1
            context.user_data["bad_photo_count"] = bad_count
            # The example can't ask for new photos: go straight to manual mode.
            if bad_count > MAX_BAD_PHOTO_RETRIES or context.user_data.get("is_example"):
                return await _go_manual(update, context, messages.MANUAL_MODE_AFTER_BAD_PHOTOS)
            context.user_data["photos"] = []
            await _send(
                update,
                messages.ASK_PHOTOS_AGAIN.format(
                    reason=vision.reason or "no se ve bien la columna.",
                    attempt=bad_count,
                    max_attempts=MAX_BAD_PHOTO_RETRIES,
                ),
            )
            return PHOTOS

        context.user_data["vision"] = vision
        context.user_data["manual_mode"] = False
        n_visual = sum(1 for p in checklist.points if p.kind == "visual")
        done_text = (
            messages.ANALYSIS_DONE_EXAMPLE if context.user_data.get("is_example") else messages.ANALYSIS_DONE
        )
        await _send(update, done_text.format(n_visual=n_visual))
        return await _start_questions(update, context)
    finally:
        context.user_data["busy"] = False


async def analysis_retry(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.callback_query.answer()
    await _remove_buttons(update)
    return await _run_analysis(update, context)


async def analysis_manual(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.callback_query.answer()
    await _remove_buttons(update)
    return await _go_manual(update, context, messages.MANUAL_MODE)


# --------------------------------------------------------------------------- questions (stage 3)
def _point(context: ContextTypes.DEFAULT_TYPE, point_id: str):
    return next(p for p in context.user_data["checklist"].points if p.id == point_id)


async def _start_questions(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Manual mode: visual points first (asked to the user), then measurements."""
    checklist = context.user_data.get("checklist")
    if checklist is None:
        try:
            checklist = services.load_checklist(context.user_data.get("element", "column"))
            context.user_data["checklist"] = checklist
        except Exception as exc:  # noqa: BLE001 - YAML missing or invalid
            logger.error("Could not load checklist: %s", type(exc).__name__)
            await _send(update, messages.CHECKLIST_ERROR)
            return ConversationHandler.END

    manual = context.user_data.get("manual_mode", False)
    context.user_data["visual_queue"] = (
        [p.id for p in checklist.points if p.kind == "visual"] if manual else []
    )
    context.user_data["measure_queue"] = [p.id for p in checklist.points if p.kind == "measurement"]
    context.user_data["measurements"] = []
    context.user_data["skipped_measurements"] = []
    context.user_data["manual_answers"] = {}
    if context.user_data.get("is_example"):
        await _fill_example_measurements(update, context, checklist)
    return await _next_question(update, context)


def _position(context: ContextTypes.DEFAULT_TYPE, kind: str, queue_key: str) -> tuple[int, int]:
    total = sum(1 for p in context.user_data["checklist"].points if p.kind == kind)
    return total - len(context.user_data[queue_key]) + 1, total


async def _next_question(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if context.user_data["visual_queue"]:
        point = _point(context, context.user_data["visual_queue"][0])
        index, total = _position(context, "visual", "visual_queue")
        await _send(
            update,
            messages.ASK_MANUAL_VISUAL.format(
                index=index, total=total, name=point.name,
                criterion=point.visual_criterion or "", tip=point.reference_tip,
            ),
            keyboards.manual_visual_keyboard(point.id),
        )
        return MANUAL_VISUAL

    if context.user_data["measure_queue"]:
        point = _point(context, context.user_data["measure_queue"][0])
        index, total = _position(context, "measurement", "measure_queue")
        await _send(
            update,
            messages.ASK_MEASUREMENT.format(
                index=index, total=total, name=point.name, question=point.question or "",
                tip=point.reference_tip, unit=point.threshold.unit if point.threshold else "cm",
            ),
            keyboards.skip_measurement_keyboard(point.id),
        )
        return MEASUREMENT

    return await _show_summary(update, context)


async def manual_answer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    _, point_id, answer = query.data.split(":")
    queue = context.user_data.get("visual_queue") or []
    if not queue or queue[0] != point_id:
        await query.answer(messages.STALE_BUTTON)
        return MANUAL_VISUAL

    await query.answer()
    point = _point(context, point_id)
    # "No sé" is not stored: the point stays gray (photo_ok=False in manual mode).
    if answer in ("green", "red"):
        context.user_data["manual_answers"][point_id] = answer
    queue.pop(0)
    await query.edit_message_text(
        messages.MANUAL_ANSWERED.format(name=point.name, answer=messages.MANUAL_ANSWER_LABELS[answer])
    )
    return await _next_question(update, context)


async def measurement_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    message = update.effective_message
    point = _point(context, context.user_data["measure_queue"][0])
    unit = point.threshold.unit if point.threshold else "cm"

    value, error = parse_measurement(message.text, unit)
    if error == INVALID:
        await message.reply_text(messages.INVALID_NUMBER.format(unit=unit))
        return MEASUREMENT
    if error:
        await message.reply_text(messages.OUT_OF_RANGE)
        return MEASUREMENT

    context.user_data["measurements"].append(Measurement(point_id=point.id, value=value, unit=unit))
    context.user_data["measure_queue"].pop(0)
    await message.reply_text(
        messages.MEASUREMENT_SAVED.format(name=point.name, value=format_value(value), unit=unit)
    )
    return await _next_question(update, context)


async def measurement_skipped(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    point_id = query.data.removeprefix("skip:")
    queue = context.user_data.get("measure_queue") or []
    if not queue or queue[0] != point_id:
        await query.answer(messages.STALE_BUTTON)
        return MEASUREMENT

    await query.answer()
    await _remove_buttons(update)
    point = _point(context, point_id)
    # Not added to measurements: the engine must mark it gray (agree with Gaby).
    context.user_data["skipped_measurements"].append(point_id)
    queue.pop(0)
    await _send(update, messages.MEASUREMENT_SKIPPED.format(name=point.name))
    return await _next_question(update, context)


async def numbers_expected(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.effective_message.reply_text(messages.ONLY_NUMBERS_HERE)
    return MEASUREMENT


async def _show_summary(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """End of the questions: evaluate with the engine and show the result."""
    logger.info(
        "questions done: %s measured, %s skipped, %s manual answers",
        len(context.user_data["measurements"]), len(context.user_data["skipped_measurements"]),
        len(context.user_data["manual_answers"]),
    )
    return await _evaluate_and_show(update, context)


# --------------------------------------------------------------------------- result (stage 4)
def _vision_for_engine(context: ContextTypes.DEFAULT_TYPE):
    """Manual mode has no AI result: tell the engine the photo was not usable."""
    vision = context.user_data.get("vision")
    if vision is None:
        vision = VisionResult(photo_ok=False, reason="Modo manual: sin análisis de fotos.", findings=[])
    return vision


def _evaluate(context: ContextTypes.DEFAULT_TYPE, corrections: dict | None):
    return services.evaluate(
        _vision_for_engine(context),
        context.user_data["measurements"],
        context.user_data["checklist"],
        corrections,
    )


def _user_corrections(context: ContextTypes.DEFAULT_TYPE) -> dict:
    """{point_id: {"from": light, "to": light}} as ReviewRecord expects."""
    baseline = context.user_data["baseline_lights"]
    return {
        pid: {"from": baseline[pid], "to": light}
        for pid, light in context.user_data["corrections"].items()
    }


def _short_source(source: str) -> str:
    """"Norma E.070 ..., Art. 27.3 a.3: long explanation" -> the part before ":"."""
    return source.split(":", 1)[0].strip() or source


def _point_text(context: ContextTypes.DEFAULT_TYPE, point_id: str, choosing: bool = False) -> str:
    verdict = next(v for v in context.user_data["result"].verdicts if v.point_id == point_id)
    origin = messages.ORIGIN_LABELS.get(verdict.origin, verdict.origin)
    if verdict.origin == "user":
        before = context.user_data["baseline_lights"][point_id]
        origin += messages.POINT_CORRECTED_FROM.format(emoji=messages.LIGHT_EMOJI[before])
    text = messages.POINT_RESULT.format(
        emoji=messages.LIGHT_EMOJI[verdict.light], word=messages.LIGHT_WORDS[verdict.light],
        name=verdict.name, detail=verdict.detail,
    )
    # Plain-language fix from the checklist, only where something must be fixed.
    checklist = context.user_data.get("checklist")
    point = checklist.get_point(point_id) if checklist is not None else None
    if verdict.light in ("red", "yellow") and point is not None and point.how_to_fix:
        text += messages.POINT_HOW_TO_FIX.format(fix=point.how_to_fix)
    # Traceability kept, but short: the norm and article, not the whole quote.
    text += messages.POINT_SOURCE.format(source=_short_source(verdict.source), origin=origin)
    if choosing:
        text += messages.POINT_CHOOSE
    elif point_id in context.user_data["reviewed"]:
        text += messages.POINT_CONFIRMED
    return text


def _overall_text_and_keyboard(context: ContextTypes.DEFAULT_TYPE):
    result = context.user_data["result"]
    text = messages.OVERALL_RESULT.format(
        label=messages.OVERALL_LABELS[result.overall], recommendation=result.recommendation
    )
    pending = len(result.verdicts) - len(context.user_data["reviewed"])
    if pending > 0:
        pending_text = (
            messages.PENDING_ONE_POINT if pending == 1 else messages.PENDING_POINTS.format(n=pending)
        )
        return text + pending_text, keyboards.confirm_all_keyboard()
    return text + messages.ALL_REVIEWED, keyboards.finish_keyboard()


async def _refresh_overall(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text, markup = _overall_text_and_keyboard(context)
    try:
        await context.bot.edit_message_text(
            text, chat_id=update.effective_chat.id,
            message_id=context.user_data["overall_msg"], reply_markup=markup,
        )
    except BadRequest:
        pass  # same text as before


async def _evaluate_and_show(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    # Manual answers are the user's own decisions: they enter as corrections
    # and those points count as already reviewed.
    corrections = dict(context.user_data.get("manual_answers") or {})
    try:
        baseline = _evaluate(context, None)
        result = _evaluate(context, corrections)
    except Exception as exc:  # noqa: BLE001 - engine or checklist failure
        logger.error("Evaluation failed: %s", type(exc).__name__)
        await _send(update, messages.EVALUATION_ERROR)
        return ConversationHandler.END

    context.user_data["baseline_lights"] = {v.point_id: v.light for v in baseline.verdicts}
    context.user_data["corrections"] = corrections
    context.user_data["result"] = result
    context.user_data["reviewed"] = set(corrections)
    context.user_data["point_msgs"] = {}
    logger.info("result: overall=%s", result.overall)

    await _send(update, messages.RESULT_INTRO)
    for verdict in result.verdicts:
        mode = "done" if verdict.point_id in context.user_data["reviewed"] else "pending"
        msg = await _send(
            update, _point_text(context, verdict.point_id),
            keyboards.point_keyboard(verdict.point_id, mode),
        )
        context.user_data["point_msgs"][verdict.point_id] = msg.message_id

    text, markup = _overall_text_and_keyboard(context)
    msg = await _send(update, text, markup)
    context.user_data["overall_msg"] = msg.message_id
    return RESULT


async def point_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    _, point_id, action = query.data.split(":")
    if point_id not in (context.user_data.get("point_msgs") or {}):
        await query.answer(messages.STALE_BUTTON)
        return RESULT
    await query.answer()

    if action == "fix":
        await query.edit_message_text(
            _point_text(context, point_id, choosing=True),
            reply_markup=keyboards.point_keyboard(point_id, "choose"),
        )
        return RESULT

    if action == "back":
        mode = "done" if point_id in context.user_data["reviewed"] else "pending"
        await query.edit_message_text(
            _point_text(context, point_id), reply_markup=keyboards.point_keyboard(point_id, mode)
        )
        return RESULT

    if action in ("green", "red"):
        corrections = context.user_data["corrections"]
        if action == context.user_data["baseline_lights"][point_id]:
            corrections.pop(point_id, None)  # same as the original: no correction
        else:
            corrections[point_id] = action
        try:
            context.user_data["result"] = _evaluate(context, corrections)
        except Exception as exc:  # noqa: BLE001
            logger.error("Re-evaluation failed: %s", type(exc).__name__)
            await _send(update, messages.EVALUATION_ERROR)
            return ConversationHandler.END
        logger.info("result: point corrected, overall=%s", context.user_data["result"].overall)

    # "ok" (confirm) or a correction: the point is now reviewed by the user.
    context.user_data["reviewed"].add(point_id)
    await query.edit_message_text(
        _point_text(context, point_id), reply_markup=keyboards.point_keyboard(point_id, "done")
    )
    await _refresh_overall(update, context)
    return RESULT


async def confirm_all(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Confirm every point still pending, as if «Confirmo» were pressed on each."""
    query = update.callback_query
    if context.user_data.get("result") is None or not context.user_data.get("point_msgs"):
        await query.answer(messages.STALE_BUTTON)
        return RESULT
    await query.answer()

    reviewed = context.user_data["reviewed"]
    pending = [pid for pid in context.user_data["point_msgs"] if pid not in reviewed]
    for point_id in pending:
        reviewed.add(point_id)
        try:
            await context.bot.edit_message_text(
                _point_text(context, point_id), chat_id=update.effective_chat.id,
                message_id=context.user_data["point_msgs"][point_id],
                reply_markup=keyboards.point_keyboard(point_id, "done"),
            )
        except BadRequest:
            pass
    logger.info("result: %s points confirmed at once", len(pending))
    await _refresh_overall(update, context)
    return RESULT


async def finish_review(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if context.user_data.get("busy"):
        await query.answer(messages.SAVING)
        return RESULT
    result = context.user_data.get("result")
    if result is None or len(context.user_data["reviewed"]) < len(result.verdicts):
        await query.answer(messages.NOT_FINISHED_YET, show_alert=True)
        return RESULT
    await query.answer()
    await _remove_buttons(update)

    # Kept for stage 5 (save_review + decision_log).
    context.user_data["user_corrections"] = _user_corrections(context)
    for point_id, message_id in context.user_data["point_msgs"].items():
        try:  # final state: no more buttons on the points
            await context.bot.edit_message_reply_markup(
                chat_id=update.effective_chat.id, message_id=message_id, reply_markup=None
            )
        except BadRequest:
            pass
    logger.info("review finished: overall=%s, corrections=%s",
                result.overall, len(context.user_data["user_corrections"]))
    context.user_data["record"] = _build_record(update, context)
    return await _save(update, context)


# --------------------------------------------------------------------------- save (stage 5)
def _build_record(update: Update, context: ContextTypes.DEFAULT_TYPE) -> ReviewRecord:
    vision = context.user_data.get("vision")
    result = context.user_data["result"]
    return ReviewRecord(
        user_hash=services.user_hash(update.effective_user.id),
        sector_id=context.user_data["sector_id"],
        element=context.user_data.get("element", "column"),
        is_example=bool(context.user_data.get("is_example")),
        checklist_version=result.checklist_version,
        ai_raw=vision.model_dump(mode="json") if vision is not None else {},
        user_corrections=context.user_data["user_corrections"],
        measurements=context.user_data["measurements"],
        result=result,
    )


async def _save(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    record = context.user_data["record"]
    context.user_data["busy"] = True
    try:
        await _send(update, messages.SAVING)
        try:
            review_id = await services.save_review(record)
        except Exception as exc:  # noqa: BLE001 - Supabase down, no keys, etc.
            logger.error("save_review failed: %s", type(exc).__name__)
            await _send(update, messages.SAVE_ERROR, keyboards.save_retry_keyboard())
            return SAVE_ERROR

        logger.info("review saved (example=%s)", record.is_example)
        # Every user correction goes to decision_log, linked to the saved review.
        for point_id, change in record.user_corrections.items():
            try:
                await services.log_decision(
                    actor="user", action="correct_point", entity="review",
                    entity_id=review_id,
                    payload={"point_id": point_id, "from": change.from_, "to": change.to},
                )
            except Exception as exc:  # noqa: BLE001 - review is saved; don't bother the user
                logger.warning("log_decision failed: %s", type(exc).__name__)

        await _send(update, messages.EXAMPLE_SAVED if record.is_example else messages.REVIEW_SAVED)
        _reset_review(context.user_data)
        return ConversationHandler.END
    finally:
        context.user_data["busy"] = False


async def save_retry(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if context.user_data.get("busy") or "record" not in context.user_data:
        await query.answer(messages.STALE_BUTTON)
        return SAVE_ERROR
    await query.answer()
    await _remove_buttons(update)
    return await _save(update, context)


# --------------------------------------------------------------------------- /ejemplo (stage 5)
async def example_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not context.user_data.get(CONSENT_KEY):
        _reset_review(context.user_data)
        context.user_data[PENDING_EXAMPLE_KEY] = True
        await _send(update, messages.EXAMPLE_NEEDS_CONSENT, keyboards.consent_keyboard())
        return ConversationHandler.END  # "Acepto" re-enters and starts the example
    logger.info("example: start")
    return await _start_example(update, context)


async def _start_example(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    _reset_review(context.user_data)
    context.user_data["is_example"] = True
    context.user_data["element"] = "column"

    try:
        sectors = await services.get_sectors()
        if not sectors:
            raise ValueError("empty sector list")
    except Exception as exc:  # noqa: BLE001
        logger.error("Could not load sectors for example: %s", type(exc).__name__)
        await _send(update, messages.EXAMPLE_SECTORS_ERROR)
        return ConversationHandler.END
    context.user_data["sector_id"] = int(sectors[0]["id"])
    context.user_data["sector_name"] = sectors[0]["name"]

    paths = example_data.example_photo_paths()
    if not paths:
        await _send(update, messages.EXAMPLE_NO_PHOTOS)
        return ConversationHandler.END
    try:
        photos = [path.read_bytes() for path in paths]
    except OSError as exc:
        logger.error("Could not read example photos: %s", type(exc).__name__)
        await _send(update, messages.EXAMPLE_NO_PHOTOS)
        return ConversationHandler.END

    await _send(update, messages.EXAMPLE_INTRO.format(sector=sectors[0]["name"]))
    if photos:
        try:
            media = [InputMediaPhoto(photo) for photo in photos]
            media[0] = InputMediaPhoto(photos[0], caption=messages.EXAMPLE_PHOTOS_CAPTION)
            await update.effective_chat.send_media_group(media)
        except Exception as exc:  # noqa: BLE001 - showing them is nice, not essential
            logger.warning("Could not send example photos: %s", type(exc).__name__)

    # Fake mode works without photos (the fake ignores their content).
    context.user_data["example_photos"] = photos or [b""]
    context.user_data["photos"] = ["example"] * max(1, len(photos))
    return await _run_analysis(update, context)


async def _fill_example_measurements(update: Update, context: ContextTypes.DEFAULT_TYPE, checklist) -> None:
    measurements = example_data.example_measurements(checklist)
    names = {p.id: p.name for p in checklist.points}
    lines = [messages.EXAMPLE_MEASUREMENTS] + [
        messages.EXAMPLE_MEASUREMENT_LINE.format(name=names[m.point_id], value=format_value(m.value), unit=m.unit)
        for m in measurements
    ]
    await _send(update, "\n".join(lines))
    context.user_data["measurements"] = measurements
    filled = {m.point_id for m in measurements}
    # Points without example value (no threshold yet) stay unmeasured -> gray.
    context.user_data["skipped_measurements"] = [
        pid for pid in context.user_data["measure_queue"] if pid not in filled
    ]
    context.user_data["measure_queue"] = []


# --------------------------------------------------------------------------- fallbacks
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    _reset_review(context.user_data)
    await update.effective_message.reply_text(messages.CANCELLED)
    logger.info("review: cancelled")
    return ConversationHandler.END


async def restart(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """/start in the middle of a review: end it and start from scratch."""
    _reset_review(context.user_data)
    await start(update, context)
    return ConversationHandler.END


async def consent_declined_mid_review(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    _reset_review(context.user_data)
    context.user_data[CONSENT_KEY] = False
    await query.edit_message_text(messages.CONSENT_DECLINED)
    return ConversationHandler.END


async def use_buttons(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(messages.USE_BUTTONS)
    # returning None keeps the current state


async def stale_button(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.callback_query.answer(messages.STALE_BUTTON)


async def cancel_outside_review(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(messages.NOTHING_TO_CANCEL)


# --------------------------------------------------------------------------- registration
def build_review_conversation() -> ConversationHandler:
    not_command = ~filters.COMMAND
    photo_filter = filters.PHOTO | filters.Document.IMAGE
    return ConversationHandler(
        entry_points=[
            CallbackQueryHandler(consent_accepted, pattern=keyboards.CONSENT_YES_PATTERN),
            CommandHandler("nueva", new_review),
            CommandHandler("ejemplo", example_command),
        ],
        states={
            ELEMENT: [
                CallbackQueryHandler(element_chosen, pattern=keyboards.ELEMENT_PATTERN),
                MessageHandler(not_command, use_buttons),
            ],
            SECTOR: [
                CallbackQueryHandler(sector_chosen, pattern=keyboards.SECTOR_PATTERN),
                CallbackQueryHandler(sectors_retry, pattern=keyboards.SECTORS_RETRY_PATTERN),
                MessageHandler(not_command, use_buttons),
            ],
            PHOTOS: [
                MessageHandler(photo_filter, photo_received),
                CallbackQueryHandler(analyze_pressed, pattern=keyboards.ANALYZE_PATTERN),
                MessageHandler(not_command, text_instead_of_photo),
            ],
            ANALYSIS_ERROR: [
                CallbackQueryHandler(analysis_retry, pattern=keyboards.ANALYSIS_RETRY_PATTERN),
                CallbackQueryHandler(analysis_manual, pattern=keyboards.ANALYSIS_MANUAL_PATTERN),
                MessageHandler(not_command, use_buttons),
            ],
            MANUAL_VISUAL: [
                CallbackQueryHandler(manual_answer, pattern=keyboards.MANUAL_PATTERN),
                MessageHandler(not_command, use_buttons),
            ],
            MEASUREMENT: [
                MessageHandler(filters.TEXT & not_command, measurement_received),
                CallbackQueryHandler(measurement_skipped, pattern=keyboards.SKIP_PATTERN),
                MessageHandler(not_command, numbers_expected),
            ],
            RESULT: [
                CallbackQueryHandler(point_action, pattern=keyboards.POINT_PATTERN),
                CallbackQueryHandler(confirm_all, pattern=keyboards.CONFIRM_ALL_PATTERN),
                CallbackQueryHandler(finish_review, pattern=keyboards.FINISH_PATTERN),
                MessageHandler(not_command, use_buttons),
            ],
            SAVE_ERROR: [
                CallbackQueryHandler(save_retry, pattern=keyboards.SAVE_RETRY_PATTERN),
                MessageHandler(not_command, use_buttons),
            ],
        },
        fallbacks=[
            CommandHandler("cancelar", cancel),
            CommandHandler("start", restart),
            CallbackQueryHandler(consent_declined_mid_review, pattern=keyboards.CONSENT_NO_PATTERN),
            CallbackQueryHandler(stale_button),  # old buttons from a previous step
        ],
        allow_reentry=True,  # /nueva or "Acepto" restarts the review at any step
        name="review",
    )


def register_review_handlers(application: Application) -> None:
    """Must be registered BEFORE the /start handlers (see main.build_bot)."""
    # Mixing buttons and messages in one conversation is intended here.
    warnings.filterwarnings("ignore", message=".*per_message.*", category=PTBUserWarning)
    application.add_handler(build_review_conversation())


def register_fallback_handlers(application: Application) -> None:
    """Must be registered LAST: they catch what nothing else handled."""
    application.add_handler(CommandHandler("cancelar", cancel_outside_review))
    application.add_handler(CallbackQueryHandler(stale_button))
