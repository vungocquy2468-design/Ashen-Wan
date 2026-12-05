"""Google OIDC boundary: fixed endpoints, verified tokens, minimal profile output."""
from urllib.parse import urlsplit

from authlib.common.errors import AuthlibBaseError
from authlib.integrations.httpx_client import OAuth2Client
from httpx2 import Client, HTTPError
from joserfc import jwt
from joserfc.errors import JoseError
from joserfc.jwk import KeySet

from app.config import settings
from app.services.oauth import OAuthError

AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
ISSUERS = ("https://accounts.google.com", "accounts.google.com")


class GoogleOAuthError(OAuthError):
    pass


def _client() -> OAuth2Client:
    return OAuth2Client(client_id=settings.google_client_id,
                        client_secret=settings.google_client_secret.get_secret_value(),
                        scope="openid profile", redirect_uri=settings.google_callback_url,
                        code_challenge_method="S256", token_endpoint_auth_method="client_secret_post",
                        timeout=10, trust_env=False, follow_redirects=False)


def authorization_url(state: str, nonce: str, verifier: str) -> str:
    with _client() as client:
        url, _ = client.create_authorization_url(AUTHORIZE_URL, state=state, nonce=nonce,
                                                code_verifier=verifier, prompt="select_account")
        return url


def _avatar(value: object) -> str | None:
    if not isinstance(value, str) or len(value) > 2048:
        return None
    try:
        url = urlsplit(value)
        if (url.scheme == "https" and url.hostname in {f"lh{i}.googleusercontent.com" for i in range(3, 7)}
                and not url.username and not url.password and url.port in {None, 443} and not url.fragment):
            return value
    except ValueError:
        pass
    return None


def identity_from_code(code: str, nonce: str, verifier: str) -> dict[str, str | None]:
    try:
        with _client() as client:
            tokens = client.fetch_token(TOKEN_URL, grant_type="authorization_code", code=code,
                                        code_verifier=verifier)
        encoded = tokens.get("id_token")
        if not isinstance(encoded, str) or len(encoded) > 16384:
            raise GoogleOAuthError("invalid")
        # Fetch keys without the user's access token; never follow token-controlled jku URLs.
        with Client(timeout=10, trust_env=False, follow_redirects=False) as client:
            response = client.get(JWKS_URL)
            response.raise_for_status()
        keys = KeySet.import_key_set(response.json())
        claims = jwt.decode(encoded, keys, algorithms=["RS256"]).claims
        jwt.JWTClaimsRegistry(leeway=30,
            iss={"essential": True, "values": list(ISSUERS)},
            aud={"essential": True, "value": settings.google_client_id},
            exp={"essential": True}, iat={"essential": True}, sub={"essential": True},
            nonce={"essential": True, "value": nonce}).validate(claims)
        if claims["iss"] not in ISSUERS or claims["nonce"] != nonce:
            raise GoogleOAuthError("invalid")
        audience = claims["aud"]
        if (claims.get("azp", settings.google_client_id) != settings.google_client_id
                or isinstance(audience, list) and len(audience) > 1 and "azp" not in claims):
            raise GoogleOAuthError("invalid")
        subject = claims["sub"]
        if not isinstance(subject, str) or not subject.strip() or len(subject) > 255:
            raise GoogleOAuthError("invalid")
        name = claims.get("name")
        name = "".join(char for char in name if char.isprintable()).strip() if isinstance(name, str) else ""
        return {"provider_user_id": subject, "display_name": name[:100] or "Ashen One",
                "avatar_url": _avatar(claims.get("picture"))}
    except HTTPError:
        raise GoogleOAuthError("unavailable") from None
    except (AuthlibBaseError, JoseError, ValueError, KeyError, TypeError):
        raise GoogleOAuthError("invalid") from None
