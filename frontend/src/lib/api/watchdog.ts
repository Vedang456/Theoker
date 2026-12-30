import { request } from "./client";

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
  actions: ("preview" | "move" | "release")[];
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
    stage: "files" | "topics";
  };
  indexed?: number;
  new?: number;
  changed?: number;
  deleted?: number;
  changes?: number;
  unassigned?: number;
  first_build?: boolean;
}

export interface Folder {
  path: string;
  exists: boolean;
}

export interface Folders {
  watch: Folder[];
  never_send: Folder[];
}

export interface MoveTarget {
  path: string;
  kind: "file" | "folder";
  name: string;
  parent: string;
  stem: string;
  extension: string; // kept as it is
  warning: string | null;
}

export interface Moved {
  from: string;
  to: string;
  kind: "file" | "folder";
  files: number;
  undo: { action: "move" | "rename"; path: string; value: string };
}

export const watchdog = {
  moveOptions: (path: string) =>
    request<{ targets: MoveTarget[] }>(`/watchdog/move-options?path=${encodeURIComponent(path)}`),
  move: (path: string, folder: string) =>
    request<Moved>("/watchdog/move", { method: "POST", body: { path, folder } }),
  rename: (path: string, name: string) =>
    request<Moved>("/watchdog/rename", { method: "POST", body: { path, name } }),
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
