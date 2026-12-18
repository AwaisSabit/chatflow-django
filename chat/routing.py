from django.urls import re_path

from .consumers import ConversationConsumer, PresenceConsumer, RoomConsumer

websocket_urlpatterns = [
    re_path(r"ws/chat/room/(?P<slug>[-a-zA-Z0-9_]+)/$", RoomConsumer.as_asgi()),
    re_path(r"ws/chat/dm/(?P<pk>[0-9]+)/$", ConversationConsumer.as_asgi()),
    re_path(r"ws/presence/$", PresenceConsumer.as_asgi()),
]
