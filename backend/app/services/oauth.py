"""Shared OAuth error contract; provider details must never reach the browser."""


class OAuthError(Exception):
    pass
