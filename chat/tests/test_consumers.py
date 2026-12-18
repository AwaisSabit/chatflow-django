from channels.db import database_sync_to_async
from django.test import TransactionTestCase

from chat.models import Conversation, Message

from .helpers import communicator, make_room, make_user, ws_headers


class RoomConsumerTests(TransactionTestCase):
    def setUp(self):
        self.ali = make_user("ali")
        self.ahmed = make_user("ahmed")
        self.fatima = make_user("fatima")
        self.room = make_room(
            "General", creator=self.ali, members=[self.ali, self.ahmed]
        )
        self.path = f"/ws/chat/room/{self.room.slug}/"
        self.headers = {u.username: ws_headers(u) for u in (self.ali, self.ahmed, self.fatima)}

    async def test_member_can_connect(self):
        comm = communicator(self.path, self.headers["ali"])
        connected, _ = await comm.connect()
        self.assertTrue(connected)
        await comm.disconnect()

    async def test_anonymous_is_refused(self):
        comm = communicator(self.path)
        connected, _ = await comm.connect()
        self.assertFalse(connected)

    async def test_non_member_is_refused(self):
        comm = communicator(self.path, self.headers["fatima"])
        connected, _ = await comm.connect()
        self.assertFalse(connected)

    async def test_unknown_room_is_refused(self):
        comm = communicator("/ws/chat/room/no-such-room/", self.headers["ali"])
        connected, _ = await comm.connect()
        self.assertFalse(connected)

    async def test_message_reaches_everyone_and_is_saved(self):
        ali = communicator(self.path, self.headers["ali"])
        ahmed = communicator(self.path, self.headers["ahmed"])
        await ali.connect()
        await ahmed.connect()
        await ali.send_json_to({"type": "message", "body": "Salaam Ahmed"})
        for comm in (ali, ahmed):
            event = await comm.receive_json_from()
            self.assertEqual(event["type"], "message")
            self.assertEqual(event["sender"], "ali")
            self.assertEqual(event["body"], "Salaam Ahmed")
        count = await database_sync_to_async(
            lambda: Message.objects.filter(room=self.room).count()
        )()
        self.assertEqual(count, 1)
        await ali.disconnect()
        await ahmed.disconnect()

    async def test_typing_reaches_others_not_sender(self):
        ali = communicator(self.path, self.headers["ali"])
        ahmed = communicator(self.path, self.headers["ahmed"])
        await ali.connect()
        await ahmed.connect()
        await ali.send_json_to({"type": "typing", "is_typing": True})
        event = await ahmed.receive_json_from()
        self.assertEqual(event, {"type": "typing", "sender": "ali", "is_typing": True})
        self.assertTrue(await ali.receive_nothing(timeout=0.3))
        await ali.disconnect()
        await ahmed.disconnect()

    async def test_empty_message_is_rejected(self):
        comm = communicator(self.path, self.headers["ali"])
        await comm.connect()
        await comm.send_json_to({"type": "message", "body": "   "})
        event = await comm.receive_json_from()
        self.assertEqual(event["type"], "error")
        count = await database_sync_to_async(Message.objects.count)()
        self.assertEqual(count, 0)
        await comm.disconnect()

    async def test_overlong_message_is_rejected(self):
        comm = communicator(self.path, self.headers["ali"])
        await comm.connect()
        await comm.send_json_to({"type": "message", "body": "x" * 2001})
        event = await comm.receive_json_from()
        self.assertEqual(event["type"], "error")
        await comm.disconnect()

    async def test_unknown_event_type_is_rejected(self):
        comm = communicator(self.path, self.headers["ali"])
        await comm.connect()
        await comm.send_json_to({"type": "shout", "body": "hello"})
        event = await comm.receive_json_from()
        self.assertEqual(event["type"], "error")
        await comm.disconnect()


class ConversationConsumerTests(TransactionTestCase):
    def setUp(self):
        self.ali = make_user("ali")
        self.fatima = make_user("fatima")
        self.bilal = make_user("bilal")
        self.conversation, _ = Conversation.between(self.ali, self.fatima)
        self.path = f"/ws/chat/dm/{self.conversation.pk}/"
        self.headers = {u.username: ws_headers(u) for u in (self.ali, self.fatima, self.bilal)}

    async def test_participants_can_chat(self):
        ali = communicator(self.path, self.headers["ali"])
        fatima = communicator(self.path, self.headers["fatima"])
        await ali.connect()
        await fatima.connect()
        await fatima.send_json_to({"type": "message", "body": "Kal milte hain"})
        event = await ali.receive_json_from()
        self.assertEqual(event["body"], "Kal milte hain")
        self.assertEqual(event["sender"], "fatima")
        await ali.disconnect()
        await fatima.disconnect()

    async def test_third_party_is_refused(self):
        comm = communicator(self.path, self.headers["bilal"])
        connected, _ = await comm.connect()
        self.assertFalse(connected)

    async def test_anonymous_is_refused(self):
        comm = communicator(self.path)
        connected, _ = await comm.connect()
        self.assertFalse(connected)

    async def test_dm_typing_indicator(self):
        ali = communicator(self.path, self.headers["ali"])
        fatima = communicator(self.path, self.headers["fatima"])
        await ali.connect()
        await fatima.connect()
        await ali.send_json_to({"type": "typing", "is_typing": False})
        event = await fatima.receive_json_from()
        self.assertEqual(event["is_typing"], False)
        await ali.disconnect()
        await fatima.disconnect()


class RateLimitTests(TransactionTestCase):
    def setUp(self):
        self.ali = make_user("ali")
        self.room = make_room("General", creator=self.ali, members=[self.ali])
        self.path = f"/ws/chat/room/{self.room.slug}/"
        self.headers = {"ali": ws_headers(self.ali)}

    async def test_flood_of_messages_is_rate_limited(self):
        comm = communicator(self.path, self.headers["ali"])
        await comm.connect()
        for number in range(20):
            await comm.send_json_to({"type": "message", "body": f"msg {number}"})
            event = await comm.receive_json_from()
            self.assertEqual(event["type"], "message")
        await comm.send_json_to({"type": "message", "body": "one too many"})
        event = await comm.receive_json_from()
        self.assertEqual(event["type"], "error")
        self.assertIn("Slow down", event["error"])
        await comm.disconnect()
