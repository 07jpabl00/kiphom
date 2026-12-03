"""Offline checks of the seed scenario (no database needed)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import seed_demo_data as seed  # noqa: E402

SECTOR_IDS = [11, 12, 13, 14, 15, 16]


def test_thirty_reviews_six_sectors():
    reviews = seed.build_reviews(SECTOR_IDS)
    assert len(seed.SECTORS) == 6
    assert len(reviews) == 30
    assert {r["sector_id"] for r in reviews} == set(SECTOR_IDS)


def test_seed_reviews_are_deletable_and_not_examples():
    for r in seed.build_reviews(SECTOR_IDS):
        assert r["user_hash"].startswith("seed-")
        assert r["is_example"] is False


def test_exactly_one_alert_in_sector_4():
    alerts = seed.expected_alerts(seed.build_reviews(SECTOR_IDS))
    assert alerts == [(14, "stirrup_spacing_end", 10, 7)]


def test_overall_follows_spec_rules():
    for r in seed.build_reviews(SECTOR_IDS):
        lights = [v["light"] for v in r["result"]["verdicts"]]
        overall = r["result"]["overall"]
        if "red" in lights:
            assert overall == "red"
        elif "yellow" in lights or "gray" in lights:
            assert overall == "yellow"
        else:
            assert overall == "green"


def test_results_are_varied():
    overalls = {r["result"]["overall"] for r in seed.build_reviews(SECTOR_IDS)}
    assert overalls == {"green", "yellow", "red"}


def test_no_personal_data():
    for r in seed.build_reviews(SECTOR_IDS):
        assert not {"name", "phone", "lat", "lon"} & set(r)


def test_seed_points_match_the_real_checklist():
    from engine.checklist import load_checklist
    checklist = load_checklist("column")
    ids = {p.id for p in checklist.points}
    for r in seed.build_reviews(SECTOR_IDS):
        assert {v["point_id"] for v in r["result"]["verdicts"]} == ids
        assert set(r["user_corrections"]) <= ids
        assert r["checklist_version"] == checklist.version
