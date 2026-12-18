from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.test import Client

from chat.models import Membership, Room
from config.asgi import application

User = get_user_model()
PASSWORD = "test-pass-12345"


def make_user(username):
    return User.objects.create_user(username=username, password=PASSWORD)


def make_room(name="General", creator=None, members=()):
    room = Room.objects.create(name=name, created_by=creator)
    for member in members:
        Membership.objects.create(room=room, user=member)
    return room


def ws_headers(user):
    client = Client()
    client.force_login(user)
    session_key = client.cookies["sessionid"].value
    return [(b"cookie", f"sessionid={session_key}".encode())]


def communicator(path, headers=None):
    """Headers must be built in sync code (setUp), not inside async tests."""
    return WebsocketCommunicator(application, path, headers=headers or [])
