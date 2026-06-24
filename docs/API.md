# API Specification

## Authentication

POST /auth/register

POST /auth/login

GET /auth/me

---

## Workspaces

GET /workspaces

POST /workspaces

GET /workspaces/{id}

DELETE /workspaces/{id}

---

## Knowledge

GET /knowledge

POST /knowledge

GET /knowledge/{id}

PATCH /knowledge/{id}

DELETE /knowledge/{id}

---

## Uploads

POST /upload

GET /upload/{id}

DELETE /upload/{id}

---

## Search

GET /search

Parameters:

- query
- workspace_id
- mode

Modes:

- keyword
- semantic
- hybrid

---

## Chat

POST /chat

Request:

{
  "workspace_id": "...",
  "message": "..."
}

Response:

{
  "answer": "...",
  "sources": [...]
}

---

## Conversations

GET /conversations

POST /conversations

GET /conversations/{id}

DELETE /conversations/{id}