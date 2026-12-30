# Watchdog: finding files on your computer

A small program on your computer that watches folders you choose, so files do not have to be added
by hand. Content is loaded only when needed and released again to stay within limits.
**Design, not built.**

## Three levels

| Level | What is held | Counts against |
|---|---|---|
| 1. Catalog | Every watched file: path, name, type, size, date changed. No content | nothing much |
| 2. Loaded | Text, chunks and vectors of files that were needed | **space limit** |
| 3. In context | The passages sent to the model for one question | **context limit** |

A file moves 1 → 2 when a question needs it or you pin it, and 2 → 1 when space is needed.

## Finding a file that is not loaded

The catalog alone only matches names, folders, types and dates. To find a file by what is **inside**
it, Watchdog keeps a keyword index on your computer (SQLite full-text search). It costs nothing and
sends nothing out.

1. Search the loaded files by meaning, and the local index by keyword.
2. Ask you before loading the best matching files that are not loaded yet.
3. Answer from their passages, and cite the file path.

Limit of this: a file that was never loaded is found by its words, not by its meaning.

## Limits (starting values, adjustable)

| Limit | Start with | When reached |
|---|---|---|
| Space for loaded content | 500 MB | Release the least recently used files |
| Context per question | 8,000 tokens | Keep the best ranked passages |
| Largest single file | 10 MB | Catalog it, ask before loading |

- Pinned files are never released.
- Only Watchdog files can be released, because they can be read again from disk. Uploads, notes and
  mail are not released this way.
- The space limit is measured on what Theoker stores for loaded files. The local index is extra.

## Safety

- **Never changes or deletes your files.** Freeing space removes only Theoker's copy.
- Watches only folders you add.
- **Vector map:** built and updated only when you ask: the button on Files or Vector map, or
  `python -m scripts.index --run` (add `--code` for code) in `backend/`. Without `--run` it only counts.
  Search it with `python -m scripts.search "question"`. No per-file summaries are made.
- **Move / rename:** `POST /watchdog/move` and `POST /watchdog/rename`, for files in the map and folders
  holding them. Neither overwrites, leaves the watched folders, changes a file's type or takes anything
  out of a never-send folder, and nothing is re-embedded.
- **Picks up only:** documents (PDF, DOCX, ODT, RTF), notes and text (TXT, MD, RST), web pages (HTML),
  code (Python, C/C++, Solidity, JavaScript/TypeScript, Java, C#, Kotlin, Swift, Go, Rust, Ruby, PHP,
  shell, CSS) and Docker files. No other config, data or image files.
- **Never read** (`app/watchdog/rules.py`): `.env` files, keys, certificates and credentials; identity
  papers and signatures; salary, tax, invoice, bill, insurance and medical papers; operating system files and folders; anything regeneratable (`node_modules`,
  virtual environments, builds, caches, lock and log files); data folders (`data`, `datasets`, `db`,
  `backups`) and data files (`.sql`, database and dump files); hidden files. Decided by name, so they are
  never opened.
- A file with an innocent name that turns out to hold keys or ID numbers is read once on this computer,
  then neither offered nor loaded.
- Source code follows the scope rule: listed in the catalog, loaded file by file, at most 10 at a time.
- Loading a file sends its text, masked by [Vision](Vision.md), to OpenAI for embedding. Folders can be marked "ask first".
- Watchdog calls the backend; the backend does not reach into your disk.

## Keeping up with changes

| On disk | Theoker |
|---|---|
| New file | Added to catalog and local index |
| Changed | Index updated; if loaded, only changed chunks are embedded again |
| Moved or renamed | Path updated, matched by content hash |
| Deleted | Removed from catalog, index and loaded content |
| Watchdog was off | Full comparison when it starts |

## Code

`backend/app/watchdog/` and `api/watchdog/`, secured by [Vision](Vision.md). Set `WATCH_FOLDERS` and
`NEVER_SEND_FOLDERS` in `.env`. `python -m app.watchdog FOLDER` lists what
would be cataloged.

| Built (skeleton) | Not built |
|---|---|
| Files screen: list, preview what would be sent, approve and load, release; never-send folders; 10 MB file cap; 500 MB space limit; context limit; "changed" and "gone" shown | Watching for changes on its own, storing the catalog, local keyword index, automatic release |

**From Ask:** a question first searches watched files on this computer by name and words (read locally,
files over 2 MB by name only). Matches are offered; ticked ones are loaded and then answered from, with
their paths as citations. This is a live scan, not yet a stored index.

It runs on the same computer as the backend. It can become a separate program later.

## To decide

W2 is decided: ask before loading (2026-12-29).

| # | Question | Suggested |
|---|---|---|
| W1 | Which folders first? | Documents and Downloads |
| W3 | Are the limits above right? | Yes, adjust after use |
| W4 | Must the web app work from other devices while your computer is off? | No, everything runs on your computer for now |
