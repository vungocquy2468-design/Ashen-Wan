"""Real Authlib client with HTTP-only fixtures; no Discord/OpenAI network calls."""
from urllib.parse import parse_qs, urlsplit

import httpx2
from pydantic import SecretStr
import pytest

from app.services import discord_oauth as discord


@pytest.fixture
def provider(monkeypatch):
    monkeypatch.setattr(discord.settings, 'discord_client_id', 'test-client')
    monkeypatch.setattr(discord.settings, 'discord_client_secret', SecretStr('private-secret'))
    requests = []
    original = discord.OAuth2Client

    def install(profile=None, tokens=None, status=200):
        def respond(request):
            requests.append(request)
            if str(request.url) == discord.TOKEN_URL:
                return httpx2.Response(status, json=tokens if tokens is not None else {
                    'access_token': 'private-access', 'token_type': 'Bearer', 'scope': 'identify',
                    'refresh_token': 'private-refresh', 'expires_in': 600})
            assert str(request.url) == discord.USER_URL
            assert request.headers['authorization'] == 'Bearer private-access'
            return httpx2.Response(200, json=profile if profile is not None else {
                'id': '9007199254740993', 'username': 'ashen', 'global_name': 'Ashen Discord',
                'avatar': 'a_' + 'a' * 32, 'email': 'never-store@example.test', 'role': 'admin'})
        transport = httpx2.MockTransport(respond)
        monkeypatch.setattr(discord, 'OAuth2Client', lambda **kw: original(transport=transport, **kw))
    return install, requests


def test_authorization_requests_only_identify_and_pkce(provider):
    install, requests = provider
    install()
    url = discord.authorization_url('state', 'v' * 43)
    query = parse_qs(urlsplit(url).query)
    assert urlsplit(url).hostname == 'discord.com'
    assert query['scope'] == ['identify'] and query['response_type'] == ['code']
    assert query['state'] == ['state'] and query['code_challenge_method'] == ['S256']
    assert query['redirect_uri'] == ['http://localhost:25173/api/auth/discord/callback']
    assert 'private-secret' not in url and not requests


def test_identity_uses_code_exchange_and_allowlists_profile(provider):
    install, requests = provider
    install()
    assert discord.identity_from_code('private-code', 'v' * 43) == {
        'provider_user_id': '9007199254740993', 'display_name': 'Ashen Discord',
        'avatar_url': 'https://cdn.discordapp.com/avatars/9007199254740993/a_' + 'a' * 32 + '.png'}
    assert len(requests) == 2 and requests[0].method == 'POST'
    form = parse_qs(requests[0].content.decode())
    assert form['code'] == ['private-code'] and form['code_verifier'] == ['v' * 43]
    assert form['redirect_uri'] == ['http://localhost:25173/api/auth/discord/callback']
    assert requests[0].headers['authorization'].startswith('Basic ')


@pytest.mark.parametrize('profile', [[], {}, {'id': 123}, {'id': ''}, {'id': '../bad'},
    {'id': '0'}, {'id': '18446744073709551616'}, {'id': '123', 'bot': True}])
def test_invalid_user_is_rejected(provider, profile):
    install, _ = provider
    install(profile=profile)
    with pytest.raises(discord.DiscordOAuthError, match='invalid'):
        discord.identity_from_code('code', 'v' * 43)


def test_missing_name_never_falls_back_to_email_and_avatar_is_not_a_url(provider):
    install, _ = provider
    install(profile={'id': '123', 'global_name': ' \n', 'username': '',
                     'email': 'private@example.test', 'avatar': 'https://evil.test/image'})
    assert discord.identity_from_code('code', 'v' * 43) == {
        'provider_user_id': '123', 'display_name': 'Ashen One', 'avatar_url': None}
    install(profile={'id': '123', 'global_name': None, 'username': ' \nPlayer\x00 '})
    assert discord.identity_from_code('code', 'v' * 43)['display_name'] == 'Player'


@pytest.mark.parametrize('tokens', [
    [], {"access_token": ["bad"]},
    {'error': 'invalid_grant', 'error_description': 'private-code private-secret'},
    {'access_token': '', 'token_type': 'Bearer', 'scope': 'identify'},
    {'access_token': 'private-access', 'token_type': 'Basic', 'scope': 'identify'},
    {'access_token': 'private-access', 'token_type': 'Bearer', 'scope': 'email'},
    {'access_token': 'private-access', 'token_type': 'Bearer', 'scope': 'identify email'},
    {'access_token': 'private-access\r\nheader', 'token_type': 'Bearer', 'scope': 'identify'},
])
def test_token_failure_never_fetches_profile_or_exposes_credentials(provider, tokens):
    install, requests = provider
    install(tokens=tokens)
    with pytest.raises(discord.DiscordOAuthError) as caught:
        discord.identity_from_code('private-code', 'v' * 43)
    assert str(caught.value) in {'invalid', 'unavailable'} and len(requests) == 1


def test_discord_rate_limit_fails_closed_without_retry(provider):
    install, requests = provider
    install(status=429, tokens={'message': 'private-provider-detail'})
    with pytest.raises(discord.DiscordOAuthError):
        discord.identity_from_code('code', 'v' * 43)
    assert len(requests) == 1
