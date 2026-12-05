import pytest
from pydantic import ValidationError

from app.config import Settings


def test_google_credentials_are_optional_and_secret_is_masked():
    config = Settings()
    assert not config.google_auth_enabled
    assert config.google_callback_url == "http://localhost:25173/api/auth/google/callback"
    configured = Settings(google_client_id="test-client", google_client_secret="private-test-secret")
    assert configured.google_auth_enabled
    assert "private-test-secret" not in repr(configured)


@pytest.mark.parametrize("origin", ["http://example.com", "http://localhost.evil.test",
    "https://user:password@example.com", "https://example.com/path", "https://example.com?x=1",
    "https://example.com#x", "ftp://localhost", "http://localhost:0"])
def test_unsafe_auth_origin_is_rejected(origin):
    with pytest.raises(ValidationError):
        Settings(auth_public_origin=origin)


def test_production_requires_https_and_secure_cookie():
    with pytest.raises(ValidationError):
        Settings(auth_mode="production")
    with pytest.raises(ValidationError):
        Settings(auth_public_origin="https://example.com", auth_mode="production")
    config = Settings(auth_public_origin="https://example.com", auth_mode="production", auth_cookie_secure=True)
    assert config.google_callback_url == "https://example.com/api/auth/google/callback"
    assert config.auth_session_cookie == "__Host-ashen_session"


def test_callback_cannot_point_to_another_site_or_route():
    with pytest.raises(ValidationError):
        Settings(google_redirect_uri="https://other.example/callback")


def test_discord_credentials_are_optional_masked_and_callback_is_fixed():
    config = Settings()
    assert not config.discord_auth_enabled
    assert config.discord_callback_url == 'http://localhost:25173/api/auth/discord/callback'
    config = Settings(discord_client_id='test-client', discord_client_secret='private-discord')
    assert config.discord_auth_enabled and 'private-discord' not in repr(config)
    with pytest.raises(ValidationError):
        Settings(discord_redirect_uri='http://localhost:25173/api/auth/google/callback')
