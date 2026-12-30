# Vision: the security module

Vision is the only way out to OpenAI. It sends the minimum needed, with sensitive values masked.
Masking on the way to OpenAI is built. Never-send **folders** work. The sent log is not built; the Flow screen shows recent masked requests from
memory only.

## Rules

1. **Every OpenAI call passes through Vision**: embeddings, categorising, the question and the chat
   context. It covers files and notes as well as mail and calendar.
2. **Only what is needed.** For an answer, only the passages that answer the question, not whole
   messages or files.
3. **Sensitive values are masked** before leaving your computer.
4. **Citations are not read.** Links, file paths and cited attachments are added by Theoker to the
   answer. The model sees only numbers like `[1]`.
5. **If Vision fails, nothing is sent.**

## Masking

```
your text:      Card 4111 1111 1111 1111 was charged for the hosting invoice
sent to OpenAI: Card [CARD_1] was charged for the hosting invoice
answer shown:   placeholders are replaced with the real values on your computer
```

| Masked | Examples |
|---|---|
| Secrets | passwords, one-time codes, API keys, tokens, private keys |
| Money | card and bank account numbers |
| Identity | Aadhaar, PAN, passport numbers |
| Contact | phone numbers, email addresses |

The originals stay in your local database. The table linking placeholders to values never leaves it.

## Why mask values instead of hashing text

A hash keeps no meaning, so hashed text cannot be searched by meaning. Only the sensitive value is
replaced; the words around it stay.

- Embeddings get the type only (`[CARD]`), so the same text always gives the same input. Answers use
  numbered placeholders (`[CARD_1]`) so values can be put back.
- Nothing is decoded: a vector points to a chunk ID, and the original text is read locally.
- Exact lookups ("which mail has this number?") use a local index of keyed hashes (HMAC, key kept on
  your computer). Nothing is sent.

## When text goes out

| Moment | What is sent |
|---|---|
| Loading a file or message | Its text, masked, to create embeddings (and, if categorised, its first part) |
| Asking a question | The question, masked |
| Answering | The chosen passages, masked |

"Only what is asked" holds because files and mail are loaded on demand.

## What masking cannot do

- Detection uses patterns, so it can miss things: a password written in an ordinary sentence, or
  private matters with no fixed shape (health, salary discussions, names).
- The model cannot work with a value it cannot see, such as checking the digits of a masked number.
- For things that must never leave, mark the folder, sender or label as **never send**. Those are
  found only by the local keyword search and shown to you without the model.

## Vision and WebVision

| Module | Secures | Never send by | Code |
|---|---|---|---|
| Vision | Watchdog (local files) | folder | `app/vision/` |
| WebVision | WebWatchdog (mail, notes, calendar) | sender or label | `app/webvision/` |

Both use one masking core (`app/vision/core.py`), so there is a single set of rules. WebVision also
strips the query part of links, where sign-in tokens hide.

**Wired in:** `llm.py` and `embeddings.py`, the only two modules that call OpenAI, mask every text
(a test checks this). Text embedded before 2026-12-29 was sent unmasked.

## To decide

| # | Question | Suggested |
|---|---|---|
| V1 | Anything else to mask? | Start with the table above |
| V2 | Show what was sent for each answer? | Yes |
