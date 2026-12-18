import json
import time

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.utils import timezone

from .models import Conversation, Membership, Message, Presence, Room

MAX_BODY = 2000
RATE_LIMIT_MESSAGES = 20
RATE_LIMIT_WINDOW_SECONDS = 10


class BaseChatConsumer(AsyncWebsocketConsumer):
    """Shared message + typing behaviour for rooms and private chats."""

    group_name = None

    async def connect(self):
        self.user = self.scope.get("user")
        if not self.user or not self.user.is_authenticated:
            await self.close(code=4401)
            return
        if not await self.authorised():
            await self.close(code=4403)
            return
        self._sent_at = []
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if getattr(self, "group_name", None):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def authorised(self):  # pragma: no cover - overridden
        return False

    async def save_message(self, body):  # pragma: no cover - overridden
        raise NotImplementedError

    async def receive(self, text_data=None, bytes_data=None):
        try:
            data = json.loads(text_data or "{}")
        except (TypeError, ValueError):
            await self.send_json({"type": "error", "error": "Invalid message."})
            return
        kind = data.get("type")
        if kind == "message":
            body = (data.get("body") or "").strip()
            if not body:
                await self.send_json({"type": "error", "error": "Message is empty."})
                return
            now = time.monotonic()
            self._sent_at = [
                t for t in self._sent_at if now - t < RATE_LIMIT_WINDOW_SECONDS
            ]
            if len(self._sent_at) >= RATE_LIMIT_MESSAGES:
                await self.send_json(
                    {"type": "error", "error": "Slow down — too many messages."}
                )
                return
            if len(body) > MAX_BODY:
                await self.send_json(
                    {"type": "error", "error": f"Message is over {MAX_BODY} characters."}
                )
                return
            self._sent_at.append(now)
            message = await self.save_message(body)
            await self.channel_layer.group_send(
                self.group_name,
                {
                    "type": "chat.message",
                    "id": message.pk,
                    "sender": self.user.username,
                    "body": message.body,
                    "created_at": message.created_at.isoformat(),
                },
            )
        elif kind == "typing":
            await self.channel_layer.group_send(
                self.group_name,
                {
                    "type": "chat.typing",
                    "sender": self.user.username,
                    "is_typing": bool(data.get("is_typing")),
                },
            )
        else:
            await self.send_json({"type": "error", "error": "Unknown event type."})

    async def chat_message(self, event):
        await self.send_json(
            {
                "type": "message",
                "id": event["id"],
                "sender": event["sender"],
                "body": event["body"],
                "created_at": event["created_at"],
            }
        )

    async def chat_typing(self, event):
        if event["sender"] == self.user.username:
            return
        await self.send_json(
            {
                "type": "typing",
                "sender": event["sender"],
                "is_typing": event["is_typing"],
            }
        )

    async def send_json(self, payload):
        await self.send(text_data=json.dumps(payload))


class RoomConsumer(BaseChatConsumer):
    @database_sync_to_async
    def authorised(self):
        slug = self.scope["url_route"]["kwargs"]["slug"]
        self.room = Room.objects.filter(slug=slug).first()
        if self.room is None:
            return False
        self.group_name = f"chat_room_{self.room.pk}"
        return Membership.objects.filter(room=self.room, user=self.user).exists()

    @database_sync_to_async
    def save_message(self, body):
        message = Message.objects.create(room=self.room, sender=self.user, body=body)
        Membership.objects.filter(room=self.room, user=self.user).update(
            last_read_at=timezone.now()
        )
        return message


class ConversationConsumer(BaseChatConsumer):
    @database_sync_to_async
    def authorised(self):
        pk = self.scope["url_route"]["kwargs"]["pk"]
        self.conversation = Conversation.objects.filter(pk=pk).first()
        if self.conversation is None:
            return False
        self.group_name = f"chat_dm_{self.conversation.pk}"
        return self.conversation.is_participant(self.user)

    @database_sync_to_async
    def save_message(self, body):
        message = Message.objects.create(
            conversation=self.conversation, sender=self.user, body=body
        )
        self.conversation.mark_read(self.user)
        return message


class PresenceConsumer(AsyncWebsocketConsumer):
    """One socket per logged-in browser tab; drives online/offline dots."""

    group_name = "presence"

    async def connect(self):
        self.user = self.scope.get("user")
        if not self.user or not self.user.is_authenticated:
            await self.close(code=4401)
            return
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        online = await self._bump(+1)
        await self._broadcast(online)

    async def disconnect(self, code):
        user = getattr(self, "user", None)
        if user and user.is_authenticated:
            online = await self._bump(-1)
            await self._broadcast(online)
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def _broadcast(self, online):
        await self.channel_layer.group_send(
            self.group_name,
            {
                "type": "presence.changed",
                "username": self.user.username,
                "is_online": online,
            },
        )

    async def presence_changed(self, event):
        await self.send(
            text_data=json.dumps(
                {
                    "type": "presence",
                    "username": event["username"],
                    "is_online": event["is_online"],
                }
            )
        )

    @database_sync_to_async
    def _bump(self, delta):
        presence, _ = Presence.objects.get_or_create(user=self.user)
        presence.connection_count = max(0, presence.connection_count + delta)
        presence.last_seen = timezone.now()
        presence.save(update_fields=["connection_count", "last_seen"])
        return presence.is_online
