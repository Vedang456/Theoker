# Theoker frontend

Next.js 16 and React 19. Run steps are in the [root README](../README.md). Read [AGENTS.md](AGENTS.md)
before writing code: this Next.js version differs from older ones.

| Folder | Holds |
|---|---|
| `src/app/dashboard/` | Inbox, chat, vector map, capture dialog |
| `src/app/login/`, `register/` | Sign-in pages (switched off for now) |
| `src/lib/` | API client, auth and theme context |

Planned screens ([docs/Scope.md](../docs/Scope.md)): chat threads, usage view, search,
connections, personal context. They are added after the backend that serves them.

```bash
npm run dev    # http://localhost:3000
npm run lint
npm run build
```
