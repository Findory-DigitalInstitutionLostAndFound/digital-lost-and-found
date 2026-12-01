import pytest
from unittest.mock import patch, MagicMock, AsyncMock

from app.service.fetch_items_service import FetchItemsService


@pytest.mark.asyncio
async def test_get_items_requires_auth(client):
    r = await client.get("/items")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_fetch_items_prefixes_qr_token():
    rows = MagicMock()
    rows.data = [
        {"id": "item-1", "qr_token": "abc123", "status": "open", "title": "Bag"},
        {"id": "item-2", "qr_token": None, "status": "open", "title": "Phone"},
    ]

    with patch("app.service.fetch_items_service.get_user_supabase_client") as mock_client:
        mock_client.return_value.table.return_value.select.return_value.eq.return_value.execute.return_value = rows
        result = await FetchItemsService.fetch_items("token")

    items = result["items"]
    assert items[0]["qr_token"] == "findory:handover:item-1:abc123"
    assert items[1]["qr_token"] is None


@pytest.mark.asyncio
async def test_fetch_guest_items_puts_own_lost_first():
    lost = {
        "id": "lost-1",
        "item_type": "lost",
        "title": "My bag",
        "category": "Bags",
        "ai_tags": ["black"],
        "public_description": "public only",
    }
    found_rows = MagicMock()
    found_rows.data = [
        {"id": "found-1", "item_type": "found", "title": "Black bag", "category": "Bags", "ai_tags": ["black"]}
    ]

    with patch("app.service.fetch_items_service.get_admin_supabase_client") as mock_admin:
        (
            mock_admin.return_value.table.return_value.select.return_value
            .eq.return_value.eq.return_value.or_.return_value
            .order.return_value.execute.return_value
        ) = found_rows
  
        mock_admin.return_value.table.return_value.select.return_value.eq.return_value.eq.return_value.order.return_value.execute.return_value = found_rows

        result = await FetchItemsService.fetch_guest_items(lost)

    assert result["items"][0]["id"] == "lost-1"
    assert result["items"][0]["item_type"] == "lost"