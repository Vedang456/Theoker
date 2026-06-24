# Database Design

## Core Philosophy

Everything is represented as a Knowledge Object.

Documents are sources.

Knowledge Objects are assets.

---

## users

Platform users.

Fields:

- id
- name
- email
- password_hash
- created_at
- updated_at

---

## workspaces

Logical knowledge containers.

Fields:

- id
- user_id
- name
- description
- created_at

---

## knowledge_objects

Primary system entity.

Fields:

- id
- workspace_id
- title
- type
- content
- summary
- source_path
- metadata
- created_at
- updated_at

Supported Types:

- note
- pdf
- docx
- txt

---

## document_chunks

Stores processed chunks.

Fields:

- id
- knowledge_object_id
- chunk_text
- embedding
- chunk_index

---

## conversations

Chat sessions.

Fields:

- id
- workspace_id
- title
- created_at

---

## messages

Conversation messages.

Fields:

- id
- conversation_id
- role
- content
- created_at

---

## Future Tables

knowledge_relationships

knowledge_entities

knowledge_topics

memory_snapshots

teams

permissions