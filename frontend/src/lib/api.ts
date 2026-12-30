/**
 * Theoker API client — all backend communication goes through here.
 */

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface RequestOptions {
  method?: string;
  body?: unknown;
  headers?: Record<string, string>;
  formData?: FormData;
}

class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(endpoint: string, options: RequestOptions = {}): Promise<T> {
  const token = typeof window !== "undefined" ? localStorage.getItem("theoker_token") : null;

  const headers: Record<string, string> = {
    ...options.headers,
  };

  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const fetchOptions: RequestInit = {
    method: options.method || "GET",
    headers,
  };

  if (options.formData) {
    fetchOptions.body = options.formData;
  } else if (options.body) {
    headers["Content-Type"] = "application/json";
    fetchOptions.body = JSON.stringify(options.body);
    fetchOptions.headers = headers;
  }

  const response = await fetch(`${API_BASE}${endpoint}`, fetchOptions);

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: "Request failed" }));
    throw new ApiError(error.detail || "Request failed", response.status);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json();
}

// ─────────────────────────────────────
// Auth
// ─────────────────────────────────────
export const auth = {
  config: () => request<{ auth_enabled: boolean }>("/auth/config"),

  register: (data: { name: string; email: string; password: string }) =>
    request("/auth/register", { method: "POST", body: data }),

  login: (data: { email: string; password: string }) =>
    request<{ access_token: string; token_type: string }>("/auth/login", {
      method: "POST",
      body: data,
    }),

  me: () => request<{ id: string; name: string; email: string; created_at: string }>("/auth/me"),
};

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

export interface NormalizeResult {
  merges: { into: string; merged: string[] }[];
  pairs: { a: string; b: string; sim: number }[];
  threshold: number;
}

