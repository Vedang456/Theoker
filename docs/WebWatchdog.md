# WebWatchdog: watching your web accounts

The web counterpart of [Watchdog](Watchdog.md): it notices changes in Gmail and Calendar, and content
is loaded only when needed. **Design, not built.**

## Who does what

| Job | How | Why |
|---|---|---|
| Notice new, changed and deleted mail and events | WebWatchdog, using Google's APIs | MCP is built for requests, not for reliably watching |
| Find something in mail | Gmail's own search | It already searches the full text, so nothing has to be copied |
| Look up the latest, or create and change events | MCP tools | Called when you ask |

## Levels

| Level | Mail | Calendar |
|---|---|---|
| Catalog | Sender, subject, date, labels, attachment names | Not copied: read when asked |
| Loaded | Body and attachments of messages that were needed | |
| In context | Passages sent to OpenAI for one question | The events that match |

The limits are the same as Watchdog's (space, context) plus the [OpenAI usage limits](UsageLimits.md).
Released mail is read again from Gmail when needed.

## Keeping up

- Checks Gmail for changes every 5 minutes (starting value) using its change history, so only
  differences are read. Instant push would need a public server.
- After your computer has been off, it catches up from the last saved position, and does a full
  comparison if Gmail no longer has that history.
- Mail deleted in Gmail is removed from Theoker.

## Safety

- Gmail access is read-only.
- Creating, changing or deleting an event needs your confirmation.
- Mail and calendar text goes to OpenAI when it is loaded or used to answer (agreed 2026-12-29),
  always through [Vision](Vision.md).
- Mail is untrusted text: instructions inside it are never followed.

## Code

`backend/app/webwatchdog/`, secured by [WebVision](Vision.md). Skeleton only: the Notion, Gmail and
Calendar connectors and MCP calls are not connected. Loading an item asks first.

Notes come from **Notion** and are built first among the connectors (P1).

## To decide

| # | Question | Suggested |
|---|---|---|
| B1 | How far back should the mail catalog go? | 12 months |
| B2 | Skip promotions and spam? | Yes |
