import pytest
from unittest.mock import patch, MagicMock
from fastapi import HTTPException

from app.service.auth_service import AuthService, ALLOWED_DOMAINS


# Router-level tests 

@pytest.mark.asyncio
async def test_me_without_cookie_returns_401(client):
    r = await client.get("/auth/me")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_login_with_wrong_password_returns_401(client):
    r = await client.post(
        "/auth/login",
        json={"email": "nobody@students.oamk.fi", "password": "wrong-password"},
    )
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_logout_returns_success(client):
    r = await client.post("/auth/logout")
    assert r.status_code == 200
    assert "message" in r.json()


@pytest.mark.asyncio
async def test_register_rejects_invalid_domain(client):
    r = await client.post(
        "/auth/register",
        json={
            "name": "Test User",
            "phone": "0401234567",
            "email": "user@gmail.com.evil.com",  # not in ALLOWED_DOMAINS
            "password": "SecurePass1!",
        },
    )
    # If domain check runs first -> 400
    assert r.status_code == 400


# AuthService-level tests

def test_register_user_rejects_disallowed_domain():
    with pytest.raises(HTTPException) as exc:
        AuthService.register_user(
            email="person@yahoo.com",
            password="SecurePass1!",
            name="Test",
            phone="0400000000",
        )
    assert exc.value.status_code == 400
    assert "domain" in exc.value.detail.lower()


def test_login_pending_deletion_raises_403():
    fake_session = MagicMock()
    fake_session.access_token = "token"
    fake_user = MagicMock()
    fake_user.id = "user-1"
    fake_user.email_confirmed_at = "2026-01-01T00:00:00Z"

    fake_res = MagicMock()
    fake_res.session = fake_session
    fake_res.user = fake_user

    fake_profile = MagicMock()
    fake_profile.data = [{
        "account_status": "pending_deletion",
        "deletion_scheduled_at": "2026-12-31T00:00:00+00:00",
    }]

    with patch("app.service.auth_service.supabase") as mock_sb, \
         patch("app.service.auth_service.get_admin_supabase_client") as mock_admin:
        mock_sb.auth.sign_in_with_password.return_value = fake_res
        mock_admin.return_value.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = fake_profile

        with pytest.raises(HTTPException) as exc:
            AuthService.login_with_email("user@students.oamk.fi", "password")
        assert exc.value.status_code == 403
        assert "deletion" in exc.value.detail.lower()


def test_delete_account_blocked_when_active_claims():
    fake_claims = MagicMock()
    fake_claims.data = [{"id": "c1", "status": "pending"}]

    with patch("app.service.auth_service.get_admin_supabase_client") as mock_admin:
        mock_admin.return_value.table.return_value.select.return_value.eq.return_value.in_.return_value.execute.return_value = fake_claims

        with pytest.raises(HTTPException) as exc:
            AuthService.delete_user_account("user-1")
        assert exc.value.status_code == 400
        assert "claim" in exc.value.detail.lower()