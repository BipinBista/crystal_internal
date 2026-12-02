# Chatter Pin Message

Pin messages on the backend chatter of any model inheriting `mail.thread` (excluding Discuss channels).

## Behavior

- **Pin**: Users who may post on the document (`_mail_post_access`, default `write`) can pin thread-attached messages.
- **Unpin**: The user who pinned (`pinned_by_id`), or members of **Chatter Pin Manager**.
- If the pinner is archived or deleted, only **Chatter Pin Manager** can unpin.
- **Cap**: Default 5 pins per thread (`chatter_pin_message.max_pins` system parameter).
- Pin/unpin posts a short system note without quoting internal note content.
- Portal users never receive pinned internal notes in the pinned strip query.

## Configuration

- **`chatter_pin_message.max_pins`** (default `5`): maximum pinned messages per thread.

## Technical notes

- Reuses core `mail.message.pinned_at`; adds `pinned_by_id`.
- Pinned messages load via `chatterPinnedMessages` on `mail.thread` store fetch (not pagination).
- Depends on `mail` only; Discuss channel pinning is unchanged.
