"""Discord OAuth boundary: identify only, fixed endpoints, no provider token persistence."""
import re

from authlib.common.errors import AuthlibBaseError
from authlib.integrations.httpx_client import OAuth2Client
from httpx2 import HTTPError

from app.config import settings
from app.services.oauth import OAuthError

AUTHORIZE_URL = 'https://discord.com/oauth2/authorize'
TOKEN_URL = 'https://discord.com/api/oauth2/token'
USER_URL = 'https://discord.com/api/v10/users/@me'
ISSUER = 'https://discord.com'


class DiscordOAuthError(OAuthError):
    pass


def _client() -> OAuth2Client:
    return OAuth2Client(client_id=settings.discord_client_id,
        client_secret=settings.discord_client_secret.get_secret_value(),
        redirect_uri=settings.discord_callback_url, scope='identify',
        code_challenge_method='S256', token_endpoint_auth_method='client_secret_basic',
        timeout=10, trust_env=False, follow_redirects=False)


def authorization_url(state: str, verifier: str) -> str:
    with _client() as client:
        url, _ = client.create_authorization_url(AUTHORIZE_URL, state=state,
                                                code_verifier=verifier, prompt='consent')
        return url


def identity_from_code(code: str, verifier: str) -> dict[str, str | None]:
    try:
        with _client() as client:
            tokens = client.fetch_token(TOKEN_URL, grant_type='authorization_code', code=code,
                                        code_verifier=verifier)
            access = tokens.get('access_token')
            if (not isinstance(access, str) or len(access) > 4096
                    or not re.fullmatch(r'[A-Za-z0-9._~+/-]+=*', access)
                    or str(tokens.get('token_type', '')).lower() != 'bearer'
                    or tokens.get('scope') != 'identify'):
                raise DiscordOAuthError('invalid')
            response = client.get(USER_URL)
            response.raise_for_status()
            profile = response.json()
        if not isinstance(profile, dict) or profile.get('bot') or profile.get('system'):
            raise DiscordOAuthError('invalid')
        subject = profile.get('id')
        if (not isinstance(subject, str) or not re.fullmatch(r'[1-9][0-9]{0,19}', subject)
                or int(subject) > 2**64 - 1):
            raise DiscordOAuthError('invalid')
        name = ''
        for value in (profile.get('global_name'), profile.get('username')):
            if isinstance(value, str):
                name = ''.join(char for char in value if char.isprintable()).strip()[:100]
                if name:
                    break
        avatar = profile.get('avatar')
        avatar_url = (f'https://cdn.discordapp.com/avatars/{subject}/{avatar}.png'
            if isinstance(avatar, str) and re.fullmatch(r'(?:a_)?[a-f0-9]{32}', avatar) else None)
        return {'provider_user_id': subject, 'display_name': name or 'Ashen One', 'avatar_url': avatar_url}
    except HTTPError:
        raise DiscordOAuthError('unavailable') from None
    except (AuthlibBaseError, ValueError, KeyError, TypeError):
        raise DiscordOAuthError('invalid') from None
