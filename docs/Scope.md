# Theoker scope

Agreed direction as of 2026-12-29. This is the reference for every other document; where an older
one disagrees, this one wins. None of it is built unless [Working.md](Working.md) says so.

## The idea

One assistant window over your own things. You ask for something and get the information itself,
with a citation or link to where it came from, without opening folders or apps to hunt for it.
A small, personal Jarvis.

## Capabilities

| # | Capability | What "working" means |
|---|---|---|
| S1 | Find your files | Ask a question, get the answer and the file it is in, without adding the file by hand ([Watchdog](Watchdog.md)) |
| S2 | Gmail | Ask about your mail, get the answer, a link to the message and any attachment cited ([WebWatchdog](WebWatchdog.md)) |
| S3 | Assistant chat (OpenAI) | One window for your own data and for general questions |
| S4 | Calendar | Read events; add, change and remove them by asking |
| S5 | Personal context | Answers follow how you work |
| S6 | More connectors later | Each new app plugs in the same way, without changing the core |

## Rules

- **Say where it came from.** Answers from your data carry citations. Answers from the model's
  general knowledge are marked as such.
- **Ask before changing anything outside Theoker.** Creating or deleting an event needs your
  confirmation. Gmail stays read-only.
- **Context is loaded per thread.** Each chat thread keeps its own history and pulls in only what
  it needs.
- **Folders are allowed, codebases are not.** Folder ingestion is for documents. Source code is
  added file by file, at most 10 files at a time.
- **Load only what is needed.** Watched files are listed first and loaded on demand, within a space
  limit and a context limit.
- **OpenAI only, within limits.** Theoker caps its own use of the key ([UsageLimits](UsageLimits.md)).
- **Everything sent to OpenAI passes through [Vision](Vision.md).** Citations are added by Theoker,
  not read by the model.
- **Data lives in MySQL, vectors in PostgreSQL + pgvector.**

## What this changes from before

| Before | Now |
|---|---|
| Chat is not saved | Threads and messages are saved, so context can be kept per thread |
| Answers only from your knowledge base | Also answers general questions, clearly marked |
| Every tool is read-only | Calendar can write, after confirmation |
| Login switched off | Real sign-in is required before connecting Gmail |

## Things to know before designing

- **A web app cannot read your disk.** It only sees what you upload or pick. To find any file on
  your computer without adding it first, Theoker uses [Watchdog](Watchdog.md), a small local
  program that watches the folders you choose.
- **Gmail is for one account, yours.** Google does not require verification for a personal app like
  this ([when verification is not needed](https://support.google.com/cloud/answer/13464323)). Do not
  leave the Google app in "Testing" status, where sign-in expires every 7 days. Sharing Theoker with
  others later brings back a 100-user cap, and public release needs verification and a security
  assessment.
- **Mail and calendar content goes to OpenAI** when it is loaded or used to answer. Agreed, with
  [Vision](Vision.md) masking sensitive values and sending only what is needed.

## Open questions

Q1 is decided: a local watcher, [Watchdog](Watchdog.md) (2026-12-29). Its questions W1–W4 are there.
Q2 is decided: Google sign-in. Mobile OTP is out for now, since it needs a paid SMS provider
(2026-12-29).

| # | Question | Suggested |
|---|---|---|
| Q3 | Personal context: written by you, learned from use, or both? | Written by you first, visible and editable |
| Q4 | Calendar: copy events into Theoker or read them when asked? | Read when asked |
| Q5 | Main goal: portfolio, daily use, or product? | Daily use for yourself |
