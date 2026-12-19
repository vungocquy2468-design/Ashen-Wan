"""Opaque browser sessions and OAuth login transactions; no email or provider tokens stored."""
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import re
from secrets import token_urlsafe
from typing import Literal

from sqlalchemy.engine import Engine

from app.config import settings
from app.services import discord_oauth, google_oauth
from app.services.oauth import OAuthError
from app.storage.postgres import accounts
from app.storage.redis import oauth_state

TOKEN = re.compile(r"[A-Za-z0-9_-]{43}\Z")
Provider = Literal['google', 'discord']


def login_enabled(provider: Provider) -> bool:
    return settings.google_auth_enabled if provider == 'google' else settings.discord_auth_enabled


def valid_token(value: str | None) -> bool:
    return isinstance(value, str) and TOKEN.fullmatch(value) is not None


def token_hash(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def csrf_token(token: str) -> str:
    return sha256(("csrf:" + token).encode()).hexdigest()


def start_login(provider: Provider = 'google') -> tuple[str, str]:
    state, browser, nonce, verifier = (token_urlsafe(32) for _ in range(4))
    url = (google_oauth.authorization_url(state, nonce, verifier) if provider == 'google'
           else discord_oauth.authorization_url(state, verifier))
    oauth_state.save(state, token_hash(browser), nonce, verifier, provider=provider)
    return url, browser


def finish_login(engine: Engine, state: str, browser: str | None, code: str | None,
                 error: str | None, previous: str | None, *, provider: Provider = 'google',
                 issuer: str | None = None) -> str:
    if not valid_token(state) or not valid_token(browser):
        raise OAuthError("invalid")
    flow = oauth_state.consume(state, token_hash(browser), provider=provider)
    if not flow:
        raise OAuthError("invalid")
    if provider == 'discord' and issuer != discord_oauth.ISSUER:
        raise OAuthError('invalid')
    if error:
        raise OAuthError("cancelled" if error == "access_denied" else "invalid")
    if not code or len(code) > 4096:
        raise OAuthError("invalid")
    profile = (google_oauth.identity_from_code(code, flow['nonce'], flow['verifier']) if provider == 'google'
               else discord_oauth.identity_from_code(code, flow['verifier']))
    raw = token_urlsafe(32)
    expires = datetime.now(UTC) + timedelta(seconds=settings.auth_session_ttl_seconds)
    # Provider HTTP completes before acquiring a DB connection. Commit before returning the cookie.
    with engine.begin() as connection:
        user = accounts.upsert_user(connection, provider, profile)
        accounts.add_session(connection, token_hash(raw), user["user_id"], expires)
        if valid_token(previous):
            accounts.remove_session(connection, token_hash(previous))
    return raw


def account_role(provider: str | None, subject: str | None) -> Literal['user', 'admin']:
    return ('admin' if settings.admin_discord_ids and provider == 'discord'
            and subject in settings.admin_discord_ids.split(',') else 'user')


def current_user(engine: Engine, raw: str | None) -> dict | None:
    if not valid_token(raw):
        return None
    with engine.connect() as connection:
        user = accounts.session_user(connection, token_hash(raw))
    if user:
        provider = user.pop("provider", None)
        subject = user.pop("provider_user_id", None)
        # Resolve on every request so removing an ID also revokes existing sessions.
        user["role"] = account_role(provider, subject)
        user["user_id"] = str(user["user_id"])
    return user


def discord_chat_account(engine: Engine, subject: str) -> dict | None:
    """Look up an existing web account for a verified Discord bot interaction."""
    with engine.connect() as connection:
        return accounts.discord_user(connection, subject)


def logout(engine: Engine, raw: str | None) -> None:
    if valid_token(raw):
        with engine.begin() as connection:
            accounts.remove_session(connection, token_hash(raw))
