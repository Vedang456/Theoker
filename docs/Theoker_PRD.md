> Original V1 requirements. Current scope: [Scope.md](Scope.md).

# Theoker Product Requirements Document

## Product Name

Theoker

## Product Type

Context Discovery Operating System

## Problem Statement

Knowledge workers continuously accumulate information across multiple sources.

Existing systems focus on storage and retrieval.

Users often remember learning something but cannot remember:

- where it exists
- when it was learned
- how it relates to other information

Theoker solves this by creating a unified knowledge and context layer.

## Target Users

### Primary Users

- Software Engineers
- Students
- Researchers
- Founders
- Creators

### Secondary Users

- Teams
- Startups
- Small Organizations

## V1 Objective

Build a foundational knowledge platform capable of:

- Capturing information
- Organizing information
- Searching information
- Conversing with information

## Core Features

### Authentication

User registration and login.

### Knowledge Inbox

Accept:

- PDF
- DOCX
- TXT
- Markdown

### Notes

User-created structured notes.

### Search

Keyword and semantic search.

### Chat

Question answering using user knowledge.

### Source References

Every response must provide source attribution.

## Deferred (post-V1)

### Workspaces

Originally scoped for V1 as personal logical grouping (Personal, Learning, Career,
Projects). **Deferred:** for a single-user V1, workspaces add friction without value.
The V1 data model is flat — knowledge objects and conversations belong directly to the
user. Workspaces return as a **shared/team** concept with permissions in V8 (Team
Intelligence). See `docs/V1.md` → "Phase 2 — Flatten to single-user".

## Success Criteria

A user should be able to upload knowledge today and retrieve meaningful information months later through search or conversation.

## Non Goals

- Knowledge Graph
- Agents
- Automation
- Voice Assistant
- Team Collaboration
- OS Integration
- Mobile Applications