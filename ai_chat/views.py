import logging

from django.conf import settings
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import AIChatRequestSerializer
from .services import (
    OllamaResponseError,
    OllamaTimeoutError,
    OllamaUnavailableError,
    get_ai_reply,
)

logger = logging.getLogger(__name__)


class AIChatView(APIView):
    """
    Public, unauthenticated AI chat endpoint.

    No login/signup required — this is intentionally open (no JWT, session,
    or CSRF checks) so the ServiceHub AI widget works for anonymous visitors.
    Proxies the conversation to a locally running Ollama model.
    """
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = AIChatRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid request.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user_message = serializer.validated_data["message"]
        history = serializer.validated_data["history"]

        messages = [{"role": "system", "content": settings.AI_CHAT_SYSTEM_PROMPT}]
        messages.extend({"role": item["role"], "content": item["content"]} for item in history)
        messages.append({"role": "user", "content": user_message})

        try:
            reply = get_ai_reply(messages)
        except OllamaUnavailableError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except OllamaTimeoutError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_504_GATEWAY_TIMEOUT)
        except OllamaResponseError as exc:
            logger.error("AI chat request failed: %s", exc)
            return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        return Response(
            {"reply": reply, "model": settings.OLLAMA_MODEL},
            status=status.HTTP_200_OK,
        )
