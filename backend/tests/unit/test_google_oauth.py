import json
from time import time
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
from joserfc import jwt
from joserfc.jwk import RSAKey
from pydantic import SecretStr

from app.services import google_oauth as google


@pytest.fixture
def provider(monkeypatch):
    monkeypatch.setattr(google.settings, "google_client_id", "test-client")
    monkeypatch.setattr(google.settings, "google_client_secret", SecretStr("private-secret"))
    key = RSAKey.generate_key(2048, parameters={"kid": "test-key"})
    public = key.as_dict(private=False)
    claims = {"iss": "https://accounts.google.com", "aud": "test-client", "sub": "123456",
              "iat": int(time()), "exp": int(time()) + 600, "nonce": "expected-nonce",
              "name": "Ashen One", "picture": "https://lh3.googleusercontent.com/avatar",
              "email": "never-store@example.com", "role": "admin"}
    requests = []
    original_oauth, original_client = google.OAuth2Client, google.Client

    def install(changes=None, signing_key=None, token_response=None):
        token = jwt.encode({"alg": "RS256", "kid": "test-key"}, claims | (changes or {}), signing_key or key)
        def respond(request):
            requests.append(request)
            if str(request.url) == google.TOKEN_URL:
                return httpx2.Response(200, json=token_response or {"access_token": "private-access",
                    "token_type": "Bearer", "id_token": token, "refresh_token": "private-refresh"})
            assert str(request.url) == google.JWKS_URL
            assert "authorization" not in request.headers
            return httpx2.Response(200, json={"keys": [public]})
        transport = httpx2.MockTransport(respond)
        monkeypatch.setattr(google, "OAuth2Client", lambda **kwargs: original_oauth(transport=transport, **kwargs))
        monkeypatch.setattr(google, "Client", lambda **kwargs: original_client(transport=transport, **kwargs))
    return install, requests, claims


def test_authorization_uses_state_nonce_pkce_and_no_email(provider):
    install, requests, _ = provider
    install()
    url = google.authorization_url("state", "nonce", "a" * 64)
    params = parse_qs(urlsplit(url).query)
    assert params["scope"] == ["openid profile"]
    assert params["state"] == ["state"] and params["nonce"] == ["nonce"]
    assert params["code_challenge_method"] == ["S256"]
    assert params["redirect_uri"] == ["http://localhost:25173/api/auth/google/callback"]
    assert "private-secret" not in url and not requests


def test_verified_identity_is_allowlisted_and_provider_tokens_are_discarded(provider):
    install, requests, _ = provider
    install()
    identity = google.identity_from_code("private-code", "expected-nonce", "a" * 64)
    assert identity == {"provider_user_id": "123456", "display_name": "Ashen One",
                        "avatar_url": "https://lh3.googleusercontent.com/avatar"}
    assert "never-store" not in json.dumps(identity) and "admin" not in json.dumps(identity)
    form = parse_qs(requests[0].content.decode())
    assert form["code_verifier"] == ["a" * 64] and form["code"] == ["private-code"]
    assert form["client_secret"] == ["private-secret"] and len(requests) == 2


@pytest.mark.parametrize("changes", [
    {"iss": "https://attacker.example"}, {"aud": "wrong-client"}, {"nonce": "wrong-nonce"},
    {"exp": 1}, {"iat": 9999999999}, {"sub": ""}, {"sub": 123}, {"sub": "x" * 256},
    {"aud": ["test-client", "other"], "azp": "other"}, {"azp": "other"},
])
def test_invalid_claims_are_rejected(provider, changes):
    install, _, _ = provider
    install(changes)
    with pytest.raises(google.GoogleOAuthError):
        google.identity_from_code("code", "expected-nonce", "a" * 64)


def test_bad_signature_is_rejected(provider):
    install, _, _ = provider
    install(signing_key=RSAKey.generate_key(2048))
    with pytest.raises(google.GoogleOAuthError):
        google.identity_from_code("code", "expected-nonce", "a" * 64)


def test_profile_fallback_does_not_use_email_and_untrusted_avatar_is_removed(provider):
    install, _, _ = provider
    install({"name": "  ", "picture": "http://127.0.0.1/internal"})
    identity = google.identity_from_code("code", "expected-nonce", "a" * 64)
    assert identity["display_name"] == "Ashen One" and identity["avatar_url"] is None


def test_provider_error_does_not_expose_private_details(provider):
    install, _, _ = provider
    install(token_response={"error": "invalid_grant", "error_description": "private-code private-secret"})
    with pytest.raises(google.GoogleOAuthError) as caught:
        google.identity_from_code("code", "expected-nonce", "a" * 64)
    assert "private" not in str(caught.value)


@pytest.mark.parametrize('missing', ['iss', 'aud', 'exp', 'iat', 'sub', 'nonce'])
def test_missing_required_claims_are_rejected(provider, missing):
    install, _, claims = provider
    claims.pop(missing)
    install()
    with pytest.raises(google.GoogleOAuthError):
        google.identity_from_code('code', 'expected-nonce', 'a' * 64)


def test_multi_audience_without_authorized_party_is_rejected(provider):
    install, _, _ = provider
    install({'aud': ['test-client', 'other']})
    with pytest.raises(google.GoogleOAuthError):
        google.identity_from_code('code', 'expected-nonce', 'a' * 64)
