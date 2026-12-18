# ChatFlow

Real-time chat rooms and private messages, built with Django and Django
Channels. Messages, typing indicators and online presence all update
live over WebSockets — no page refresh, ever.

Built as part of a 30-day portfolio challenge, Nov–Dec 2026.

## Features

- Accounts: register, log in, log out. Only logged-in users can chat.
- Chat rooms: create, browse, join and leave rooms. The room list shows
  member counts, the last message, and unread badges.
- Private messages: one-to-one conversations, separate from rooms.
- Live everything: new messages appear instantly for everyone in the
  room or conversation.
- Typing indicators: "Ali is typing…" while someone writes.
- Online presence: green dots that update live as people come and go.
- Unread counts per room and conversation, cleared when you open them.
- Permissions enforced on the server: only room members can read or post
  in a room; only the two participants can see a private conversation.
- Search for rooms and people, a dark mode toggle, automatic WebSocket
  reconnect, and per-connection rate limiting.
- Demo data with one command, so you can see it alive in a minute.

## Run it

Windows (PowerShell or Command Prompt):

```bat
cd chatflow-django
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
daphne -b 127.0.0.1 -p 8000 config.asgi:application
```

macOS / Linux:

```bash
cd chatflow-django
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
daphne -b 127.0.0.1 -p 8000 config.asgi:application
```

Then open http://127.0.0.1:8000/ and log in with a demo account.
(`python manage.py runserver` also works for development, because Daphne
is first in `INSTALLED_APPS`.)

### Demo logins

All demo accounts use the password `demo12345`:

| Username | Try this |
| --- | --- |
| `ali` | Member of all three rooms, has a private chat with Fatima |
| `ahmed` | General and Python Help |
| `fatima` | General and Python Help |
| `ayesha` | General and Lahore Foodies |
| `bilal` | General and Lahore Foodies |

Open two browsers (or one normal + one private window), log in as two
different demo users, join the same room, and watch messages, typing and
presence update live.

## Tests

```bash
python manage.py test chat
```

68 tests: accounts, rooms and permissions, private conversations,
unread counts, search, the demo seed, and the WebSocket consumers
themselves (connect, send, receive, typing, presence, rate limiting,
and refused connections for anonymous users, non-members and third
parties) using Channels' `WebsocketCommunicator`.

## Scaling note

The default channel layer is in-memory, so ChatFlow runs anywhere with
no extra services — but only inside a single server process. For
several processes or machines, set `REDIS_URL` (for example
`redis://127.0.0.1:6379/0`) and it switches to the Redis channel layer.
`docker-compose.yml` shows a web + Redis setup. See
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for how the pieces fit.

## Limitations

- In-memory channel layer by default: single process only. Redis is
  required for production scale.
- No end-to-end encryption. Messages are stored as plain text in the
  database, readable by anyone with database or admin access.
- No file or photo sharing, voice notes, reactions, or message
  editing/deleting yet — text only.
- Room history loads the latest 100 messages; older history is in the
  database but not paginated in the interface yet.
- SQLite is the default database: fine for demo and small groups, not
  for a busy public service.
- Presence is per browser tab connection counting; closing a laptop lid
  can leave a stale "online" until the socket times out.
