# Theoker Architecture

## High-Level Architecture

User
↓
Knowledge Ingestion
↓
Knowledge Processing
↓
Knowledge Storage
↓
Knowledge Retrieval
↓
Context Assembly
↓
Reasoning Layer
↓
Response

---

## Core Layers

### Ingestion Layer

Responsible for accepting information.

Supported:

- Notes
- PDF
- DOCX
- TXT
- Markdown

Future:

- Images
- Audio
- Video

---

### Processing Layer

Responsible for transforming raw information.

Pipeline:

Document
↓
Text Extraction
↓
Metadata Generation
↓
Chunking
↓
Embedding Creation
↓
Storage

---

### Knowledge Layer

Represents information as Knowledge Objects.

Knowledge Objects become the fundamental abstraction of the platform.

Supported Types:

- Note
- Document
- PDF
- Text

Future Types:

- Image
- Audio
- Video
- Screenshot
- Meeting

---

### Storage Layer

Components:

- PostgreSQL
- pgvector
- Object Storage

Responsibilities:

- Metadata
- Relationships
- Embeddings
- Source Files

---

### Retrieval Layer

Supports:

- Keyword Search
- Semantic Search
- Hybrid Search

---

### Context Assembly Layer

Responsible for collecting relevant knowledge and preparing context for reasoning.

This layer eventually evolves into the Context Discovery Engine.

---

### Reasoning Layer

Responsible for:

- Prompt Assembly
- Source Injection
- LLM Communication
- Answer Generation

Supported Models:

- OpenAI
- Anthropic
- Gemini
- Local Models

---

## Future Components

### Knowledge Relationship Engine

Concept and entity relationships.

### Context Discovery Engine

Knowledge-centric retrieval.

### Memory Engine

Persistent contextual memory.

### Team Intelligence Layer

Shared organizational context.

### Multimodal Intelligence Layer

Audio, image and video understanding.