export const topics = {
  list: (kind?: "topic" | "entity") =>
    request<TopicWithCount[]>(`/topics${kind ? `?kind=${kind}` : ""}`),
  normalize: () => request<NormalizeResult>("/topics/normalize", { method: "POST" }),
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

// ─────────────────────────────────────
// Search
// ─────────────────────────────────────
export interface SearchResult {
  knowledge_object_id: string;
  title: string;
  type: string;
  chunk_text: string;
  score: number;
  user_id: string;
  path: string | null;
}

export interface SearchResponse {
  query: string;
  mode: string;
  results: SearchResult[];
  total: number;
}

export const search = {
  query: (params: { query: string; mode?: string }) => {
    const searchParams = new URLSearchParams({ query: params.query });
    if (params.mode) searchParams.set("mode", params.mode);
    return request<SearchResponse>(`/search?${searchParams.toString()}`);
  },
};

// ─────────────────────────────────────
// Vector map (what is in the vector store)
// ─────────────────────────────────────
export interface VectorPoint {
  id: string;
  source_id: string;
  title: string;
  chunk_index: number;
  text: string;
  x: number;
  y: number;
}

export interface VectorMapData {
  points: VectorPoint[];
  edges: { a: string; b: string; similarity: number }[];
  total: number;
  model: string;
  dimensions: number;
}

export const vectors = {
  map: () => request<VectorMapData>("/vectors/map"),
};

// ─────────────────────────────────────
// Chat
// ─────────────────────────────────────
export interface SourceReference {
  knowledge_object_id: string;
  title: string;
  chunk_text: string;
  relevance_score: number;
  path?: string | null;
}

export interface ChatResponse {
  answer: string;
  sources: SourceReference[];
}

export interface ChatStreamHandlers {
  onSources?: (sources: SourceReference[]) => void;
  onToken?: (delta: string) => void;
  onDone?: () => void;
  onError?: (detail: string) => void;
}

// Chat is ephemeral — turns are not persisted. The thread lives only in client state.
export const chat = {
  send: (data: { message: string }) =>
    request<ChatResponse>("/chat", { method: "POST", body: data }),

  /**
   * Streaming RAG chat (Server-Sent Events). Sources arrive first, then answer tokens
   * stream in for a ChatGPT-style typewriter UX. Returns when the stream completes.
   */
  stream: async (
    data: { message: string },
    handlers: ChatStreamHandlers,
  ): Promise<void> => {
    const token = typeof window !== "undefined" ? localStorage.getItem("theoker_token") : null;
    const res = await fetch(`${API_BASE}/chat/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(data),
    });

    if (!res.ok || !res.body) {
      const err = await res.json().catch(() => ({ detail: "Stream failed" }));
      handlers.onError?.(err.detail || "Stream failed");
      return;
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    // SSE frames are separated by a blank line; each frame has `event:` + `data:` lines.
    const dispatch = (frame: string) => {
      let event = "message";
      const dataLines: string[] = [];
      for (const line of frame.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
      }
      if (!dataLines.length) return;
      const payload = JSON.parse(dataLines.join("\n"));
      if (event === "sources") handlers.onSources?.(payload);
      else if (event === "token") handlers.onToken?.(payload);
      else if (event === "done") handlers.onDone?.();
      else if (event === "error") handlers.onError?.(payload.detail);
    };

    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let sep: number;
      while ((sep = buffer.indexOf("\n\n")) !== -1) {
        const frame = buffer.slice(0, sep);
        buffer = buffer.slice(sep + 2);
        if (frame.trim()) dispatch(frame);
      }
    }
    if (buffer.trim()) dispatch(buffer);
  },
};

// ─────────────────────────────────────
// Watchdog (local files)
// ─────────────────────────────────────
export type FileState =
  | "cataloged" | "loading" | "loaded" | "changed" | "missing" | "failed" | "never_send" | "unsupported";

export interface WatchedFile {
  path: string;
  name: string;
  size: number;
  modified: string | null;
  state: FileState;
  knowledge_id: string | null;
  error: string | null;
}

export interface Catalog {
  folders: { path: string; exists: boolean }[];
  never_send: string[];
  cataloged: number;
  loaded: number;
  used_bytes: number;
  limit_bytes: number;
  matching: number;
  files: WatchedFile[];
}

export interface FilePreview {
  characters: number;
  chunks: number;
  hidden: Record<string, number>;
  sample: string;
}

export interface FileSuggestion {
  path: string;
  name: string;
  terms: string[];
  hidden: number;
  never_send: boolean;
}

export interface IndexStatus {
  configured: boolean;
  progress: {
    running: boolean;
    total: number;
    done: number;
    skipped: number;
    removed: number;
    error: string | null;
  };
  indexed?: number;
  new?: number;
  changed?: number;
  deleted?: number;
}

export interface Folder {
  path: string;
  exists: boolean;
}

export interface Folders {
  watch: Folder[];
  never_send: Folder[];
}

export const watchdog = {
  folders: () => request<Folders>("/watchdog/folders"),
  saveFolders: (watch: string[], neverSend: string[]) =>
    request<Folders>("/watchdog/folders", { method: "PUT", body: { watch, never_send: neverSend } }),
  indexStatus: (code: boolean, fresh = false) =>
    request<IndexStatus>(`/watchdog/index?include_code=${code}&fresh=${fresh}`),
  indexStart: (code: boolean) => request("/watchdog/index", { method: "POST", body: { include_code: code } }),
  indexStop: () => request("/watchdog/index/stop", { method: "POST" }),
  suggest: (question: string) =>
    request<FileSuggestion[]>("/watchdog/suggest", { method: "POST", body: { question } }),
  list: (q = "") => request<Catalog>(`/watchdog?q=${encodeURIComponent(q)}`),
  preview: (path: string) => request<FilePreview>("/watchdog/preview", { method: "POST", body: { path } }),
  load: (path: string) => request("/watchdog/load", { method: "POST", body: { path, approved: true } }),
  release: (path: string) => request<void>("/watchdog/release", { method: "POST", body: { path } }),
};

// ─────────────────────────────────────
// Flow (what each part is doing)
// ─────────────────────────────────────
export interface FlowStep {
  from: string;
  to: string;
  title: string;
  detail: string;
  data: string | null;
}

export interface FlowEvent {
  id: number;
  time: string;
  module: string;
  source: string | null;
  title: string;
  detail: string;
  sent: string | null;
}

export interface FlowStatus {
  openai_key: boolean;
  sources: number;
  chunks: number;
  watch_folders: number;
}

export const flow = {
  status: () => request<FlowStatus>("/flow/status"),
  events: (after = 0) => request<FlowEvent[]>(`/flow/events?after=${after}`),
  simulate: (text: string, kind: "document" | "question") =>
    request<FlowStep[]>("/flow/simulate", { method: "POST", body: { text, kind } }),
};
