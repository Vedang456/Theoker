import { request } from "./client";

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
