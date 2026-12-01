import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from fastapi import HTTPException, UploadFile
from io import BytesIO

from app.service.update_claims_service import UpdateClaimsService


def test_roles_claimant_user():
    claim = {"claimant_user_id": "u1", "claimant_guest_id": None}
    item = {"user_id": "owner", "item_type": "found", "custody_status": "with_finder"}
    actor = {"auth_type": "user", "actor_id": "u1"}
    is_owner, is_claimant = UpdateClaimsService._get_roles(claim, item, actor)
    assert is_claimant is True
    assert is_owner is False


def test_roles_direct_owner_before_service_custody():
    claim = {"claimant_user_id": "u1"}
    item = {
        "user_id": "owner",
        "item_type": "found",
        "custody_status": "on_the_way",  # not available_for_pickup
        "drop_off_location": "Linnanmaa service point",
    }
    actor = {"auth_type": "user", "actor_id": "owner"}
    is_owner, is_claimant = UpdateClaimsService._get_roles(claim, item, actor)
    assert is_owner is True
    assert is_claimant is False


def test_roles_service_admin_after_dropoff():
    claim = {"claimant_user_id": "u1", "service_point": "Linnanmaa service point"}
    item = {
        "user_id": "owner",
        "item_type": "found",
        "custody_status": "available_for_pickup",
        "drop_off_location": "Linnanmaa service point",
    }
    actor = {"auth_type": "user", "actor_id": "admin-1", "access_token": "tok"}

    with patch.object(
        UpdateClaimsService,
        "_get_admin_profile",
        return_value={"uni_role": "admin", "service_point": "Linnanmaa service point"},
    ):
        is_owner, is_claimant = UpdateClaimsService._get_roles(claim, item, actor)

    assert is_owner is True   # service admin acts as owner
    assert is_claimant is False


def test_roles_original_owner_loses_control_after_service_custody():
    claim = {"claimant_user_id": "u1", "service_point": "Linnanmaa service point"}
    item = {
        "user_id": "owner",
        "item_type": "found",
        "custody_status": "available_for_pickup",
        "drop_off_location": "Linnanmaa service point",
    }
    actor = {"auth_type": "user", "actor_id": "owner", "access_token": "tok"}

    with patch.object(
        UpdateClaimsService,
        "_get_admin_profile",
        return_value={"uni_role": "user", "service_point": None},
    ):
        is_owner, is_claimant = UpdateClaimsService._get_roles(claim, item, actor)

    assert is_owner is False  # custody moved to service point


@pytest.mark.asyncio
async def test_upload_rejects_invalid_type():
    file = MagicMock(spec=UploadFile)
    file.content_type = "application/pdf"
    file.filename = "x.pdf"

    with pytest.raises(HTTPException) as exc:
        await UpdateClaimsService.upload_message_image(file, MagicMock())
    assert exc.value.status_code == 400
    assert "file type" in exc.value.detail.lower()


@pytest.mark.asyncio
async def test_upload_rejects_too_large():
    file = MagicMock(spec=UploadFile)
    file.content_type = "image/jpeg"
    file.filename = "big.jpg"
    file.read = AsyncMock(return_value=b"x" * (5 * 1024 * 1024 + 1))

    with pytest.raises(HTTPException) as exc:
        await UpdateClaimsService.upload_message_image(file, MagicMock())
    assert exc.value.status_code == 400
    assert "large" in exc.value.detail.lower()


@pytest.mark.asyncio
async def test_send_message_unauthorized():
    actor = {
        "auth_type": "user",
        "actor_id": "stranger",
        "supabase": MagicMock(),
        "access_token": "tok",
    }
    claim = {"id": "c1", "claimant_user_id": "u1"}
    item = {"user_id": "owner", "item_type": "found", "custody_status": "with_finder"}

    with patch("app.service.update_claims_service.get_admin_supabase_client") as mock_admin, \
         patch.object(UpdateClaimsService, "_load_claim_with_item", return_value=(claim, item)), \
         patch.object(UpdateClaimsService, "_get_roles", return_value=(False, False)):
        mock_admin.return_value.table.return_value.select.return_value.eq.return_value.execute.return_value = MagicMock(
            data=[claim]
        )
        with pytest.raises(Exception) as exc:
            await UpdateClaimsService.send_message("c1", "hi", None, actor)
        assert "unauthorized" in str(exc.value).lower()


@pytest.mark.asyncio
async def test_get_claims_requires_auth(client):
    r = await client.get("/claims")
    assert r.status_code == 401