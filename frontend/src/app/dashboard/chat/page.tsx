"use client";

import { useState } from "react";
import { chat, ChatResponse } from "@/lib/api";
import Markdown from "./Markdown";

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  sources?: ChatResponse["sources"];
}

export default function ChatPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [streaming, setStreaming] = useState(false);

  // Chat is ephemeral: the thread lives only in this component's state. "Clear" wipes
  // it; a page refresh does the same. The durable knowledge is the Inbox, not the chat.
  const clearChat = () => {
    setMessages([]);
    setInput("");
  };

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const userMessage = input.trim();
    setInput("");
    // Push the user bubble + an empty assistant bubble we'll stream tokens into.
    setMessages(prev => [...prev, { role: "user", content: userMessage }, { role: "assistant", content: "" }]);
    setLoading(true);
    setStreaming(true);

    try {
      await chat.stream(
        { message: userMessage },
        {
          onSources: (sources) => {
            setMessages(prev => {
              const next = [...prev];
              next[next.length - 1] = { ...next[next.length - 1], sources };
              return next;
            });
          },
          onToken: (delta) => {
            // First token arrived → drop the "thinking" indicator.
            setLoading(false);
            setMessages(prev => {
              const next = [...prev];
              const last = next[next.length - 1];
              next[next.length - 1] = { ...last, content: last.content + delta };
              return next;
            });
          },
          onError: (detail) => {
            setMessages(prev => {
              const next = [...prev];
              next[next.length - 1] = { role: "assistant", content: `⚠️ ${detail}` };
              return next;
            });
          },
        },
      );
    } catch (err) {
      const detail = err instanceof Error ? err.message : "Failed to get response from Helios.";
      setMessages(prev => {
        const next = [...prev];
        next[next.length - 1] = { role: "assistant", content: `⚠️ ${detail}` };
        return next;
      });
    } finally {
      setLoading(false);
      setStreaming(false);
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", flex: 1, minWidth: 0, minHeight: 0, width: "100%" }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 16 }}>
        <h2 style={{ margin: 0 }}>Helios Chat</h2>
        <button
          className="btn btn-ghost"
          style={{ fontSize: "0.8rem" }}
          onClick={clearChat}
          disabled={!messages.length || streaming}
          title="Clear this conversation"
        >
          Clear
        </button>
      </div>

      <div style={{ flex: 1, overflowY: "auto", display: "flex", flexDirection: "column", gap: 16, paddingBottom: 24 }}>
        {messages.length === 0 && (
          <div style={{ margin: "auto", textAlign: "center", color: "var(--text-muted)" }}>
            <span style={{ fontSize: "2rem", display: "block", marginBottom: 8 }}>✨</span>
            <p>Hello! I am Helios. Ask me anything about your knowledge base.</p>
          </div>
        )}

        {messages.map((msg, idx) => (
          <div
            key={idx}
            style={{
              alignSelf: msg.role === "user" ? "flex-end" : "flex-start",
              maxWidth: "80%",
              background: msg.role === "user" ? "var(--accent-primary)" : "var(--bg-card)",
              color: msg.role === "user" ? "var(--accent-contrast)" : "var(--text-primary)",
              padding: "12px 16px",
              borderRadius: "12px",
              border: msg.role === "assistant" ? "1px solid var(--border-color)" : "none",
            }}
          >
            {msg.role === "assistant" ? (
              msg.content ? (
                <div style={{ lineHeight: 1.6 }}>
                  <Markdown text={msg.content} />
                  {streaming && idx === messages.length - 1 && <span className="stream-cursor" />}
                </div>
              ) : (
                <p style={{ lineHeight: 1.6, color: "var(--text-secondary)" }}>Helios is thinking…</p>
              )
            ) : (
              <p style={{ lineHeight: 1.6, whiteSpace: "pre-wrap" }}>{msg.content}</p>
            )}

            {msg.sources && msg.sources.length > 0 && (
              <div style={{ marginTop: 12, paddingTop: 12, borderTop: "1px solid var(--border-color)" }}>
                <strong style={{ fontSize: "0.75rem", textTransform: "uppercase", color: "var(--text-secondary)" }}>Sources</strong>
                <ul style={{ margin: 0, paddingLeft: 20, marginTop: 4, fontSize: "0.85rem", color: "var(--text-secondary)" }}>
                  {msg.sources.map((src, i) => (
                    <li key={i}>{src.title} (score: {src.relevance_score.toFixed(2)})</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        ))}
      </div>

      <form onSubmit={handleSend} style={{ display: "flex", gap: 12, marginTop: "auto" }}>
        <input
          className="input"
          style={{ flex: 1, minWidth: 0 }}
          placeholder="Ask a question..."
          value={input}
          onChange={e => setInput(e.target.value)}
          disabled={loading}
        />
        <button type="submit" className="btn btn-primary" disabled={loading || !input.trim()}>
          Send
        </button>
      </form>
    </div>
  );
}
