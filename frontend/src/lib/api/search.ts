import { request } from "./client";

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
  id: string; // the file's entry
  title: string;
  path: string | null;
  topic: string;
  folder: string;
  kind: string;
  chunks: number;
  text: string;
  x: number;
  y: number;
}

export interface Group {
  value: string;
  count: number;
}

export interface VectorMapData {
  points: VectorPoint[];
  total_chunks: number;
  model: string;
  dimensions: number;
  method: string;
  groups: Record<"topic" | "folder" | "kind", Group[]>;
}

export const vectors = {
  map: () => request<VectorMapData>("/vectors/map"),
};
