"""
ASGI config for servicehub_backend project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/5.0/howto/deployment/asgi/
"""

import os

from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'servicehub_backend.settings')

django_asgi_app = get_asgi_application()

# Import chat routing after Django app is initialized
from chat.routing import websocket_urlpatterns as chat_websocket_urlpatterns
from notifications.routing import websocket_urlpatterns as notification_websocket_urlpatterns
from servicehub_backend.channels_middleware import (
    JWTAuthMiddleware,
    WebSocketDebugMiddleware,
    DebugOriginValidator,
)

combined_websocket_urlpatterns = chat_websocket_urlpatterns + notification_websocket_urlpatterns

print("=" * 60)
print("ASGI APPLICATION LOADED")
print(f"  WebSocket routes registered: {len(combined_websocket_urlpatterns)}")
for route in combined_websocket_urlpatterns:
    print(f"    -> {route.pattern}")
print(f"  Daphne in INSTALLED_APPS: True (runserver uses ASGI)")
print("=" * 60)

# Pipeline: DebugMiddleware → OriginValidator → JWTAuth → URLRouter → Consumer
# DebugOriginValidator logs the origin check result, then delegates to the
# real OriginValidator (from channels.security.websocket).
application = ProtocolTypeRouter({
    "http": django_asgi_app,
    "websocket": WebSocketDebugMiddleware(
        DebugOriginValidator(
            JWTAuthMiddleware(
                URLRouter(combined_websocket_urlpatterns)
            )
        )
    ),
})
