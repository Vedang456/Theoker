# Architecture Decision Records

## ADR-001

Use PostgreSQL as the primary source of truth.

Status: Accepted

---

## ADR-002

Use pgvector for vector storage and retrieval.

Status: Accepted

---

## ADR-003

Knowledge Objects are the primary abstraction of the platform.

Documents are source material.

Knowledge Objects are first-class entities.

Status: Accepted

---

## ADR-004

Adopt a web-first architecture.

Desktop support is deferred until V3.

Status: Accepted

---

## ADR-005

Use retrieval-augmented generation for V1.

Status: Accepted

---

## ADR-006

Theoker is a Context Discovery Operating System.

The primary objective is not document retrieval.

The primary objective is context creation and discovery.

Status: Accepted

---

## ADR-007

Atlas and Omni are not separate products.

Team Intelligence and Multimodal Intelligence are capabilities within Theoker.

Status: Accepted

---

## ADR-008

Use MySQL for application data and PostgreSQL with pgvector for vectors only.
Supersedes ADR-001 and ADR-002. Not built yet.

Status: Accepted

---

## ADR-009

Save chat threads and load context per thread.

Status: Accepted

---

## ADR-010

Actions that change data outside Theoker require confirmation. Gmail is read-only.

Status: Accepted

---

## ADR-011

Do not ingest whole codebases. Source files are added individually, at most 10 at a time.

Status: Accepted
