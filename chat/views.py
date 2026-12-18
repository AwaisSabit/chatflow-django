from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Max, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import RegisterForm, RoomForm
from .models import Conversation, Membership, Room

User = get_user_model()
HISTORY_LIMIT = 100


def register(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("home")
    return render(request, "registration/register.html", {"form": form})


def _room_rows(user, rooms):
    rows = []
    for room in rooms:
        rows.append(
            {
                "room": room,
                "member_count": room.member_total,
                "last_message": room.last_message(),
                "unread": room.unread_count_for(user),
                "is_member": room.memberships.filter(user=user).exists(),
            }
        )
    return rows


def _annotated_rooms():
    return Room.objects.annotate(
        member_total=Count("memberships", distinct=True),
        last_message_at=Max("messages__created_at"),
    )


@login_required
def home(request):
    my_rooms = _annotated_rooms().filter(memberships__user=request.user).distinct()
    conversations = (
        Conversation.objects.filter(
            Q(user_one=request.user) | Q(user_two=request.user)
        )
        .select_related("user_one", "user_two")
        .annotate(last_message_at=Max("messages__created_at"))
        .order_by("-last_message_at", "-created_at")
    )
    conv_rows = [
        {
            "conversation": conv,
            "other": conv.other_user(request.user),
            "last_message": conv.last_message(),
            "unread": conv.unread_count_for(request.user),
        }
        for conv in conversations
    ]
    people = (
        User.objects.exclude(pk=request.user.pk)
        .select_related("presence")
        .order_by("username")
    )
    return render(
        request,
        "chat/home.html",
        {
            "room_rows": _room_rows(request.user, my_rooms),
            "conv_rows": conv_rows,
            "people": people,
        },
    )


def healthz(request):
    return JsonResponse({"status": "ok", "service": "chatflow"})


@login_required
def room_list(request):
    query = request.GET.get("q", "").strip()
    rooms = _annotated_rooms().order_by("name")
    if query:
        rooms = rooms.filter(Q(name__icontains=query) | Q(description__icontains=query))
    return render(
        request,
        "chat/room_list.html",
        {"room_rows": _room_rows(request.user, rooms), "query": query},
    )


@login_required
def room_create(request):
    form = RoomForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        room = form.save(commit=False)
        room.created_by = request.user
        room.save()
        Membership.objects.create(room=room, user=request.user)
        messages.success(request, f"Room '{room.name}' created.")
        return redirect("room_detail", slug=room.slug)
    return render(request, "chat/room_form.html", {"form": form})


@login_required
def room_detail(request, slug):
    room = get_object_or_404(Room, slug=slug)
    membership = room.memberships.filter(user=request.user).first()
    if membership is None:
        messages.info(request, "Join the room to read and post messages.")
        return redirect("room_list")
    membership.last_read_at = timezone.now()
    membership.save(update_fields=["last_read_at"])
    history = list(room.messages.select_related("sender").order_by("-created_at", "-id")[:HISTORY_LIMIT])[::-1]
    members = room.members.select_related("presence").order_by("username")
    return render(
        request,
        "chat/room_detail.html",
        {"room": room, "history": history, "members": members, "ws_path": f"/ws/chat/room/{room.slug}/"},
    )


@login_required
@require_POST
def room_join(request, slug):
    room = get_object_or_404(Room, slug=slug)
    Membership.objects.get_or_create(room=room, user=request.user)
    return redirect("room_detail", slug=room.slug)


@login_required
@require_POST
def room_leave(request, slug):
    room = get_object_or_404(Room, slug=slug)
    room.memberships.filter(user=request.user).delete()
    messages.info(request, f"You left '{room.name}'.")
    return redirect("room_list")


@login_required
def people_list(request):
    query = request.GET.get("q", "").strip()
    people = (
        User.objects.exclude(pk=request.user.pk)
        .select_related("presence")
        .order_by("username")
    )
    if query:
        people = people.filter(username__icontains=query)
    return render(request, "chat/people.html", {"people": people, "query": query})


@login_required
@require_POST
def conversation_start(request, username):
    other = get_object_or_404(User, username=username)
    if other.pk == request.user.pk:
        raise Http404("You cannot start a conversation with yourself.")
    conversation, _ = Conversation.between(request.user, other)
    return redirect("conversation_detail", pk=conversation.pk)


@login_required
def conversation_list(request):
    conversations = (
        Conversation.objects.filter(
            Q(user_one=request.user) | Q(user_two=request.user)
        )
        .select_related("user_one", "user_two")
        .annotate(last_message_at=Max("messages__created_at"))
        .order_by("-last_message_at", "-created_at")
    )
    rows = [
        {
            "conversation": conv,
            "other": conv.other_user(request.user),
            "last_message": conv.last_message(),
            "unread": conv.unread_count_for(request.user),
        }
        for conv in conversations
    ]
    return render(request, "chat/conversation_list.html", {"conv_rows": rows})


@login_required
def conversation_detail(request, pk):
    conversation = get_object_or_404(
        Conversation.objects.select_related("user_one", "user_two"), pk=pk
    )
    if not conversation.is_participant(request.user):
        raise Http404("Conversation not found.")
    conversation.mark_read(request.user)
    history = list(
        conversation.messages.select_related("sender").order_by("-created_at", "-id")[:HISTORY_LIMIT]
    )[::-1]
    other = conversation.other_user(request.user)
    return render(
        request,
        "chat/conversation_detail.html",
        {"conversation": conversation, "other": other, "history": history, "ws_path": f"/ws/chat/dm/{conversation.pk}/"},
    )
