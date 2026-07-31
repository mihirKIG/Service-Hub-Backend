from django.conf import settings
from rest_framework import serializers


class ChatHistoryMessageSerializer(serializers.Serializer):
    """A single prior turn from the client-side (localStorage) conversation."""
    role = serializers.ChoiceField(choices=["user", "assistant"])
    content = serializers.CharField(max_length=8000, allow_blank=False, trim_whitespace=True)


class AIChatRequestSerializer(serializers.Serializer):
    """Payload for POST /api/ai-chat/chat/."""
    message = serializers.CharField(max_length=4000, allow_blank=False, trim_whitespace=True)
    history = ChatHistoryMessageSerializer(many=True, required=False, default=list)

    def validate_history(self, value):
        # Defensive trim in case a caller sends more than the configured
        # context window (the frontend already trims before sending).
        max_messages = settings.AI_CHAT_MAX_HISTORY_EXCHANGES * 2
        if len(value) > max_messages:
            return value[-max_messages:]
        return value
