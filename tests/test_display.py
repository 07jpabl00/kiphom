"""Tests for panel/display.py (no Streamlit needed)."""

from panel import display


def test_sector_colors():
    assert display.sector_color(0, 0.0) == display.COLOR_NO_DATA
    assert display.sector_color(10, 0.1) == display.COLOR_LOW
    assert display.sector_color(10, 0.3) == display.COLOR_MEDIUM
    assert display.sector_color(10, 0.8) == display.COLOR_HIGH


def test_circle_radius_grows_with_reviews():
    assert display.circle_radius(0, 10) == 8.0
    assert display.circle_radius(2, 10) < display.circle_radius(10, 10) == 30.0


def test_date_is_shown_in_lima_time():
    assert display.format_date("2026-12-05T14:00:00+00:00") == "05/12/2026 09:00"


def test_popup_escapes_html_and_shows_numbers():
    s = {"name": "<b>X</b>", "n_reviews": 10, "n_red": 8, "red_ratio": 0.8,
         "top_point_name": "Estribos", "top_point_failed": 7}
    text = display.popup_html(s)
    assert "&lt;b&gt;X" in text and "8 (80%)" in text and "7 de 10" in text


def test_reviews_table_has_no_personal_fields():
    reviews = [{
        "created_at": "2026-12-01T12:00:00+00:00", "sector_id": 1, "overall": "red",
        "verdicts": [{"point_id": "a", "name": "Ganchos", "light": "red"},
                     {"point_id": "b", "name": "Recubrimiento", "light": "green"}],
        "user_corrections": {"a": {"from": "green", "to": "red"}},
        "is_example": False, "checklist_version": "column-v1",
        "user_hash": "secret-should-not-appear",
    }]
    rows = display.reviews_table(reviews, [{"id": 1, "name": "Sector 1"}])
    assert rows[0]["Puntos en rojo"] == "Ganchos"
    assert rows[0]["Corregida por el usuario"] == "Sí"
    assert "secret-should-not-appear" not in str(rows)


def test_time_ago_in_plain_spanish():
    from datetime import datetime, timezone
    now = datetime(2026, 12, 5, 15, 0, tzinfo=timezone.utc)
    assert display.time_ago("2026-12-05T14:59:58+00:00", now) == "hace un momento"
    assert display.time_ago("2026-12-05T14:59:30+00:00", now) == "hace 30 segundos"
    assert display.time_ago("2026-12-05T14:55:00+00:00", now) == "hace 5 minutos"
    assert display.time_ago("2026-12-05T12:00:00+00:00", now) == "hace 3 horas"
    assert display.time_ago("2026-12-03T15:00:00+00:00", now) == "hace 2 días"


def test_live_card_marks_new_reviews_and_lists_red_points():
    from datetime import datetime, timezone
    now = datetime(2026, 12, 5, 15, 0, tzinfo=timezone.utc)
    review = {
        "sector_id": 4, "overall": "red", "is_example": False, "user_corrections": {},
        "created_at": "2026-12-05T14:59:55+00:00", "user_hash": "no-debe-salir",
        "verdicts": [{"point_id": "a", "name": "Distancia entre estribos", "light": "red"},
                     {"point_id": "b", "name": "Dados", "light": "green"}],
    }
    card = display.live_card(review, {4: "Sector 4 - Ladera"}, now)
    assert card["is_new"] and card["title"].startswith("🔔 NUEVA")
    assert card["body"] == "🔴 Hay puntos por corregir: Distancia entre estribos"
    assert "no-debe-salir" not in str(card)
    old = display.live_card({**review, "created_at": "2026-12-05T10:00:00+00:00"},
                            {4: "Sector 4 - Ladera"}, now)
    assert not old["is_new"] and "hace 5 horas" in old["title"]
