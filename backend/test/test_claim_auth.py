import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi import HTTPException

from app.api.claim_auth import resolve_claim_actor
from app.service.guest_items_service import GUEST_COOKIE_NAME


def _request(cookies: dict):
    req = MagicMock()
    req.cookies = cookies
    return req


@pytest.mark.asyncio
async def test_resolve_actor_no_cookies_raises_401():
    with pytest.raises(HTTPException) as exc:
        await resolve_claim_actor(_request({}))
    assert exc.value.status_code == 401


@pytest.mark.asyncio
async def test_resolve_actor_user_from_access_token():
    req = _request({"access_token": "tok"})

    with patch("app.api.claim_auth.get_current_user", new=AsyncMock(return_value={"sub": "user-1"})), \
         patch("app.api.claim_auth.get_user_supabase_client", return_value="user-sb"):
        actor = await resolve_claim_actor(req)

    assert actor["auth_type"] == "user"
    assert actor["actor_id"] == "user-1"
    assert actor["access_token"] == "tok"
    assert actor["supabase"] == "user-sb"


@pytest.mark.asyncio
async def test_resolve_actor_guest_from_guest_cookie():
    req = _request({GUEST_COOKIE_NAME: "guest-tok"})

    with patch(
        "app.api.claim_auth.GuestItemsService.get_guest_and_item_by_token",
        return_value=({"id": "guest-99"}, None),
    ), patch("app.api.claim_auth.get_admin_supabase_client", return_value="admin-sb"):
        actor = await resolve_claim_actor(req)

    assert actor["auth_type"] == "guest"
    assert actor["actor_id"] == "guest-99"
    assert actor["access_token"] is None
    assert actor["supabase"] == "admin-sb"


@pytest.mark.asyncio
async def test_resolve_actor_stale_user_falls_back_to_guest():
    req = _request({"access_token": "bad", GUEST_COOKIE_NAME: "guest-tok"})

    with patch(
        "app.api.claim_auth.get_current_user",
        new=AsyncMock(side_effect=HTTPException(status_code=401, detail="bad token")),
    ), patch(
        "app.api.claim_auth.GuestItemsService.get_guest_and_item_by_token",
        return_value=({"id": "guest-1"}, None),
    ), patch("app.api.claim_auth.get_admin_supabase_client", return_value="admin-sb"):
        actor = await resolve_claim_actor(req)

    assert actor["auth_type"] == "guest"
    assert actor["actor_id"] == "guest-1"