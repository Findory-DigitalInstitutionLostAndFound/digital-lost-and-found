import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch, MagicMock

from app.service.guest_items_service import GuestItemsService
from fastapi import HTTPException


@pytest.mark.asyncio
async def test_guest_current_user_requires_cookie(client):
    r = await client.get("/guest/current-user")
    assert r.status_code == 401


def test_verify_guest_token_invalid():
    empty = MagicMock()
    empty.data = []
    with patch("app.service.guest_items_service.get_admin_supabase") as mock_sb:
        mock_sb.return_value.table.return_value.select.return_value.eq.return_value.execute.return_value = empty
        with pytest.raises(HTTPException) as exc:
            GuestItemsService.verify_guest_token("bad-token")
        assert exc.value.status_code == 404


def test_verify_guest_token_expired():
    old = (datetime.now(timezone.utc) - timedelta(days=11)).isoformat()
    row = MagicMock()
    row.data = [{"id": "item-1", "created_at": old, "guest_id": "g1"}]

    with patch("app.service.guest_items_service.get_admin_supabase") as mock_sb:
        mock_sb.return_value.table.return_value.select.return_value.eq.return_value.execute.return_value = row
        with pytest.raises(HTTPException) as exc:
            GuestItemsService.verify_guest_token("old-token")
        assert exc.value.status_code == 403
        assert "expired" in exc.value.detail.lower()


def test_verify_guest_token_valid():
    recent = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    item = {"id": "item-1", "created_at": recent, "guest_id": "g1"}
    row = MagicMock()
    row.data = [item]

    with patch("app.service.guest_items_service.get_admin_supabase") as mock_sb:
        mock_sb.return_value.table.return_value.select.return_value.eq.return_value.execute.return_value = row
        result = GuestItemsService.verify_guest_token("good-token")
        assert result["id"] == "item-1"


@pytest.mark.asyncio
async def test_create_guest_item_requires_fields(client):
    r = await client.post(
        "/guest/create-item",
        data={
            "title": " ",
            "description": "x",
            "category": "Bags",
            "location": "Campus",
            "date_found": "2026-01-01",
            "guest_name": "A",
            "guest_email": "a@test.com",
        },
    )
    assert r.status_code == 400