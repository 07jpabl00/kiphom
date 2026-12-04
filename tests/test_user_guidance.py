"""Mejoras para el usuario: «Cómo corregirlo» y «Estoy de acuerdo con todos»."""

import pytest

pytest.importorskip("telegram")

from telegram.ext import ConversationHandler  # noqa: E402

from bot import handlers_review as hr  # noqa: E402
from bot import messages  # noqa: E402
from engine.checklist import load_checklist  # noqa: E402
from tests.test_bot_flow import (  # noqa: E402,F401  (world es un fixture)
    Chat, answer_measurements, make_context, make_update, run, world,
)


def _review_until_result(chat, ctx, measurements=("12", "20", "2,5")):
    run(hr.consent_accepted(make_update(chat, data="consent:yes"), ctx))
    run(hr.element_chosen(make_update(chat, data="element:column"), ctx))
    run(hr.sector_chosen(make_update(chat, data="sector:4"), ctx))
    run(hr.photo_received(make_update(chat, photo=True), ctx))
    run(hr.analyze_pressed(make_update(chat, data="photos:analyze"), ctx))
    assert answer_measurements(chat, ctx, list(measurements)) == hr.RESULT


def test_every_point_has_a_plain_fix():
    for point in load_checklist().points:
        assert point.how_to_fix, f"falta how_to_fix en {point.id}"


def test_fix_is_shown_only_for_points_to_correct(world):
    chat, ctx = Chat(), make_context()
    _review_until_result(chat, ctx)  # extremos 12 cm -> rojo; el resto cumple
    red_text = hr._point_text(ctx, "stirrup_spacing_end")
    green_text = hr._point_text(ctx, "stirrup_hooks")
    assert "Qué hacer" in red_text and "Hay que corregir" in red_text
    assert "Qué hacer" not in green_text and "Está bien" in green_text
    assert "Lo pide: Norma E.070" in red_text and "Art. 27.3 a.3:" not in red_text  # fuente corta
    overall, _ = hr._overall_text_and_keyboard(ctx)
    assert "HAY PUNTOS POR CORREGIR" in overall


def test_confirm_all_then_finish_saves(world):
    chat, ctx = Chat(), make_context()
    _review_until_result(chat, ctx)
    _, markup = hr._overall_text_and_keyboard(ctx)
    assert markup.inline_keyboard[0][0].callback_data == "review:confirm_all"

    assert run(hr.confirm_all(make_update(chat, data="review:confirm_all"), ctx)) == hr.RESULT
    assert len(ctx.user_data["reviewed"]) == len(ctx.user_data["result"].verdicts)
    _, markup = hr._overall_text_and_keyboard(ctx)
    assert markup.inline_keyboard[0][0].callback_data == "review:finish"

    assert run(hr.finish_review(make_update(chat, data="review:finish"), ctx)) == ConversationHandler.END
    row = world.client.store["reviews"][0]
    assert row["user_corrections"] == {}  # confirmar no cambia ningún resultado


def test_confirm_all_keeps_earlier_corrections(world):
    chat, ctx = Chat(), make_context()
    _review_until_result(chat, ctx)
    run(hr.point_action(make_update(chat, data="pt:stirrup_spacing_end:fix"), ctx))
    run(hr.point_action(make_update(chat, data="pt:stirrup_spacing_end:green"), ctx))
    run(hr.confirm_all(make_update(chat, data="review:confirm_all"), ctx))
    run(hr.finish_review(make_update(chat, data="review:finish"), ctx))
    row = world.client.store["reviews"][0]
    assert row["user_corrections"] == {"stirrup_spacing_end": {"from": "red", "to": "green"}}

