"""Live test against the real Supabase project (needs .env and internet).

Run:  pytest tests/test_database_live.py -v
It is skipped automatically if the keys or the supabase package are missing.
It creates a temporary sector and review and deletes them at the end.
"""

import os
import uuid

import pytest
from dotenv import load_dotenv

load_dotenv()
pytest.importorskip("supabase")
if not os.getenv("SUPABASE_URL") or not os.getenv("SUPABASE_SERVICE_KEY"):
    pytest.skip("Sin SUPABASE_URL / SUPABASE_SERVICE_KEY en .env", allow_module_level=True)

from db import database  # noqa: E402


def test_save_and_read_review_live():
    client = database.get_client()
    tag = uuid.uuid4().hex[:8]
    sector = (
        client.table("sectors")
        .insert({"name": f"test-{tag}", "center_lat": 0.0, "center_lon": 0.0})
        .execute()
        .data[0]
    )
    try:
        assert any(s["id"] == sector["id"] for s in database.get_sectors())

        review_id = database.save_review({
            "user_hash": f"test-{tag}",
            "sector_id": sector["id"],
            "element": "column",
            "is_example": False,
            "checklist_version": "column-v1",
            "ai_raw": {},
            "user_corrections": {},
            "measurements": [],
            "result": {"verdicts": [], "overall": "green"},
        })
        rows = database.get_reviews(sector_id=sector["id"])
        assert [r["id"] for r in rows] == [review_id]
        assert "user_hash" not in rows[0]
    finally:
        client.table("reviews").delete().eq("sector_id", sector["id"]).execute()
        client.table("sectors").delete().eq("id", sector["id"]).execute()
