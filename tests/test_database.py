"""Unit tests for db/database.py using an in-memory fake of the Supabase client.

They run without internet and without real keys:  pytest tests/test_database.py
"""

import uuid

import pytest

from db import database


# ---------------------------------------------------------------------------
# Minimal fake of the supabase query builder (only what database.py uses)
# ---------------------------------------------------------------------------
class _Response:
    def __init__(self, data):
        self.data = data


class _Query:
    def __init__(self, store, table):
        self.store, self.table = store, table
        self.op, self.payload, self.filters, self.columns = "select", None, [], "*"
        self.order_key, self.order_desc = None, False

    def select(self, columns="*"):
        self.op, self.columns = "select", columns
        return self

    def insert(self, row):
        self.op, self.payload = "insert", row
        return self

    def update(self, values):
        self.op, self.payload = "update", values
        return self

    def eq(self, key, value):
        self.filters.append((key, value))
        return self

    def order(self, key, desc=False):
        self.order_key, self.order_desc = key, desc
        return self

    def _matches(self, row):
        return all(row.get(k) == v for k, v in self.filters)

    def execute(self):
        rows = self.store.setdefault(self.table, [])
        if self.op == "insert":
            new = {"id": str(uuid.uuid4()), "created_at": f"t{len(rows):04d}", **self.payload}
            rows.append(new)
            return _Response([new])
        if self.op == "update":
            changed = [r for r in rows if self._matches(r)]
            for r in changed:
                r.update(self.payload)
            return _Response(changed)
        result = [r for r in rows if self._matches(r)]
        if self.order_key:
            result.sort(key=lambda r: r[self.order_key], reverse=self.order_desc)
        if self.columns != "*":
            keep = self.columns.split(",")
            result = [{k: r[k] for k in keep if k in r} for r in result]
        return _Response(result)


class FakeClient:
    def __init__(self):
        self.store = {}

    def table(self, name):
        return _Query(self.store, name)


class BrokenClient:
    def table(self, _name):
        raise AssertionError("not used")


@pytest.fixture
def fake(monkeypatch):
    client = FakeClient()
    monkeypatch.setattr(database, "_client", client)
    return client


def make_record(**overrides):
    record = {
        "user_hash": "abc123",
        "sector_id": 1,
        "element": "column",
        "is_example": False,
        "checklist_version": "column-v1",
        "ai_raw": {"photo_ok": True, "reason": None, "findings": []},
        "user_corrections": {},
        "measurements": [{"point_id": "stirrup_spacing_end", "value": 12.0, "unit": "cm"}],
        "result": {
            "checklist_version": "column-v1",
            "verdicts": [
                {"point_id": "stirrup_hooks", "name": "Ganchos", "light": "red",
                 "origin": "ai", "detail": "x", "source": "y"}
            ],
            "overall": "red",
            "recommendation": "No vacíes todavía.",
        },
    }
    record.update(overrides)
    return record


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------
def test_save_review_returns_id_and_stores_row(fake):
    review_id = database.save_review(make_record())
    stored = fake.store["reviews"][0]
    assert stored["id"] == review_id
    assert stored["overall"] == "red"
    assert stored["verdicts"][0]["point_id"] == "stirrup_hooks"


def test_save_review_accepts_pydantic_like_object(fake):
    class Model:
        def model_dump(self, mode="python"):
            return make_record()

    assert database.save_review(Model())


def test_save_review_rejects_incomplete_record(fake):
    record = make_record()
    del record["result"]
    with pytest.raises(database.DatabaseError):
        database.save_review(record)


def test_save_review_rejects_empty_hash(fake):
    with pytest.raises(database.DatabaseError):
        database.save_review(make_record(user_hash=""))


def test_get_reviews_never_returns_user_hash(fake):
    database.save_review(make_record())
    rows = database.get_reviews()
    assert rows and all("user_hash" not in r and "ai_raw" not in r for r in rows)


def test_get_reviews_filters_examples_and_sector(fake):
    database.save_review(make_record(sector_id=1))
    database.save_review(make_record(sector_id=2))
    database.save_review(make_record(sector_id=1, is_example=True))
    assert len(database.get_reviews()) == 2
    assert len(database.get_reviews(sector_id=1)) == 1
    assert len(database.get_reviews(sector_id=1, include_examples=True)) == 2


def test_alert_lifecycle_is_logged(fake):
    alert_id = database.save_alert(4, "stirrup_spacing_end", 10, 7, "Sector 4: ...")
    assert database.get_alerts(status="pending")[0]["id"] == alert_id

    database.update_alert_status(alert_id, "validated", actor="tecnico_panel")
    assert database.get_alerts(status="pending") == []
    log = fake.store["decision_log"][0]
    assert log["action"] == "alert_validated" and log["entity_id"] == alert_id


def test_alert_cannot_be_decided_twice(fake):
    alert_id = database.save_alert(4, "stirrup_hooks", 6, 4, "texto")
    database.update_alert_status(alert_id, "dismissed", actor="tecnico_panel")
    with pytest.raises(database.DatabaseError):
        database.update_alert_status(alert_id, "validated", actor="tecnico_panel")


def test_invalid_alert_values_are_rejected(fake):
    with pytest.raises(database.DatabaseError):
        database.save_alert(1, "x", 5, 6, "más fallas que revisiones")
    with pytest.raises(database.DatabaseError):
        database.get_alerts(status="otro")
    with pytest.raises(database.DatabaseError):
        database.update_alert_status("id", "pending", actor="tecnico_panel")


def test_database_failure_becomes_clear_error(monkeypatch):
    class Failing:
        def table(self, _name):
            return self

        def select(self, *_a, **_k):
            return self

        def order(self, *_a, **_k):
            return self

        def execute(self):
            raise ConnectionError("network down")

    monkeypatch.setattr(database, "_client", Failing())
    with pytest.raises(database.DatabaseError, match="no respondió"):
        database.get_sectors()


def test_publishable_key_is_rejected(monkeypatch):
    monkeypatch.setattr(database, "_client", None)
    monkeypatch.setattr(database, "load_dotenv", lambda: None)
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "sb_publishable_xxx")
    with pytest.raises(database.DatabaseError, match="publishable"):
        database.get_client()


def test_missing_settings_give_clear_error(monkeypatch):
    monkeypatch.setattr(database, "_client", None)
    monkeypatch.setattr(database, "load_dotenv", lambda: None)
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_KEY", raising=False)
    with pytest.raises(database.DatabaseError, match="Faltan"):
        database.get_client()
