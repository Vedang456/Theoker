# API reference

Every backend route and the frontend function that calls it (`frontend/src/lib/api/`).
Request and response shapes: http://localhost:8000/docs.

## Flow — activity and dry run

| Route | Frontend call | What it does |
|---|---|---|
| `GET /flow/status` | `flow.status` | Status |
| `GET /flow/events` | `flow.events` | Recent Events |
| `POST /flow/simulate` | `flow.simulate` | Run the real chunking, masking and prompt code without calling OpenAI or storing anything. |

## Forge — Upload

| Route | Frontend call | What it does |
|---|---|---|
| `POST /upload` | `uploads.upload` | Upload a file and trigger the Forge ingestion pipeline. |
| `GET /upload/{upload_id}` | `uploads.status` | Check the Forge ingestion status of an uploaded file. |
| `DELETE /upload/{upload_id}` | `uploads.delete` | Delete an uploaded file and its knowledge object. |

## Helios — Chat

| Route | Frontend call | What it does |
|---|---|---|
| `POST /chat` | `chat.send` | Helios RAG chat — ask a question, get an answer with source citations (ephemeral). |
| `POST /chat/stream` | `chat.stream` | Streaming variant of /chat (Server-Sent Events) for a ChatGPT-style typewriter UX. |

## Nexus — Knowledge

| Route | Frontend call | What it does |
|---|---|---|
| `GET /knowledge` | `knowledge.list` | List the current user's knowledge objects, optionally filtered by type or topic. |
| `POST /knowledge` | `knowledge.create` | Create a knowledge object (note). Triggers Forge pipeline in background. |
| `GET /knowledge/uncategorized` | `knowledge.uncategorized` | Sources not yet assimilated into any category node (e.g. still processing, or enrichment failed/was rate-limited). Surfaced so uploads are never invisible. |
| `POST /knowledge/{knowledge_id}/reprocess` | `knowledge.reprocess` | Re-run the Forge pipeline on a source (retry chunking/embedding + categorisation). |
| `GET /knowledge/{knowledge_id}` | `knowledge.get` | Get a knowledge object by ID. |
| `PATCH /knowledge/{knowledge_id}` | `knowledge.update` | Update a knowledge object (edit note). Re-triggers Forge pipeline on content change. |
| `DELETE /knowledge/{knowledge_id}` | `knowledge.delete` | Delete a SOURCE (file/note) and its chunks. Category nodes are not deleted directly — they evolve: each affected node is re-summarized from its remaining sources, and a node left with no sources is pruned automatically. |

## Nexus — Knowledge Nodes

| Route | Frontend call | What it does |
|---|---|---|
| `GET /nodes` | `nodes.list` | List the user's category nodes (the inbox's primary view). |
| `GET /nodes/graph` | `nodes.graph` | The knowledge graph: category nodes + edges between nodes that share a source (co-occurrence). Edge weight = number of shared sources. Powers the graph view. |
| `GET /nodes/{node_id}/graph` | `nodes.subgraph` | The 'graph inside a graph': drill into one category node. Its sources become nodes; two sources are linked when they share an entity (e.g. both mention "Docker"), with edge weight = number of shared entities. Powers the drill-down view. |
| `GET /nodes/{node_id}` | `nodes.get` | A node with the sources assimilated into it. |
| `DELETE /nodes/{node_id}` | `nodes.delete` | Delete a node. Sources that belonged ONLY to this node are removed too (no orphaned files left behind); sources shared with other nodes are kept. |

## Nexus — Topics

| Route | Frontend call | What it does |
|---|---|---|
| `GET /topics/status` | `topics.status` | How many indexed files are not in a topic yet. |
| `POST /topics/build` | `topics.build` | Group the vector map into topics and name them, replacing the old ones. Sends the names and short masked excerpts of a few files per group to the chat model. |
| `GET /topics` | `topics.list` | List the user's topics with how many files each holds. |

## Orion — Search

| Route | Frontend call | What it does |
|---|---|---|
| `GET /search` | `search.query` | Orion search — discover relevant knowledge across the user's knowledge base. |

## Orion — Vector map

| Route | Frontend call | What it does |
|---|---|---|
| `GET /vectors/map` | `vectors.map` | The current user's files, placed for drawing. |

## Sentinel — Auth

| Route | Frontend call | What it does |
|---|---|---|
| `GET /auth/config` | `auth.config` | Tells the frontend whether to show login and register. |
| `POST /auth/register` | `auth.register` | Register a new user. |
| `POST /auth/login` | `auth.login` | Login and receive a JWT token. |
| `GET /auth/me` | `auth.me` | Get the currently authenticated user. |

## System

| Route | Frontend call | What it does |
|---|---|---|
| `GET /health` | `system.health` | Health Check |

## Watchdog — local files

| Route | Frontend call | What it does |
|---|---|---|
| `GET /watchdog` | `watchdog.list` | The catalog. Reads metadata only; no file is opened. |
| `POST /watchdog/suggest` | `watchdog.suggest` | Files on this computer that match a question and are not loaded. |
| `POST /watchdog/preview` | `watchdog.preview` | What loading this file would send. |
| `POST /watchdog/load` | `watchdog.load` | Copy a file's text into Theoker and index it. Needs `approved`. |
| `POST /watchdog/release` | `watchdog.release` | Remove Theoker's copy. The file on disk is not touched. |
| `GET /watchdog/folders` | `watchdog.folders` | Get Folders |
| `PUT /watchdog/folders` | `watchdog.saveFolders` | Choose what Watchdog may list, and what is never sent. |
| `GET /watchdog/index` | `watchdog.indexStatus` | Index Status |
| `POST /watchdog/index` | `watchdog.indexStart` | Build or update the vector map. Only ever started by you. |
| `POST /watchdog/index/stop` | `watchdog.indexStop` | Index Stop |
| `GET /watchdog/move-options` | `watchdog.moveOptions` | The file and the folders above it that could be moved, with any warning. |
| `POST /watchdog/move` | `watchdog.move` | Move a file in Theoker, or a folder holding some, to another folder. |
| `POST /watchdog/rename` | `watchdog.rename` | Rename a file in Theoker, or a folder holding some. |
