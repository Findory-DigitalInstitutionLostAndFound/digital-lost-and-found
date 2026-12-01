import io
from unittest.mock import AsyncMock, MagicMock, patch

import cv2
import numpy as np
import pytest
from fastapi import HTTPException, UploadFile
from fastapi.testclient import TestClient

from app.service.admin_service import AdminService
from app.service.create_items_service import CreateItemsService
from app.service.image_redaction_service import redact_sensitive_areas
from app.service.sensitive_data_service import is_sensitive_text
from app.service.update_claims_service import UpdateClaimsService


def _make_dummy_image_bytes(width: int = 300, height: int = 200, color=(200, 200, 200)) -> bytes:
    # Create a simple synthetic JPEG image in memory for testing.
    img = np.full((height, width, 3), color, dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


# Authorization, roles and custody checks beyond simple 401/403, using synthetic test data only (no real personal data).

@pytest.mark.asyncio
async def test_claimant_cannot_update_claim_status_to_approved():
    # A claimant is not the owner/service-admin, so they should not be allowed to approve a claim.
    claim = {"id": "11111111-1111-1111-1111-111111111111", "claimant_user_id": "user-claimant", "status": "pending"}
    item = {
        "user_id": "user-owner",
        "guest_id": None,
        "item_type": "found",
        "drop_off_location": None,
        "custody_status": "with_finder",
    }
    actor = {"auth_type": "user", "actor_id": "user-claimant", "access_token": "tok", "supabase": MagicMock()}

    with patch("app.service.update_claims_service.get_admin_supabase_client", return_value=MagicMock()), \
         patch.object(UpdateClaimsService, "_load_claim_with_item", return_value=(claim, item)):
        with pytest.raises(Exception) as exc:
            await UpdateClaimsService.update_claim_status(claim["id"], actor, "approved")
        assert "unauthorized" in str(exc.value).lower()

@pytest.mark.asyncio
async def test_original_finder_cannot_approve_after_service_point_dropoff():
    # Once custody moves to a service point, the original finder loses owner control.
    claim = {"id": "11111111-1111-1111-1111-111111111111", "claimant_user_id": "user-claimant", "service_point": "Linnanmaa service point"}
    item = {
        "user_id": "user-finder",
        "guest_id": None,
        "item_type": "found",
        "drop_off_location": "Linnanmaa service point",
        "custody_status": "available_for_pickup",
    }
    actor = {"auth_type": "user", "actor_id": "user-finder", "access_token": "tok", "supabase": MagicMock()}

    with patch("app.service.update_claims_service.get_admin_supabase_client", return_value=MagicMock()), \
         patch.object(UpdateClaimsService, "_load_claim_with_item", return_value=(claim, item)), \
         patch.object(UpdateClaimsService, "_get_admin_profile", return_value={"uni_role": "user", "service_point": None}):
        with pytest.raises(Exception) as exc:
            await UpdateClaimsService.update_claim_status(claim["id"], actor, "approved")
        assert "unauthorized" in str(exc.value).lower()


@pytest.mark.asyncio
async def test_wrong_service_point_admin_cannot_manage_claim():
    # An admin assigned to Kontinkangas should not act as owner for a Linnanmaa item in custody.
    claim = {"id": "claim-2", "claimant_user_id": "user-claimant", "service_point": "Linnanmaa service point"}
    item = {
        "user_id": "user-owner",
        "guest_id": None,
        "item_type": "found",
        "drop_off_location": "Linnanmaa service point",
        "custody_status": "available_for_pickup",
    }
    actor = {"auth_type": "user", "actor_id": "admin-other", "access_token": "tok", "supabase": MagicMock()}

    with patch.object(UpdateClaimsService, "_load_claim_with_item", return_value=(claim, item)), \
         patch.object(
             UpdateClaimsService,
             "_get_admin_profile",
             return_value={"uni_role": "admin", "service_point": "Kontinkangas service point"},
         ):
        with pytest.raises(Exception) as exc:
            await UpdateClaimsService.update_claim_status("claim-2", actor, "approved")
        assert "unauthorized" in str(exc.value).lower()


@pytest.mark.asyncio
async def test_campus_admin_cannot_assign_admin_roles():
    # Only super_admin can assign admin roles; normal admin gets 403.
    profile = MagicMock()
    profile.data = {"uni_role": "admin"}

    with patch("app.service.admin_service.get_user_supabase_client") as mock_user:
        mock_user.return_value.table.return_value.select.return_value.eq.return_value.single.return_value.execute.return_value = profile

        payload = MagicMock()
        payload.admins = []
        with pytest.raises(HTTPException) as exc:
            await AdminService.assign_admin_role("tok", "admin-1", payload)
        assert exc.value.status_code == 403


# input and file upload validation tests (synthetic data only, no real personal data).

@pytest.mark.asyncio
async def test_upload_original_image_rejects_disguised_non_image():
    # Even if a file is named .jpg, a non-image content_type must be rejected.
    fake_file = MagicMock(spec=UploadFile)
    fake_file.filename = "fake.jpg"
    fake_file.content_type = "application/octet-stream"
    fake_file.read = AsyncMock(return_value=b"not an image")

    with pytest.raises(HTTPException) as exc:
        await CreateItemsService.upload_original_image(fake_file, "fake-token")
    assert exc.value.status_code == 400
    assert "invalid file type" in exc.value.detail.lower()


@pytest.mark.asyncio
async def test_upload_original_image_accepts_valid_jpeg():
    # Valid JPEG bytes under 5 MB upload cleanly and return a public URL.
    img_bytes = _make_dummy_image_bytes()
    fake_file = MagicMock(spec=UploadFile)
    fake_file.filename = "backpack.jpg"
    fake_file.content_type = "image/jpeg"
    fake_file.read = AsyncMock(return_value=img_bytes)

    mock_sb = MagicMock()
    mock_sb.storage.from_.return_value.get_public_url.return_value = "https://example.test/cleaned/test.jpg"

    with patch("app.service.create_items_service.get_user_supabase_client", return_value=mock_sb):
        res = await CreateItemsService.upload_original_image(fake_file, "fake-token")

    assert res["public_url"] == "https://example.test/cleaned/test.jpg"
    mock_sb.storage.from_.assert_called_with("original_images")


def test_create_items_endpoint_rejects_invalid_mode():
    # Posting an invalid mode (not 'found' or 'lost') should return 400.
    from main import app
    from app.api.deps import get_current_user

    app.dependency_overrides[get_current_user] = lambda: {"sub": "user-1"}
    try:
        client = TestClient(app)
        resp = client.post(
            "/create-items",
            cookies={"access_token": "dummy-token"},
            data={
                "title": "Blue bottle",
                "description": "Steel water bottle",
                "category": "Other",
                "location": "Linnanmaa",
                "date_found": "2026-11-20",
                "mode": "invalid_mode",
            },
        )
        assert resp.status_code == 400
    finally:
        app.dependency_overrides.clear()


# privacy and redaction tests (synthetic data only, no real personal data).

def test_sensitive_text_detects_synthetic_hetu_and_phone():
    # Test sensitive text rules on synthetic test strings (never real personal data).
    fake_analyzer = MagicMock()
    fake_analyzer.analyze.return_value = []  # test regex & rule checks directly

    # Synthetic HETU format test (example pattern only)
    assert is_sensitive_text("HETU 010190-123A", fake_analyzer) is True
    # Phone-like number token test
    assert is_sensitive_text("Call +358401234567", fake_analyzer) is True
    # Normal non-sensitive item description
    assert is_sensitive_text("black", fake_analyzer) is False


def test_redact_sensitive_areas_masks_detected_text_region():
    # Verify that when OCR detects sensitive text, a black box is drawn over that region.
    img_bytes = _make_dummy_image_bytes(width=400, height=300, color=(220, 220, 220))

    # Fake OCR result returning a bounding box around synthetic sensitive text
    bbox = [[50, 50], [180, 50], [180, 90], [50, 90]]
    fake_reader = MagicMock()
    fake_reader.readtext.return_value = [(bbox, "010190-123A", 0.95)]

    fake_analyzer = MagicMock()
    fake_analyzer.analyze.return_value = []

    with patch("app.service.image_redaction_service.is_sensitive_text", return_value=True):
        redacted_bytes = redact_sensitive_areas(
            img_bytes=img_bytes,
            reader=fake_reader,
            analyzer=fake_analyzer,
            force_redact_all_text=False,
        )

    assert len(redacted_bytes) > 0
    arr = np.frombuffer(redacted_bytes, np.uint8)
    decoded = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    assert decoded is not None
    # Check center of the redacted box (x=115, y=70) is dark/black
    b, g, r = decoded[70, 115]
    assert int(b) + int(g) + int(r) < 30


def test_redact_sensitive_areas_force_redact_all_text():
    # When force_redact_all_text=True (e.g., IDs/high-value items), detected text is masked.
    img_bytes = _make_dummy_image_bytes(width=400, height=300, color=(220, 220, 220))
    bbox = [[60, 60], [160, 60], [160, 95], [60, 95]]
    fake_reader = MagicMock()
    fake_reader.readtext.return_value = [(bbox, "Card", 0.9)]
    fake_analyzer = MagicMock()

    redacted_bytes = redact_sensitive_areas(
        img_bytes=img_bytes,
        reader=fake_reader,
        analyzer=fake_analyzer,
        force_redact_all_text=True,
    )

    arr = np.frombuffer(redacted_bytes, np.uint8)
    decoded = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    b, g, r = decoded[75, 100]
    assert int(b) + int(g) + int(r) < 30


@pytest.mark.asyncio
async def test_background_redaction_falls_back_safely_when_ai_fails():
    # If text analysis raises an error, fallback should use generic description and mark sensitive=True.
    mock_admin_sb = MagicMock()
    update_chain = mock_admin_sb.table.return_value.update.return_value.eq.return_value

    with patch("app.service.create_items_service.analyze_text_for_sensitive_data", side_effect=RuntimeError("API down")), \
         patch("app.service.create_items_service.get_admin_supabase_client", return_value=mock_admin_sb):
        await CreateItemsService.process_redaction_in_background(
            item_id="item-123",
            mode="found",
            description="Wallet with fake ID 010190-123A",
            category="Wallet",
            image_bytes=None,
            original_image_url=None,
            access_token="tok",
            analyzer=MagicMock(),
            gemini_client=None,
            openrouter_client=None,
            ocr_reader=None,
        )

    update_payload = mock_admin_sb.table.return_value.update.call_args[0][0]
    assert update_payload["has_sensitive_data"] is True
    assert "pending privacy check" in update_payload["public_description"].lower()
    assert update_payload["blurred_image_url"] is None
    update_chain.execute.assert_called_once()