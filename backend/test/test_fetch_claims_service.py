from app.service.fetch_claims_details_service import FetchClaimsDetailsService as S

def test_unread_no_messages():
    assert S._check_has_unread([], "2026-01-01T00:00:00Z") is False

def test_unread_no_last_read():
    assert S._check_has_unread(
        [{"created_at": "2026-01-02T00:00:00Z"}], None
    ) is True

def test_unread_newer_message():
    assert S._check_has_unread(
        [{"created_at": "2026-01-02T00:00:00Z"}],
        "2026-01-01T00:00:00Z",
    ) is True

def test_unread_all_read():
    assert S._check_has_unread(
        [{"created_at": "2026-01-01T00:00:00Z"}],
        "2026-01-02T00:00:00Z",
    ) is False