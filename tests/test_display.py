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


def test_alert_evidence_uses_stored_numbers():
    text = display.alert_evidence({"n_reviews": 10, "n_failed": 7})
    assert "7 de 10 (70%)" in text


def test_point_names_from_verdicts():
    reviews = [{"verdicts": [{"point_id": "a", "name": "Ganchos", "light": "red"}]}]
    assert display.point_names(reviews) == {"a": "Ganchos"}
