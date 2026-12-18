from channels.db import database_sync_to_async
from django.test import TransactionTestCase

from chat.models import Presence

from .helpers import communicator, make_user, ws_headers


@database_sync_to_async
def presence_state(user):
    presence = Presence.objects.filter(user=user).first()
    if presence is None:
        return (0, False)
    return (presence.connection_count, presence.is_online)


class PresenceTests(TransactionTestCase):
    def setUp(self):
        self.ali = make_user("ali")
        self.ahmed = make_user("ahmed")
        self.headers = {u.username: ws_headers(u) for u in (self.ali, self.ahmed)}

    async def test_connect_marks_user_online(self):
        comm = communicator("/ws/presence/", self.headers["ali"])
        connected, _ = await comm.connect()
        self.assertTrue(connected)
        event = await comm.receive_json_from()
        self.assertEqual(
            event, {"type": "presence", "username": "ali", "is_online": True}
        )
        self.assertEqual(await presence_state(self.ali), (1, True))
        await comm.disconnect()

    async def test_disconnect_marks_user_offline(self):
        comm = communicator("/ws/presence/", self.headers["ali"])
        await comm.connect()
        await comm.receive_json_from()
        await comm.disconnect()
        self.assertEqual(await presence_state(self.ali), (0, False))

    async def test_two_tabs_keep_user_online_until_both_close(self):
        first = communicator("/ws/presence/", self.headers["ali"])
        second = communicator("/ws/presence/", self.headers["ali"])
        await first.connect()
        await first.receive_json_from()
        await second.connect()
        await second.receive_json_from()
        await first.receive_json_from()
        await first.disconnect()
        self.assertEqual(await presence_state(self.ali), (1, True))
        await second.disconnect()
        self.assertEqual(await presence_state(self.ali), (0, False))

    async def test_others_see_presence_change(self):
        ahmed = communicator("/ws/presence/", self.headers["ahmed"])
        await ahmed.connect()
        await ahmed.receive_json_from()  # his own online event
        ali = communicator("/ws/presence/", self.headers["ali"])
        await ali.connect()
        event = await ahmed.receive_json_from()
        self.assertEqual(event["username"], "ali")
        self.assertTrue(event["is_online"])
        await ali.disconnect()
        event = await ahmed.receive_json_from()
        self.assertEqual(event["username"], "ali")
        self.assertFalse(event["is_online"])
        await ahmed.disconnect()

    async def test_anonymous_presence_is_refused(self):
        comm = communicator("/ws/presence/")
        connected, _ = await comm.connect()
        self.assertFalse(connected)
