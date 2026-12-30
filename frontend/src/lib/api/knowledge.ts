import { request } from "./client";

// ─────────────────────────────────────
// Knowledge Objects (+ V2 topics)
// ─────────────────────────────────────
export interface Topic {
  id: string;
  name: string;
  kind: "topic" | "entity";
}

export interface KnowledgeObject {
  id: string;
  user_id: string;
  title: string;
  type: string;
  content: string | null;
  summary: string | null;
  source_path: string | null;
  metadata_: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
  status: string;
  topics: Topic[];
}

export const knowledge = {
  list: (params?: { type?: string; topic_id?: string }) => {
    const searchParams = new URLSearchParams();
    if (params?.type) searchParams.set("type", params.type);
    if (params?.topic_id) searchParams.set("topic_id", params.topic_id);
    const query = searchParams.toString();
    return request<KnowledgeObject[]>(`/knowledge${query ? `?${query}` : ""}`);
  },
  create: (data: { title: string; content: string; type?: string }) =>
    request<KnowledgeObject>("/knowledge", { method: "POST", body: data }),
  get: (id: string) => request<KnowledgeObject>(`/knowledge/${id}`),
  update: (id: string, data: { title?: string; content?: string }) =>
    request<KnowledgeObject>(`/knowledge/${id}`, { method: "PATCH", body: data }),
  delete: (id: string) => request(`/knowledge/${id}`, { method: "DELETE" }),
  uncategorized: () => request<SourceBrief[]>("/knowledge/uncategorized"),
  reprocess: (id: string) => request<KnowledgeObject>(`/knowledge/${id}/reprocess`, { method: "POST" }),
};

// ─────────────────────────────────────
// Topics (V2 Knowledge Modeling)
// ─────────────────────────────────────
export interface TopicWithCount {
  id: string;
  name: string;
  kind: "topic" | "entity";
  count: number;
}

export interface TopicStatus {
  files: number;
  unassigned: number;
  topics: number;
  building: boolean;
}

export const topics = {
  status: () => request<TopicStatus>("/topics/status"),
  build: () => request<{ topics: number; files: number; unnamed: number }>("/topics/build", { method: "POST" }),
  list: (kind?: "topic" | "entity") =>
    request<TopicWithCount[]>(`/topics${kind ? `?kind=${kind}` : ""}`),
};

// ─────────────────────────────────────
// Knowledge Nodes (V2.5 — category objects; the inbox's primary view)
// ─────────────────────────────────────
export interface SourceBrief {
  id: string;
  title: string;
  type: string;
  summary: string | null;
  status: string;
  path?: string | null;
}

export interface KnowledgeNode {
  id: string;
  name: string;
  summary: string | null;
  source_count: number;
  updated_at: string | null;
}

export interface KnowledgeNodeDetail extends Omit<KnowledgeNode, "source_count"> {
  sources: SourceBrief[];
}

export interface GraphEdge {
  source: string;
  target: string;
  weight: number;
}

export interface KnowledgeGraphData {
  nodes: KnowledgeNode[];
  edges: GraphEdge[];
}

export interface SourceNode {
  id: string;
  title: string;
  type: string;
  summary: string | null;
  entity_count: number;
}

export interface NodeSubGraph {
  id: string;
  name: string;
  summary: string | null;
  sources: SourceNode[];
  edges: GraphEdge[];
}

export const nodes = {
  list: () => request<KnowledgeNode[]>("/nodes"),
  graph: () => request<KnowledgeGraphData>("/nodes/graph"),
  get: (id: string) => request<KnowledgeNodeDetail>(`/nodes/${id}`),
  subgraph: (id: string) => request<NodeSubGraph>(`/nodes/${id}/graph`),
  delete: (id: string) => request(`/nodes/${id}`, { method: "DELETE" }),
};

// ─────────────────────────────────────
// Uploads
// ─────────────────────────────────────
export const uploads = {
  upload: (file: File, keepFile = false, title?: string) => {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("keep_file", keepFile ? "true" : "false");
    if (title) formData.append("title", title);
    return request<KnowledgeObject>("/upload", { method: "POST", formData });
  },
  status: (id: string) =>
    request<{ id: string; title: string; type: string; status: string; created_at: string }>(
      `/upload/${id}`
    ),
  delete: (id: string) => request(`/upload/${id}`, { method: "DELETE" }),
};
