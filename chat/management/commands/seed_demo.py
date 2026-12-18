"""Create demo users, rooms and messages so ChatFlow looks alive.

Demo logins (all use the same password): ali, ahmed, fatima, ayesha,
bilal — password ``demo12345``. Safe to run more than once.
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from chat.models import Conversation, Membership, Message, Room

DEMO_PASSWORD = "demo12345"
DEMO_USERS = ["ali", "ahmed", "fatima", "ayesha", "bilal"]


class Command(BaseCommand):
    help = "Create demo users, rooms and sample messages."

    def handle(self, *args, **options):
        User = get_user_model()
        users = {}
        for name in DEMO_USERS:
            user, created = User.objects.get_or_create(
                username=name, defaults={"email": f"{name}@example.com"}
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save()
            users[name] = user

        rooms_spec = [
            (
                "General",
                "Everyday baat cheet for everyone.",
                ["ali", "ahmed", "fatima", "ayesha", "bilal"],
                [
                    ("ali", "Assalam-o-Alaikum everyone! Welcome to ChatFlow."),
                    ("fatima", "Walaikum Assalam Ali, this looks neat."),
                    ("ahmed", "Messages are coming through instantly, nice."),
                    ("ayesha", "Who is up for chai in Gulberg this weekend?"),
                    ("bilal", "Count me in. Saturday after Maghrib?"),
                ],
            ),
            (
                "Python Help",
                "Django, Python and coding questions.",
                ["ali", "ahmed", "fatima"],
                [
                    ("ahmed", "Has anyone used Django Channels before?"),
                    ("ali", "Yes — WebSockets feel like magic once routing clicks."),
                    ("fatima", "Remember: one consumer per room, groups do the fan-out."),
                ],
            ),
            (
                "Lahore Foodies",
                "Best karahi, biryani and nashta spots in Lahore.",
                ["ali", "ayesha", "bilal"],
                [
                    ("ayesha", "Butt Karahi on Lakshmi Chowk still undefeated."),
                    ("bilal", "Try the paye near Delhi Gate on Sunday morning."),
                    ("ali", "Saving both. Food tour plan ban gaya."),
                ],
            ),
        ]

        for name, description, members, messages in rooms_spec:
            room, _ = Room.objects.get_or_create(
                name=name,
                defaults={"description": description, "created_by": users[members[0]]},
            )
            for member in members:
                Membership.objects.get_or_create(room=room, user=users[member])
            if not room.messages.exists():
                for sender, body in messages:
                    Message.objects.create(room=room, sender=users[sender], body=body)

        conversation, _ = Conversation.between(users["ali"], users["fatima"])
        if not conversation.messages.exists():
            Message.objects.create(
                conversation=conversation,
                sender=users["fatima"],
                body="Ali, the demo data is ready whenever you are.",
            )
            Message.objects.create(
                conversation=conversation,
                sender=users["ali"],
                body="Perfect, logging in now to check the unread badge.",
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Demo data ready. Log in as ali / ahmed / fatima / ayesha / bilal "
                f"with password {DEMO_PASSWORD}."
            )
        )
