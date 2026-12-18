# Changelog

## 1.0.0

First release of ChatFlow.

- Accounts with register, login and logout.
- Chat rooms: create, browse, search, join, leave, with member counts,
  last message and unread badges.
- Private one-to-one conversations with unread badges.
- Live messages, typing indicators and online presence over WebSockets
  (Django Channels + Daphne), with automatic reconnect.
- Server-side permissions: room members only, conversation participants
  only, anonymous sockets refused.
- Message length cap and per-connection rate limiting.
- Demo seed command (`seed_demo`) with five Pakistani demo users, three
  rooms and sample messages.
- In-memory channel layer by default; Redis via `REDIS_URL`, plus a
  Docker Compose setup.
- 68 tests, including WebSocket consumer tests.
