"""
Custom Channels auth middleware.

The REST API authenticates exclusively with SimpleJWT (see settings.REST_FRAMEWORK),
but Channels' default AuthMiddlewareStack only understands Django session cookies.
Browsers cannot attach an Authorization header to a WebSocket handshake, so with
only AuthMiddlewareStack in place scope['user'] is always AnonymousUser for every
WebSocket connection opened by the SPA - both the chat and notification consumers
silently reject the connection (or never join the right group), even though the
frontend already sends the JWT as a ?token=... query parameter (see useChat.js).
This middleware reads that token and resolves the real user from it.
"""
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.contrib.auth.models import AnonymousUser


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
        query_params = parse_qs(scope.get('query_string', b'').decode())
        token = query_params.get('token', [None])[0]

        scope['user'] = await get_user_from_token(token) if token else AnonymousUser()

        return await super().__call__(scope, receive, send)
