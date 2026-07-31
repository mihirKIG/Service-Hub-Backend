"""
Thin client around a locally running Ollama server (http://localhost:11434
by default). Used by the public AI Chat endpoint to get a reply from the
configured model.
"""
import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class OllamaError(Exception):
    """Base exception for Ollama integration errors."""


class OllamaUnavailableError(OllamaError):
    """Raised when the local Ollama server cannot be reached at all."""


class OllamaTimeoutError(OllamaError):
    """Raised when Ollama does not respond within the configured timeout."""


class OllamaResponseError(OllamaError):
    """Raised when Ollama responds but with an error or unexpected payload."""


def get_ai_reply(messages):
    """
    Send a full message list (system prompt + trimmed history + latest user
    message) to Ollama's /api/chat endpoint and return the assistant's
    reply text.

    `messages` is a list of {"role": "system"|"user"|"assistant", "content": str}.
    """
    url = f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/chat"
    payload = {
        "model": settings.OLLAMA_MODEL,
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": settings.OLLAMA_TEMPERATURE,
        },
    }

    try:
        response = requests.post(url, json=payload, timeout=settings.OLLAMA_TIMEOUT)
    except requests.exceptions.ConnectionError as exc:
        logger.warning("Ollama connection failed: %s", exc)
        raise OllamaUnavailableError(
            "Could not connect to the local AI server. Please make sure "
            "Ollama is running (ollama serve) and try again."
        ) from exc
    except requests.exceptions.Timeout as exc:
        logger.warning("Ollama request timed out: %s", exc)
        raise OllamaTimeoutError(
            "The AI is taking too long to respond. Please try again."
        ) from exc
    except requests.exceptions.RequestException as exc:
        logger.error("Unexpected error while contacting Ollama: %s", exc)
        raise OllamaResponseError(
            "Something went wrong while contacting the AI server."
        ) from exc

    if response.status_code == 404:
        raise OllamaResponseError(
            f"Model '{settings.OLLAMA_MODEL}' was not found on the Ollama "
            f"server. Run: ollama pull {settings.OLLAMA_MODEL}"
        )

    if not response.ok:
        logger.error("Ollama returned %s: %s", response.status_code, response.text[:500])
        raise OllamaResponseError("The AI server returned an unexpected error.")

    try:
        data = response.json()
        content = data["message"]["content"].strip()
    except (ValueError, KeyError, TypeError) as exc:
        logger.error("Unexpected Ollama response payload: %s", exc)
        raise OllamaResponseError(
            "Received an unexpected response from the AI server."
        ) from exc

    if not content:
        raise OllamaResponseError("The AI server returned an empty response.")

    return content
