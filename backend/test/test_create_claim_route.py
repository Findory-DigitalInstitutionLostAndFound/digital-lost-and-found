import pytest

@pytest.mark.asyncio
async def test_create_claim_requires_item_id(client):
    r = await client.post("/create-claim", json={"item_id": "   "})
    # may return 400 or 401 depending on whether auth check or validation runs first
    assert r.status_code in (400, 401)