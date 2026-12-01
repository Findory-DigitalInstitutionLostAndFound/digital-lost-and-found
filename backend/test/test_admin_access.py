import pytest

@pytest.mark.asyncio
async def test_fetch_staff_requires_auth(client):
    r = await client.get("/admin/fetch-all-staff-users")
    assert r.status_code == 401

@pytest.mark.asyncio
async def test_assign_admin_requires_auth(client):
    r = await client.post(
        "/admin/assign-admin-role",
        json={"admins": [{"user_id": "x", "email": "a@oamk.fi", "service_point": "Linnanmaa service point"}]},
    )
    assert r.status_code == 401

@pytest.mark.asyncio
async def test_dropoff_requires_auth(client):
    r = await client.post(
        "/admin/confirm-item-dropoff",
        json={"qr_token": "findory:handover:item:token"},
    )
    assert r.status_code == 401

@pytest.mark.asyncio
async def test_handover_requires_auth(client):
    r = await client.post(
        "/admin/verify_qr_handover",
        json={"qr_token": "findory:handover:claim:token"},
    )
    assert r.status_code == 401

@pytest.mark.asyncio
async def test_cleanup_requires_cron_secret(client):
    r = await client.post("/cleanup-item-images", headers={"X-Cron-Secret": "wrong"})
    assert r.status_code == 401