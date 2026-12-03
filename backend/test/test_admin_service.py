import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch, MagicMock, AsyncMock
from fastapi import HTTPException

from app.service.admin_service import AdminService


@pytest.mark.asyncio
async def test_super_admin_rejects_campus_admin():
    profile = MagicMock()
    profile.data = {"uni_role": "admin"}

    with patch("app.service.admin_service.get_user_supabase_client") as mock_user:
        mock_user.return_value.table.return_value.select.return_value.eq.return_value.single.return_value.execute.return_value = profile
        with pytest.raises(HTTPException) as exc:
            await AdminService._verify_super_admin("token", "user-1")
        assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_super_admin_allows_super_admin():
    profile = MagicMock()
    profile.data = {"uni_role": "super_admin"}

    with patch("app.service.admin_service.get_user_supabase_client") as mock_user:
        mock_user.return_value.table.return_value.select.return_value.eq.return_value.single.return_value.execute.return_value = profile
        await AdminService._verify_super_admin("token", "user-1")  # no raise


@pytest.mark.asyncio
async def test_verify_admin_rejects_non_admin():
    profile = MagicMock()
    profile.data = {"uni_role": "user"}

    with patch("app.service.admin_service.get_admin_supabase_client") as mock_admin:
        mock_admin.return_value.table.return_value.select.return_value.eq.return_value.single.return_value.execute.return_value = profile
        with pytest.raises(HTTPException) as exc:
            await AdminService.verify_admin("user-1")
        assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_handover_rejects_expired_qr():
    expired = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    claim = MagicMock()
    claim.data = {
        "item_id": "item-1",
        "status": "approved",
        "current_qr_token": "tok",
        "qr_expires_at": expired,
        "service_point": "Linnanmaa",
    }

    with patch.object(
        AdminService,
        "verify_admin",
        new=AsyncMock(return_value={"uni_role": "admin", "service_point": "Linnanmaa"}),
    ), patch("app.service.admin_service.get_admin_supabase_client") as mock_admin:
        mock_admin.return_value.table.return_value.select.return_value.eq.return_value.single.return_value.execute.return_value = claim
        with pytest.raises(HTTPException) as exc:
            await AdminService.verify_qr_handover(
                "token", "admin-1", "findory:handover:claim-1:tok"
            )
        assert exc.value.status_code == 400
        assert "expired" in exc.value.detail.lower()

@pytest.mark.asyncio
async def test_handover_rejects_non_approved_claim():
    future = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
    claim = MagicMock()
    claim.data = {
        "item_id": "item-1",
        "status": "pending",
        "current_qr_token": "tok",
        "qr_expires_at": future,
    }

    with patch.object(AdminService, "verify_admin", new=AsyncMock()), \
         patch("app.service.admin_service.get_admin_supabase_client") as mock_admin:
        mock_admin.return_value.table.return_value.select.return_value.eq.return_value.single.return_value.execute.return_value = claim
        with pytest.raises(HTTPException) as exc:
            await AdminService.verify_qr_handover(
                "token", "admin-1", "findory:handover:claim-1:tok"
            )
        assert exc.value.status_code == 400