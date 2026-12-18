# How ChatFlow works

ChatFlow is a normal Django app for pages, plus Django Channels for the
live parts. One ASGI server (Daphne) serves both.

## The pieces

- **Pages (HTTP):** register, login, home, room list, room page, people,
  private conversations. Plain Django views and templates.
- **Chat sockets (WebSocket):** one consumer per open room
  (`/ws/chat/room/<slug>/`) and per private conversation
  (`/ws/chat/dm/<id>/`). A consumer checks the session user and room
  membership (or conversation participation) before accepting; anonymous
  and non-member connections are refused.
- **Presence socket:** every logged-in page opens `/ws/presence/`. The
  server counts connections per user (so two tabs still count as online)
  and broadcasts online/offline changes to everyone.
- **Groups:** each room and conversation is a Channels group. Sending a
  message saves it to the database first, then broadcasts it to the group,
  so history and live delivery can never disagree.
- **Typing:** typing events are broadcast to the group but never saved,
  and the sender never receives their own typing event.
- **Unread counts:** every membership (and each side of a private
  conversation) stores `last_read_at`. Unread = messages from other
  people newer than that stamp. Opening the room or conversation moves
  the stamp to now.

## Channel layer

By default the channel layer is in-memory: zero setup, but it only works
inside one server process. Set `REDIS_URL` and ChatFlow switches to the
Redis channel layer (`channels-redis`), which is what you want when
running several Daphne processes or machines. `docker-compose.yml` shows
that setup.

## Safety rails

- Only room members can open a room page or its socket.
- Only the two participants can open a private conversation or its socket.
- Messages are capped at 2,000 characters and rate limited per
  connection (20 messages per 10 seconds).
- Message text is inserted into the page with `textContent`, never
  `innerHTML`, so chat text cannot inject markup.
