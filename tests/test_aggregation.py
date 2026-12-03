"""Tests for panel/aggregation.py using the seed scenario (no database needed)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import seed_demo_data as seed  # noqa: E402
from panel import aggregation  # noqa: E402

SECTORS = [{"id": i + 1, **s} for i, s in enumerate(seed.SECTORS)]


def seed_rows():
    """Seed reviews shaped like database.get_reviews() returns them."""
    rows = []
    for r in seed.build_reviews([s["id"] for s in SECTORS]):
        rows.append({
            "sector_id": r["sector_id"],
            "is_example": r["is_example"],
            "overall": r["result"]["overall"],
            "verdicts": r["result"]["verdicts"],
        })
    return rows


class FakeAlertsDB:
    """Replaces the alert functions of db.database with an in-memory list."""

    def __init__(self, monkeypatch):
        self.alerts = []
        monkeypatch.setattr(aggregation.database, "get_alerts", lambda status=None: list(self.alerts))
        monkeypatch.setattr(aggregation.database, "save_alert", self.save_alert)

    def save_alert(self, sector_id, point_id, n_reviews, n_failed, text):
        alert_id = f"a{len(self.alerts)}"
        self.alerts.append({"id": alert_id, "sector_id": sector_id, "point_id": point_id,
                            "n_reviews": n_reviews, "n_failed": n_failed,
                            "text": text, "status": "pending"})
        return alert_id


async def template_writer(summary):
    return aggregation.template_alert_text(summary)


@pytest.fixture
def db(monkeypatch):
    return FakeAlertsDB(monkeypatch)


# --------------------------------------------------------------------------- summary
def test_summary_has_every_sector():
    summary = aggregation.build_sector_summary(seed_rows(), SECTORS)
    assert [s["sector_id"] for s in summary] == [1, 2, 3, 4, 5, 6]
    assert sum(s["n_reviews"] for s in summary) == 30


def test_summary_sector_4_numbers():
    s4 = aggregation.build_sector_summary(seed_rows(), SECTORS)[3]
    assert s4["n_reviews"] == 10
    assert s4["n_red"] == 8
    assert s4["red_ratio"] == pytest.approx(0.8)
    assert s4["top_point_id"] == "stirrup_spacing_end"
    assert s4["top_point_failed"] == 7


def test_summary_sector_without_reviews():
    summary = aggregation.build_sector_summary([], SECTORS)
    assert all(s["n_reviews"] == 0 and s["top_point_id"] is None for s in summary)


def test_examples_are_not_counted():
    rows = seed_rows()
    rows.append({**rows[0], "is_example": True})
    assert aggregation.build_sector_summary(rows, SECTORS)[0]["n_reviews"] == 4


# --------------------------------------------------------------------------- alerts
def test_exactly_one_alert_with_seed_data(db):
    created = aggregation.detect_alerts(reviews=seed_rows(), sectors=SECTORS, writer=template_writer)
    assert [(a["sector_id"], a["point_id"], a["n_reviews"], a["n_failed"]) for a in created] == [
        (4, "stirrup_spacing_end", 10, 7)
    ]
    assert "7 de 10" in created[0]["text"]


def test_no_duplicate_pending_alert(db):
    aggregation.detect_alerts(reviews=seed_rows(), sectors=SECTORS, writer=template_writer)
    again = aggregation.detect_alerts(reviews=seed_rows(), sectors=SECTORS, writer=template_writer)
    assert again == [] and len(db.alerts) == 1


def test_dismissed_alert_does_not_return_without_new_reviews(db):
    aggregation.detect_alerts(reviews=seed_rows(), sectors=SECTORS, writer=template_writer)
    db.alerts[0]["status"] = "dismissed"
    assert aggregation.detect_alerts(reviews=seed_rows(), sectors=SECTORS, writer=template_writer) == []


def test_dismissed_alert_returns_with_new_evidence(db):
    aggregation.detect_alerts(reviews=seed_rows(), sectors=SECTORS, writer=template_writer)
    db.alerts[0]["status"] = "dismissed"
    rows = seed_rows()
    rows.append(next(r for r in rows if r["sector_id"] == 4 and r["overall"] == "red"))
    created = aggregation.detect_alerts(reviews=rows, sectors=SECTORS, writer=template_writer)
    assert len(created) == 1 and created[0]["n_reviews"] == 11


def test_rule_thresholds_are_parameters(db):
    created = aggregation.detect_alerts(min_reviews=11, reviews=seed_rows(), sectors=SECTORS,
                                        writer=template_writer)
    assert created == []


def test_ai_failure_falls_back_to_template(db):
    async def broken_writer(_summary):
        raise RuntimeError("429 quota")

    created = aggregation.detect_alerts(reviews=seed_rows(), sectors=SECTORS, writer=broken_writer)
    assert "7 de 10" in created[0]["text"]


def test_numbers_come_from_code_not_from_ai(db):
    async def lying_writer(_summary):
        return "Sector 4: 99 de 100 columnas fallan"

    created = aggregation.detect_alerts(reviews=seed_rows(), sectors=SECTORS, writer=lying_writer)
    assert db.alerts[0]["n_reviews"] == 10 and db.alerts[0]["n_failed"] == 7
    assert created[0]["n_failed"] == 7
