"use client";

import { useState } from "react";
import { chat, ChatResponse, FileSuggestion, watchdog } from "@/lib/api";
import Markdown from "./Markdown";

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  sources?: ChatResponse["sources"];
}

interface Offer {
  question: string;
  files: FileSuggestion[];
  chosen: string[];
}

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/** Load the chosen files and wait until they can be searched. */
async function loadFiles(paths: string[]): Promise<string[]> {
  for (const path of paths) await watchdog.load(path);
  for (let attempt = 0; attempt < 90; attempt++) {
    const { files } = await watchdog.list();
    const mine = files.filter((f) => paths.includes(f.path));
    if (mine.every((f) => f.state !== "loading")) {
      return mine.filter((f) => f.state === "failed").map((f) => `${f.name}: ${f.error ?? "failed"}`);
    }
    await wait(1000);
  }
  return ["Loading is taking too long. Check the Files screen."];
}

/** The passages the answer cites, keeping their numbers, with where each file is. */
function Sources({ message }: { message: ChatMessage }) {
  const cited = new Set([...message.content.matchAll(/\[(\d+)\]/g)].map((m) => Number(m[1])));
  const sources = (message.sources ?? [])
    .map((source, i) => ({ ...source, number: i + 1 }))
    .filter((source) => cited.has(source.number));
  if (!sources.length) return null;
  return (
    <div style={{ marginTop: 12, paddingTop: 12, borderTop: "1px solid var(--border-color)" }}>
      <strong style={{ fontSize: "0.75rem", textTransform: "uppercase", color: "var(--text-secondary)" }}>Sources</strong>
      <ol style={{ margin: 0, paddingLeft: 20, marginTop: 4, fontSize: "0.85rem", color: "var(--text-secondary)" }}>
        {sources.map((src) => (
          <li key={src.number} value={src.number} style={{ overflowWrap: "anywhere" }}>
            {src.title}
            {src.path && <span style={{ display: "block", fontSize: "0.75rem" }}>{src.path}</span>}
          </li>
        ))}
      </ol>
    </div>
  );
}

export default function ChatPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [streaming, setStreaming] = useState(false);
  const [offer, setOffer] = useState<Offer | null>(null);
  const [working, setWorking] = useState("");

  // Chat is ephemeral: the thread lives only in this component's state. "Clear" wipes
  // it; a page refresh does the same. The durable knowledge is the Inbox, not the chat.
  const clearChat = () => {
    setMessages([]);
    setInput("");
    setOffer(null);
  };

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const question = input.trim();
    setInput("");
    setMessages(prev => [...prev, { role: "user", content: question }]);
    setLoading(true);
    // Look on this computer first. Unavailable (e.g. login switched on) just means no offer.
    const files = await watchdog.suggest(question).catch(() => [] as FileSuggestion[]);
    setLoading(false);
    if (files.some(f => !f.never_send)) {
      setOffer({ question, files, chosen: files.filter(f => !f.never_send).map(f => f.path) });
    } else {
      await answer(question);
    }
  };

  const loadAndAnswer = async (chosen: Offer) => {
    setOffer(null);
    setLoading(true);
    setWorking(`Loading ${chosen.chosen.length} file(s)…`);
    let failed: string[];
    try {
      failed = await loadFiles(chosen.chosen);
    } catch (err) {
      failed = [err instanceof Error ? err.message : "Loading failed"];
    }
    setWorking("");
    if (failed.length) {
      setMessages(prev => [...prev, { role: "assistant", content: `⚠️ ${failed.join("; ")}` }]);
    }
    await answer(chosen.question);
  };

  const answer = async (question: string) => {
    setOffer(null);
    // An empty assistant bubble that tokens stream into.
    setMessages(prev => [...prev, { role: "assistant", content: "" }]);
    setLoading(true);
    setStreaming(true);

    try {
      await chat.stream(
        { message: question },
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
            <p>Hello! I am Helios. Ask about your indexed files, or anything else.</p>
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

            <Sources message={msg} />
          </div>
        ))}

        {working && <p style={{ color: "var(--text-secondary)" }}>{working}</p>}

        {offer && (
          <div style={{ alignSelf: "flex-start", maxWidth: "80%", background: "var(--bg-card)", border: "1px solid var(--accent-border)", borderRadius: 12, padding: "12px 16px" }}>
            <p><strong>Found on your computer, not loaded yet</strong></p>
            <ul style={{ listStyle: "none", margin: "8px 0" }}>
              {offer.files.map(file => (
                <li key={file.path} style={{ marginBottom: 6 }}>
                  <label style={{ display: "flex", gap: 8, alignItems: "flex-start", overflowWrap: "anywhere" }}>
                    <input
                      type="checkbox"
                      disabled={file.never_send}
                      checked={offer.chosen.includes(file.path)}
                      onChange={e => setOffer({
                        ...offer,
                        chosen: e.target.checked ? [...offer.chosen, file.path] : offer.chosen.filter(p => p !== file.path),
                      })}
                    />
                    <span>
                      {file.path}
                      <span style={{ display: "block", fontSize: "0.8rem", color: "var(--text-secondary)" }}>
                        {file.never_send
                          ? "In a never-send folder, so it is not used"
                          : `Matches ${file.terms.join(", ")}${file.hidden ? ` · ${file.hidden} value(s) will be hidden` : ""}`}
                      </span>
                    </span>
                  </label>
                </li>
              ))}
            </ul>
            <p style={{ fontSize: "0.8rem", color: "var(--text-secondary)", marginBottom: 8 }}>
              Loading sends the file&apos;s text, masked, to OpenAI.
            </p>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              <button className="btn btn-primary" disabled={!offer.chosen.length} onClick={() => loadAndAnswer(offer)}>
                Load and answer
              </button>
              <button className="btn btn-ghost" onClick={() => answer(offer.question)}>Answer without them</button>
            </div>
          </div>
        )}
      </div>

      <form onSubmit={handleSend} style={{ display: "flex", gap: 12, marginTop: "auto" }}>
        <input
          className="input"
          style={{ flex: 1, minWidth: 0 }}
          placeholder="Ask a question..."
          value={input}
          onChange={e => setInput(e.target.value)}
          disabled={loading || !!offer}
        />
        <button type="submit" className="btn btn-primary" disabled={loading || !!offer || !input.trim()}>
          Send
        </button>
      </form>
    </div>
  );
}
