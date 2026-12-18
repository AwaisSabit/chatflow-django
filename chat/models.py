from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class Presence(models.Model):
    """Live online state for a user, driven by the presence socket."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="presence"
    )
    connection_count = models.PositiveIntegerField(default=0)
    last_seen = models.DateTimeField(default=timezone.now)

    @property
    def is_online(self):
        return self.connection_count > 0

    def __str__(self):
        return f"{self.user} ({'online' if self.is_online else 'offline'})"


class Room(models.Model):
    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=90, unique=True)
    description = models.CharField(max_length=240, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_rooms",
    )
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL, through="Membership", related_name="chat_rooms"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name) or "room"
            slug, counter = base, 2
            while Room.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def last_message(self):
        return self.messages.order_by("-created_at", "-id").first()

    def unread_count_for(self, user):
        membership = self.memberships.filter(user=user).first()
        if membership is None:
            return 0
        return (
            self.messages.filter(created_at__gt=membership.last_read_at)
            .exclude(sender=user)
            .count()
        )

    def __str__(self):
        return self.name


class Membership(models.Model):
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships"
    )
    joined_at = models.DateTimeField(auto_now_add=True)
    # Set on join so history before joining is not counted as unread.
    last_read_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["room", "user"], name="unique_room_member"
            )
        ]


class Conversation(models.Model):
    """One private conversation between exactly two users."""

    user_one = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="conversations_as_one",
    )
    user_two = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="conversations_as_two",
    )
    last_read_at_one = models.DateTimeField(default=timezone.now)
    last_read_at_two = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user_one", "user_two"], name="unique_conversation_pair"
            ),
            models.CheckConstraint(
                condition=models.Q(user_one__lt=models.F("user_two")),
                name="conversation_pair_ordered",
            ),
        ]

    @classmethod
    def between(cls, first, second):
        """Return (conversation, created) with the pair stored in id order."""
        one, two = sorted([first, second], key=lambda u: u.pk)
        return cls.objects.get_or_create(user_one=one, user_two=two)

    def other_user(self, user):
        return self.user_two if user.pk == self.user_one_id else self.user_one

    def is_participant(self, user):
        return user.pk in (self.user_one_id, self.user_two_id)

    def last_read_at_for(self, user):
        return (
            self.last_read_at_one if user.pk == self.user_one_id else self.last_read_at_two
        )

    def mark_read(self, user):
        now = timezone.now()
        if user.pk == self.user_one_id:
            self.last_read_at_one = now
            self.save(update_fields=["last_read_at_one"])
        elif user.pk == self.user_two_id:
            self.last_read_at_two = now
            self.save(update_fields=["last_read_at_two"])

    def unread_count_for(self, user):
        if not self.is_participant(user):
            return 0
        return (
            self.messages.filter(created_at__gt=self.last_read_at_for(user))
            .exclude(sender=user)
            .count()
        )

    def last_message(self):
        return self.messages.order_by("-created_at", "-id").first()

    def __str__(self):
        return f"{self.user_one} and {self.user_two}"


class Message(models.Model):
    room = models.ForeignKey(
        Room, on_delete=models.CASCADE, null=True, blank=True, related_name="messages"
    )
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="messages",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="messages"
    )
    body = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(room__isnull=False, conversation__isnull=True)
                    | models.Q(room__isnull=True, conversation__isnull=False)
                ),
                name="message_has_exactly_one_target",
            )
        ]
        indexes = [
            models.Index(fields=["room", "created_at"]),
            models.Index(fields=["conversation", "created_at"]),
        ]

    def __str__(self):
        return f"{self.sender}: {self.body[:40]}"
