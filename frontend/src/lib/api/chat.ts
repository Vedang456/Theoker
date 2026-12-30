import { API_BASE, request } from "./client";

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
