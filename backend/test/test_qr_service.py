import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock, patch
from fastapi import HTTPException

from app.service.qrServices import QrService


def _actor(user_id="claimant-1", auth_type="user"):
    return {
        "auth_type": auth_type,
        "actor_id": user_id,
        "supabase": MagicMock(),
    }


@pytest.mark.asyncio
async def test_generate_qr_forbidden_for_non_claimant():
    actor = _actor("stranger")
    claim_row = MagicMock()
    claim_row.data = [{
        "id": "c1",
        "status": "approved",
        "claimant_user_id": "claimant-1",
        "items": {"user_id": "owner"},
    }]
    actor["supabase"].table.return_value.select.return_value.eq.return_value.execute.return_value = claim_row

    with pytest.raises(HTTPException) as exc:
        await QrService.update_claim_qr("c1", actor, "tok", datetime.now(timezone.utc).isoformat())
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_generate_qr_requires_approved():
    actor = _actor("claimant-1")
    claim_row = MagicMock()
    claim_row.data = [{
        "id": "c1",
        "status": "pending",
        "claimant_user_id": "claimant-1",
        "items": {"user_id": "owner"},
    }]
    actor["supabase"].table.return_value.select.return_value.eq.return_value.execute.return_value = claim_row

    with pytest.raises(HTTPException) as exc:
        await QrService.update_claim_qr("c1", actor, "tok", datetime.now(timezone.utc).isoformat())
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_verify_rejects_expired_token():
    actor = _actor("owner")
    expired = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    claim_row = MagicMock()
    claim_row.data = [{
        "id": "c1",
        "status": "approved",
        "item_id": "i1",
        "current_qr_token": "tok",
        "qr_expires_at": expired,
        "items": {"user_id": "owner"},
    }]
    actor["supabase"].table.return_value.select.return_value.eq.return_value.execute.return_value = claim_row

    with pytest.raises(HTTPException) as exc:
        await QrService.verify_and_complete_handover("c1", actor, "tok")
    assert exc.value.status_code == 400
    assert "expired" in exc.value.detail.lower()


@pytest.mark.asyncio
async def test_verify_rejects_wrong_token():
    actor = _actor("owner")
    future = (datetime.now(timezone.utc) + timedelta(minutes=2)).isoformat()
    claim_row = MagicMock()
    claim_row.data = [{
        "id": "c1",
        "status": "approved",
        "item_id": "i1",
        "current_qr_token": "real-tok",
        "qr_expires_at": future,
        "items": {"user_id": "owner"},
    }]
    actor["supabase"].table.return_value.select.return_value.eq.return_value.execute.return_value = claim_row

    with pytest.raises(HTTPException) as exc:
        await QrService.verify_and_complete_handover("c1", actor, "wrong")
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_generate_qr_route_requires_auth(client):
    r = await client.post("/claims/some-id/generate_qr")
    assert r.status_code == 401