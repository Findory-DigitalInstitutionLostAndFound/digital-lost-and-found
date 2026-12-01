import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from fastapi import HTTPException, BackgroundTasks

from app.service.create_claim_service import CreateClaimService


def _item(**overrides):
    base = {
        "id": "item-1",
        "user_id": "owner-1",
        "guest_id": None,
        "item_type": "found",
        "title": "Laptop",
    }
    base.update(overrides)
    return base


def _actor(auth_type="user", actor_id="claimant-1"):
    return {
        "auth_type": auth_type,
        "actor_id": actor_id,
        "supabase": MagicMock(),
    }


@pytest.mark.asyncio
async def test_claim_item_not_found():
    actor = _actor()
    actor["supabase"].table.return_value.select.return_value.eq.return_value.execute.return_value = MagicMock(data=[])

    with pytest.raises(HTTPException) as exc:
        await CreateClaimService.process_claim(
            "missing", actor, None, None, BackgroundTasks()
        )
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_cannot_claim_own_item_as_user():
    actor = _actor(actor_id="owner-1")
    actor["supabase"].table.return_value.select.return_value.eq.return_value.execute.return_value = MagicMock(
        data=[_item(user_id="owner-1")]
    )

    with pytest.raises(HTTPException) as exc:
        await CreateClaimService.process_claim(
            "item-1", actor, None, None, BackgroundTasks()
        )
    assert exc.value.status_code == 400
    assert "own item" in exc.value.detail.lower()


@pytest.mark.asyncio
async def test_cannot_claim_lost_item():
    actor = _actor()
    actor["supabase"].table.return_value.select.return_value.eq.return_value.execute.return_value = MagicMock(
        data=[_item(item_type="lost")]
    )

    with pytest.raises(HTTPException) as exc:
        await CreateClaimService.process_claim(
            "item-1", actor, None, None, BackgroundTasks()
        )
    assert exc.value.status_code == 400
    assert "lost" in exc.value.detail.lower()


@pytest.mark.asyncio
async def test_duplicate_pending_claim():
    actor = _actor()
    sb = actor["supabase"]

    # fetch item returns a valid item
    item_result = MagicMock(data=[_item()])
    # duplicate claim check returns a pending claim
    dup_result = MagicMock(data=[{"id": "claim-existing"}])

    table = sb.table.return_value
    # select().eq().execute() for item
    table.select.return_value.eq.return_value.execute.return_value = item_result
    # claims chain: select.eq.eq.execute
    table.select.return_value.eq.return_value.eq.return_value.execute.return_value = dup_result

    with pytest.raises(HTTPException) as exc:
        await CreateClaimService.process_claim(
            "item-1", actor, None, None, BackgroundTasks()
        )
    assert exc.value.status_code == 400
    assert "already" in exc.value.detail.lower()


@pytest.mark.asyncio
async def test_fallback_questions_when_ai_unavailable():
    questions = await CreateClaimService.generate_verification_questions(
        item=_item(),
        supabase=MagicMock(),
        gemini_client=None,
        openrouter_client=None,
    )
    assert len(questions) == 5
    assert all(isinstance(q, str) for q in questions)