> Naming and long-term domains. Current parts: [Architecture.md](Architecture.md).

# Theoker Ecosystem

## Overview

Theoker is a Context Discovery Operating System designed to transform information into knowledge, knowledge into memory, and memory into actionable context.

The ecosystem is composed of multiple internal domains and engines that work together to ingest, process, understand, retrieve, and reason over information.

Theoker is a single product composed of multiple capabilities rather than multiple independent products.

---

# Ecosystem Architecture

```text
Theoker OS

├── Nexus
├── Forge
├── Orion
├── Helios
├── Mnemos

Future

├── Omni
├── Atlas
└── Sentinel
```

---

# Core Domains

## Nexus

### Purpose

Personal Context Layer.

Nexus represents the primary user-facing experience of Theoker.

It is responsible for managing personal knowledge, personal workspaces, conversations, and contextual retrieval.

### Responsibilities

* User Workspaces
* Knowledge Management
* Personal Context
* Conversations
* User Preferences
* Context Retrieval

### Example

User asks:

"What deployment experience do I have?"

Nexus initiates context discovery across the ecosystem.

---

## Forge

### Purpose

Knowledge Construction Layer.

Forge transforms raw information into structured knowledge.

Information enters the system through Forge and becomes Knowledge Objects.

### Responsibilities

* Knowledge Object Creation
* Topic Extraction
* Entity Extraction
* Summarization
* Metadata Generation
* Relationship Construction

### Input

* PDF
* DOCX
* TXT
* Markdown

### Output

Structured Knowledge Objects.

---

## Orion

### Purpose

Retrieval and Discovery Layer.

Orion is responsible for locating relevant knowledge across the platform.

### Responsibilities

* Semantic Search
* Keyword Search
* Hybrid Search
* Embedding Retrieval
* Ranking
* Context Candidate Selection

### Goal

Discover relevant knowledge rather than simply locate documents.

---

## Helios

### Purpose

Reasoning Layer.

Helios assembles context and coordinates reasoning operations.

### Responsibilities

* Context Assembly
* Prompt Construction
* LLM Integration
* Agent Coordination
* Response Generation

### Supported Models

* OpenAI
* Anthropic
* Gemini
* Local Models

### Goal

Transform context into useful intelligence.

---

## Mnemos

### Purpose

Memory Layer.

Named after Mnemosyne, the Greek Titan of Memory.

Mnemos manages long-term contextual memory and knowledge evolution.

### Responsibilities

* Memory Snapshots
* Historical Context
* Context Evolution
* Long-Term Knowledge Tracking
* Memory Retrieval

### Goal

Allow Theoker to remember and evolve over time.

---

# Future Domains

## Omni

### Purpose

Multimodal Intelligence Engine.

Omni expands Theoker beyond text and documents.

### Responsibilities

* OCR
* Audio Understanding
* Video Understanding
* Screenshot Processing
* Visual Context Extraction

### Supported Modalities

* Text
* Documents
* Images
* Audio
* Video

### Goal

Convert all forms of information into knowledge.

---

## Atlas

### Purpose

Team Intelligence Layer.

Atlas extends Theoker from individual intelligence to organizational intelligence.

### Responsibilities

* Shared Workspaces
* Team Context
* Organizational Knowledge
* Permissions
* Collaboration

### Goal

Provide a contextual intelligence system for teams and organizations.

---

## Sentinel

### Purpose

Security and Trust Layer.

Sentinel protects users, teams, and organizational knowledge.

### Responsibilities

* Authentication
* Authorization
* Encryption
* Audit Logs
* Access Control

### Goal

Maintain trust, privacy, and security across the ecosystem.

---

# Information Lifecycle

Theoker follows a structured information lifecycle.

```text
Information
    ↓
Forge
    ↓
Knowledge
    ↓
Orion
    ↓
Context
    ↓
Helios
    ↓
Intelligence
    ↓
Mnemos
    ↓
Memory
```

Future modalities enter through Omni.

Organizational intelligence is managed through Atlas.

Security is enforced through Sentinel.

---

# Product Philosophy

Theoker is not a document management platform.

Theoker is not a note-taking platform.

Theoker is not a chatbot.

Theoker is a Context Discovery Operating System.

Documents are source material.

Knowledge is an asset.

Context is the product.

Memory is the moat.

```
```
