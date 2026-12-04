# Capability Map: Super Admin Direct Messages

Status: approved  
Scope: Super Admin UI and backend first; recipient-facing UI is deferred.

| Module id | Responsibility | Depends on |
| --- | --- | --- |
| `superadmin-messages-core` | Flask-authorized 1:1 conversations; recipient lookup across all portal profiles and statuses; distinct recipient and conversation searches; per-participant Inbox/Archive; text messages; shared message envelope for text, attachment, and GIF messages; durable `sent` state with future delivered/seen timestamps; Redis-backed SSE and database catch-up; 365-day message retention. | Existing Flask auth, CSRF and role matrix; `public.profiles`; Supabase Postgres; Redis; React host/navigation |
| `message-attachments` | Private Storage uploads/downloads, at most 20 MiB per file; allowlisted JPEG, PNG, GIF, WebP, PDF, TXT, CSV, DOCX, XLSX, and PPTX; content/signature validation; reject executables and macro-enabled documents; authorize access through Flask and conversation membership. | `superadmin-messages-core`; Supabase private Storage |
| `klipy-gif-picker` | Browser-direct KLIPY API requests and media loads; preserve returned order and URLs; no partner proxy, re-hosting, or media caching; persist selected GIF messages through the Flask API. The client-visible KLIPY app key is public, not a secret. | `superadmin-messages-core`; KLIPY API |

Build order: `superadmin-messages-core`, then `message-attachments` and
`klipy-gif-picker` in parallel, followed by integration verification. Core owns
the message envelope so the two extensions do not create incompatible message
types.

Shared boundaries:

- A conversation has exactly two participants and is unique per unordered pair.
- Archive state belongs to the participant who archived the conversation.
- Archived conversations appear only in Archive, never in Inbox or conversation
  search. Recipient account search is separate and is not filtered by
  conversation archive state.
- Only Flask authorizes chat API requests and SSE subscriptions. Browser clients
  do not query Supabase or subscribe to Supabase Realtime directly.
- Messages and attached files expire 365 days after their message's `sent_at`;
  archive does not extend retention.
- Use local additive migrations only. Do not change hosted Supabase or reset
  database data.
