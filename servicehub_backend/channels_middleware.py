"""
Custom Channels auth middleware + debug instrumentation.

The REST API authenticates exclusively with SimpleJWT (see settings.REST_FRAMEWORK),
but Channels' default AuthMiddlewareStack only understands Django session cookies.
Browsers cannot attach an Authorization header to a WebSocket handshake, so with
only AuthMiddlewareStack in place scope['user'] is always AnonymousUser for every
WebSocket connection opened by the SPA - both the chat and notification consumers
silently reject the connection (or never join the right group), even though the
frontend already sends the JWT as a ?token=... query parameter (see useChat.js).
This middleware reads that token and resolves the real user from it.
"""
import traceback
from urllib.parse import parse_qs, urlparse

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from channels.security.websocket import OriginValidator
from django.contrib.auth.models import AnonymousUser
from django.conf import settings


# ---------------------------------------------------------------------------
# Debug middleware — wraps the entire WebSocket pipeline
# ---------------------------------------------------------------------------
class WebSocketDebugMiddleware(BaseMiddleware):
    """Outermost layer: prints the raw scope before any processing."""

    async def __call__(self, scope, receive, send):
        if scope.get("type") == "websocket":
            headers = dict(scope.get("headers", []))
            print("=" * 60)
            print("WS_DEBUG [1/4] WebSocketDebugMiddleware ENTRY")
            print(f"  scope type      : {scope.get('type')}")
            print(f"  path            : {scope.get('path')}")
            print(f"  query_string    : {scope.get('query_string')}")
            print(f"  origin header   : {headers.get(b'origin', b'<MISSING>')}")
            print(f"  host header     : {headers.get(b'host', b'<MISSING>')}")
            print(f"  subprotocols    : {scope.get('subprotocols')}")
            print(f"  headers count   : {len(scope.get('headers', []))}")
            for k, v in scope.get("headers", []):
                print(f"    {k!r}: {v!r}")
            print("=" * 60)
        return await super().__call__(scope, receive, send)


# ---------------------------------------------------------------------------
# Debug origin validator — wraps AllowedHostsOriginValidator and logs result
# ---------------------------------------------------------------------------
class DebugOriginValidator:
    """Wraps OriginValidator to log whether origin is accepted or rejected."""

    def __init__(self, app):
        self.app = app
        # Build the real validator (same logic as AllowedHostsOriginValidator)
        allowed_hosts = settings.ALLOWED_HOSTS
        if settings.DEBUG and not allowed_hosts:
            allowed_hosts = ["localhost", "127.0.0.1", "[::1]"]
        self._validator = OriginValidator(app, allowed_hosts)
        self._allowed_hosts = allowed_hosts

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "websocket":
            return await self._validator(scope, receive, send)

        # Extract origin header manually for logging
        parsed_origin = None
        origin_header = None
        for header_name, header_value in scope.get("headers", []):
            if header_name == b"origin":
                origin_header = header_value.decode("latin1")
                try:
                    parsed_origin = urlparse(origin_header)
                except Exception:
                    pass

        print("=" * 60)
        print("WS_DEBUG [2/4] DebugOriginValidator")
        print(f"  origin header   : {origin_header!r}")
        print(f"  parsed_origin   : {parsed_origin}")
        if parsed_origin:
            print(f"  origin.hostname : {parsed_origin.hostname}")
            print(f"  origin.port     : {parsed_origin.port}")
            print(f"  origin.scheme   : {parsed_origin.scheme}")
        print(f"  allowed_hosts   : {self._allowed_hosts}")

        # Replicate the valid_origin check for logging
        if parsed_origin is None:
            if "*" not in self._allowed_hosts:
                print("  RESULT: REJECTED (no Origin header, no wildcard)")
                print("=" * 60)
                # Let the real validator handle it (it will deny)
                return await self._validator(scope, receive, send)
            else:
                print("  RESULT: ALLOWED (wildcard)")
                print("=" * 60)
                return await self._validator(scope, receive, send)

        # Try to replicate the match for logging (best-effort, never blocks)
        try:
            from channels.utils import is_same_domain
            matched = False
            for pattern in self._allowed_hosts:
                if pattern == "*":
                    matched = True
                    break
                pp = urlparse(pattern.lower())
                if not pp.scheme:
                    pattern_hostname = urlparse("//" + pattern).hostname or pattern
                    if is_same_domain(parsed_origin.hostname, pattern_hostname):
                        matched = True
                        break
                else:
                    origin_port = parsed_origin.port or (80 if parsed_origin.scheme in ("http", "ws") else 443 if parsed_origin.scheme in ("https", "wss") else None)
                    pattern_port = pp.port or (80 if pp.scheme in ("http", "ws") else 443 if pp.scheme in ("https", "wss") else None)
                    if pp.scheme == parsed_origin.scheme and origin_port == pattern_port and is_same_domain(parsed_origin.hostname, pp.hostname):
                        matched = True
                        break
            print(f"  RESULT: {'ALLOWED' if matched else 'REJECTED'} (debug match)")
        except Exception as e:
            print(f"  RESULT: unable to replicate match ({e})")
        print("=" * 60)

        return await self._validator(scope, receive, send)


# ---------------------------------------------------------------------------
# JWT auth middleware — authenticates WebSocket from ?token= query param
# ---------------------------------------------------------------------------
@database_sync_to_async
def get_user_from_token(token):
    from django.contrib.auth import get_user_model
    from rest_framework_simplejwt.exceptions import TokenError
    from rest_framework_simplejwt.tokens import AccessToken

    User = get_user_model()
    try:
        validated_token = AccessToken(token)
        return User.objects.get(pk=validated_token['user_id'])
    except (TokenError, KeyError, User.DoesNotExist):
        return AnonymousUser()


class JWTAuthMiddleware(BaseMiddleware):
    """Authenticate WebSocket connections using a SimpleJWT access token
    passed as a `token` query string parameter."""

    async def __call__(self, scope, receive, send):
        print("=" * 60)
        print("WS_DEBUG [3/4] JWTAuthMiddleware")
        query_params = parse_qs(scope.get('query_string', b'').decode())
        token = query_params.get('token', [None])[0]
        print(f"  token (first 40) : {token[:40] if token else '<NONE>'}")

        try:
            scope['user'] = await get_user_from_token(token) if token else AnonymousUser()
            user = scope['user']
            print(f"  resolved user    : {user} (pk={getattr(user, 'pk', None)}, auth={user.is_authenticated})")
        except Exception as exc:
            print(f"  EXCEPTION        : {exc}")
            traceback.print_exc()
            scope['user'] = AnonymousUser()

        print("=" * 60)
        return await super().__call__(scope, receive, send)
