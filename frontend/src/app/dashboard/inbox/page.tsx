"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import {
  knowledge, uploads, nodes as nodesApi, topics as topicsApi,
  KnowledgeNode, KnowledgeNodeDetail, GraphEdge, SourceBrief,
} from "@/lib/api";
import KnowledgeGraph from "./KnowledgeGraph";

function fmtSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

// Shared card-chrome styles so the two input cards read as one consistent panel set.
const cardHeader: React.CSSProperties = {
  display: "flex", alignItems: "center", gap: 12,
  padding: "14px 20px", borderBottom: "1px solid var(--border-color)",
  background: "var(--bg-hover)",
};
const iconChip: React.CSSProperties = {
  width: 34, height: 34, flexShrink: 0, borderRadius: 8,
  background: "var(--accent-glow)", border: "1px solid var(--accent-border)",
  color: "var(--accent-secondary)", display: "grid", placeItems: "center", fontSize: "1rem",
};
const cardSubtitle: React.CSSProperties = {
  margin: 0, fontSize: "0.78rem", color: "var(--text-muted)",
};

export default function InboxPage() {
  const [nodeList, setNodeList] = useState<KnowledgeNode[]>([]);
  const [edges, setEdges] = useState<GraphEdge[]>([]);
  const [uncat, setUncat] = useState<SourceBrief[]>([]);
  const [view, setView] = useState<"graph" | "list">("graph");
  const [expanded, setExpanded] = useState<Record<string, KnowledgeNodeDetail | undefined>>({});

  const [staged, setStaged] = useState<File[]>([]);
  const [keepFile, setKeepFile] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [processing, setProcessing] = useState(false); // background categorisation in flight
  const [dragging, setDragging] = useState(false);

  const [noteTitle, setNoteTitle] = useState("");
  const [noteContent, setNoteContent] = useState("");

  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const loadGraph = useCallback(async () => {
    try {
      const [g, u] = await Promise.all([nodesApi.graph(), knowledge.uncategorized()]);
      setNodeList(g.nodes);
      setEdges(g.edges);
      setUncat(u);
    } catch (err) {
      console.error(err);
    }
  }, []);

  useEffect(() => {
    loadGraph();
    return () => { if (pollRef.current) clearInterval(pollRef.current); };
  }, [loadGraph]);

  // Live refresh: poll while background ingestion/categorisation settles so new
  // nodes appear without a manual reload.
  const startLivePolling = useCallback(() => {
    if (pollRef.current) clearInterval(pollRef.current);
    setProcessing(true);
    let ticks = 0;
    pollRef.current = setInterval(async () => {
      ticks += 1;
      await loadGraph();
      if (ticks >= 12 && pollRef.current) { // ~36s window
        clearInterval(pollRef.current);
        pollRef.current = null;
        setProcessing(false);
      }
    }, 3000);
  }, [loadGraph]);

  // ── Staging (review before pushing to DB) ──
  const addFiles = (picked: File[]) => {
    if (!picked.length) return;
    setStaged(prev => {
      const seen = new Set(prev.map(f => f.name + f.size));
      return [...prev, ...picked.filter(f => !seen.has(f.name + f.size))];
    });
  };
  const onPick = (e: React.ChangeEvent<HTMLInputElement>) => {
    addFiles(Array.from(e.target.files ?? []));
    e.target.value = "";
  };
  const removeStaged = (i: number) => setStaged(prev => prev.filter((_, idx) => idx !== i));

  const handleUploadStaged = async () => {
    if (!staged.length || uploading) return;
    setUploading(true);
    try {
      for (const file of staged) {
        await uploads.upload(file, keepFile);
      }
      setStaged([]);
      startLivePolling();
      await loadGraph();
    } catch (err) {
      alert("Upload failed: " + (err as Error).message);
    } finally {
      setUploading(false);
    }
  };

  const handleCreateNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!noteTitle || !noteContent) return;
    try {
      await knowledge.create({ title: noteTitle, content: noteContent, type: "note" });
      setNoteTitle("");
      setNoteContent("");
      startLivePolling();
    } catch {
      alert("Note creation failed");
    }
  };

  const toggleExpand = async (id: string) => {
    if (id in expanded) {
      setExpanded(prev => { const n = { ...prev }; delete n[id]; return n; });
      return;
    }
    setExpanded(prev => ({ ...prev, [id]: undefined }));
    try {
      const detail = await nodesApi.get(id);
      setExpanded(prev => ({ ...prev, [id]: detail }));
    } catch {
      setExpanded(prev => { const n = { ...prev }; delete n[id]; return n; });
    }
  };

  const handleDeleteSource = async (sourceId: string, nodeId: string, title: string) => {
    if (!confirm(`Delete the source "${title}"? Its category nodes will re-summarize (and disappear if left empty).`)) return;
    await knowledge.delete(sourceId);
    await loadGraph();
    try {
      const detail = await nodesApi.get(nodeId);
      setExpanded(prev => ({ ...prev, [nodeId]: detail }));
    } catch {
      setExpanded(prev => { const n = { ...prev }; delete n[nodeId]; return n; });
    }
  };

  const handleReprocess = async (id: string) => {
    await knowledge.reprocess(id);
    startLivePolling();
    await loadGraph();
  };

  const handleDeleteUncat = async (id: string, title: string) => {
    if (!confirm(`Delete source "${title}"?`)) return;
    await knowledge.delete(id);
    await loadGraph();
  };

  const [tidying, setTidying] = useState(false);
  const handleTidy = async () => {
    setTidying(true);
    try {
      const r = await topicsApi.normalize();
      await loadGraph();
      const merged = r.merges.reduce((a, m) => a + m.merged.length, 0);
      alert(merged ? `Merged ${merged} near-duplicate topic(s) into canonical nodes.` : "No near-duplicate topics to merge.");
    } catch (e) {
      alert("Tidy failed: " + (e as Error).message);
    } finally {
      setTidying(false);
    }
  };

  return (
    <div style={{ maxWidth: 980, width: "100%", margin: "0 auto" }}>
      <h2 style={{ marginBottom: 8 }}>Knowledge Inbox</h2>
      <p style={{ color: "var(--text-secondary)", fontSize: "0.88rem", marginBottom: 24 }}>
        Add information; Theoker assimilates it into category-based knowledge objects that evolve over time.
      </p>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20, marginBottom: 28 }}>
        {/* Add Source — stage, review, then push */}
        <div className="card" style={{ display: "flex", flexDirection: "column", padding: 0, overflow: "hidden" }}>
          <div style={cardHeader}>
            <span style={iconChip}>⬆</span>
            <div>
              <h3 style={{ margin: 0 }}>Add Source</h3>
              <p style={cardSubtitle}>Files become searchable knowledge</p>
            </div>
          </div>

          <div style={{ padding: 20, display: "flex", flexDirection: "column", gap: 14, flex: 1 }}>
            <label
              onDragOver={e => { e.preventDefault(); setDragging(true); }}
              onDragLeave={() => setDragging(false)}
              onDrop={e => { e.preventDefault(); setDragging(false); addFiles(Array.from(e.dataTransfer.files)); }}
              style={{
                flex: 1, minHeight: 150, display: "flex", flexDirection: "column", alignItems: "center",
                justifyContent: "center", gap: 8, textAlign: "center", cursor: "pointer", padding: 16,
                border: `1.5px dashed ${dragging ? "var(--accent-primary)" : "var(--border-color)"}`,
                borderRadius: "var(--radius-md)",
                background: dragging ? "var(--accent-glow)" : "var(--bg-hover)",
                transition: "border-color 0.15s ease, background 0.15s ease",
              }}
            >
              <input type="file" multiple onChange={onPick} style={{ display: "none" }} />
              <span style={{ fontSize: "1.7rem", lineHeight: 1, opacity: 0.85 }}>📄</span>
              <span style={{ fontSize: "0.9rem", color: "var(--text-secondary)" }}>
                Drag &amp; drop, or <span style={{ color: "var(--accent-secondary)", fontWeight: 600 }}>browse</span>
              </span>
              <span style={{ fontSize: "0.72rem", color: "var(--text-muted)", maxWidth: 280, lineHeight: 1.5 }}>
                PDF · DOCX · ODT · RTF · TXT · MD · CSV · code &amp; more
              </span>
            </label>

            <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: "0.82rem", color: "var(--text-secondary)", cursor: "pointer" }}>
              <input type="checkbox" checked={keepFile} onChange={e => setKeepFile(e.target.checked)} />
              Keep original files as backup
            </label>

            {staged.length > 0 && (
              <div style={{ display: "flex", flexDirection: "column", gap: 6, padding: 10, borderRadius: "var(--radius-sm)", background: "var(--bg-hover)", border: "1px solid var(--border-color)" }}>
                <span style={{ fontSize: "0.7rem", color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.5px" }}>
                  Staged ({staged.length})
                </span>
                {staged.map((f, i) => (
                  <div key={f.name + f.size} style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8, fontSize: "0.82rem" }}>
                    <span style={{ color: "var(--text-secondary)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                      {f.name} <span style={{ color: "var(--text-muted)" }}>· {fmtSize(f.size)}</span>
                    </span>
                    <button onClick={() => removeStaged(i)} title="Remove" style={{ background: "none", border: "none", color: "var(--text-muted)", cursor: "pointer", fontSize: "1rem", flexShrink: 0 }}>×</button>
                  </div>
                ))}
              </div>
            )}

            <button
              className="btn btn-primary"
              style={{ marginTop: "auto" }}
              disabled={!staged.length || uploading}
              onClick={handleUploadStaged}
            >
              {uploading
                ? "Adding…"
                : staged.length
                  ? `Add ${staged.length} ${staged.length === 1 ? "file" : "files"} to Knowledge`
                  : "Add to Knowledge"}
            </button>
          </div>
        </div>

        {/* Quick Note */}
        <div className="card" style={{ display: "flex", flexDirection: "column", padding: 0, overflow: "hidden" }}>
          <div style={cardHeader}>
            <span style={iconChip}>✎</span>
            <div>
              <h3 style={{ margin: 0 }}>Quick Note</h3>
              <p style={cardSubtitle}>Jot a thought; Theoker categorizes it</p>
            </div>
          </div>
          <form onSubmit={handleCreateNote} style={{ padding: 20, display: "flex", flexDirection: "column", gap: 12, flex: 1 }}>
            <input className="input" placeholder="Note Title" value={noteTitle} onChange={e => setNoteTitle(e.target.value)} required />
            <textarea
              className="input"
              placeholder="Write your note here..."
              style={{ flex: 1, minHeight: 150, resize: "vertical" }}
              value={noteContent}
              onChange={e => setNoteContent(e.target.value)}
              required
            />
            <button type="submit" className="btn btn-primary" style={{ marginTop: "auto" }}>Save Note</button>
          </form>
        </div>
      </div>

      {uncat.length > 0 && (
        <div className="card" style={{ marginBottom: 24, borderColor: "var(--warning)" }}>
          <strong>Uncategorized sources ({uncat.length})</strong>
          <p style={{ fontSize: "0.82rem", color: "var(--text-secondary)", marginTop: 6 }}>
            Added but not yet sorted into category nodes. If this persists, it&apos;s the hosted-LLM
            daily limit — retry per item below (or once your quota resets).
          </p>
          <div style={{ display: "flex", flexDirection: "column", gap: 8, marginTop: 12 }}>
            {uncat.map(s => (
              <div key={s.id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, fontSize: "0.85rem" }}>
                <div style={{ display: "flex", gap: 8, alignItems: "center", minWidth: 0 }}>
                  <span style={{ fontSize: "0.66rem", background: "var(--bg-hover)", padding: "2px 6px", borderRadius: 4, textTransform: "uppercase" }}>{s.type}</span>
                  <span style={{ color: "var(--text-secondary)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{s.title}</span>
                  {s.status === "failed" && <span style={{ color: "var(--error)", fontSize: "0.72rem" }}>failed</span>}
                </div>
                <div style={{ display: "flex", gap: 4, flexShrink: 0 }}>
                  <button className="btn btn-ghost" style={{ fontSize: "0.75rem", padding: "2px 8px", color: "var(--accent-secondary)" }} onClick={() => handleReprocess(s.id)}>Categorize</button>
                  <button className="btn btn-ghost" style={{ fontSize: "0.75rem", padding: "2px 8px", color: "var(--error)" }} onClick={() => handleDeleteUncat(s.id, s.title)}>Delete</button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
        <h3>
          Knowledge Objects <span style={{ color: "var(--text-muted)", fontWeight: 400 }}>· by category</span>
          {processing && <span style={{ fontSize: "0.75rem", color: "var(--accent-secondary)", marginLeft: 10 }}>● categorising…</span>}
        </h3>
        <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
          <button className="btn" style={{ fontSize: "0.8rem", padding: "5px 12px", background: view === "graph" ? "var(--accent-primary)" : "var(--bg-hover)", color: view === "graph" ? "var(--accent-contrast)" : "var(--text-secondary)" }} onClick={() => setView("graph")}>◍ Graph</button>
          <button className="btn" style={{ fontSize: "0.8rem", padding: "5px 12px", background: view === "list" ? "var(--accent-primary)" : "var(--bg-hover)", color: view === "list" ? "var(--accent-contrast)" : "var(--text-secondary)" }} onClick={() => setView("list")}>☰ List</button>
          <button className="btn btn-ghost" style={{ fontSize: "0.8rem" }} disabled={tidying} onClick={handleTidy} title="Merge near-duplicate topics">{tidying ? "…" : "✦ Tidy"}</button>
          <button className="btn btn-ghost" style={{ fontSize: "0.8rem" }} onClick={loadGraph} title="Refresh">↻</button>
        </div>
      </div>

      {view === "graph" ? (
        <KnowledgeGraph nodes={nodeList} edges={edges} />
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          {nodeList.length === 0 ? (
            <p style={{ color: "var(--text-muted)" }}>
              No knowledge yet. Add a source or note — new items are categorised in the background.
            </p>
          ) : (
            nodeList.map(node => {
              const isOpen = node.id in expanded;
              const detail = expanded[node.id];
              return (
                <div key={node.id} className="card" style={{ padding: "16px" }}>
                  <div style={{ cursor: "pointer" }} onClick={() => toggleExpand(node.id)}>
                    <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                      <span style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>{isOpen ? "▼" : "▶"}</span>
                      <strong style={{ fontSize: "1.05rem", color: "var(--accent-secondary)" }}># {node.name}</strong>
                      <span style={{ fontSize: "0.72rem", color: "var(--text-muted)" }}>
                        {node.source_count} {node.source_count === 1 ? "source" : "sources"}
                      </span>
                    </div>
                    {node.summary && (
                      <p style={{ fontSize: "0.88rem", color: "var(--text-secondary)", lineHeight: 1.5, marginTop: 8, marginLeft: 24 }}>
                        {node.summary}
                      </p>
                    )}
                  </div>

                  {isOpen && (
                    <div style={{ marginTop: 14, marginLeft: 24, paddingTop: 12, borderTop: "1px solid var(--border-color)" }}>
                      {detail === undefined ? (
                        <p style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>Loading sources…</p>
                      ) : detail.sources.length === 0 ? (
                        <p style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>No sources.</p>
                      ) : (
                        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                          <span style={{ fontSize: "0.72rem", color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.5px" }}>Sources</span>
                          {detail.sources.map(s => (
                            <div key={s.id} style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8, fontSize: "0.85rem" }}>
                              <div style={{ display: "flex", alignItems: "center", gap: 8, minWidth: 0 }}>
                                <span style={{ fontSize: "0.66rem", background: "var(--bg-hover)", padding: "2px 6px", borderRadius: 4, textTransform: "uppercase" }}>{s.type}</span>
                                <span style={{ color: "var(--text-secondary)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{s.title}</span>
                              </div>
                              <button className="btn btn-ghost" style={{ fontSize: "0.75rem", padding: "2px 8px", color: "var(--error)", flexShrink: 0 }} onClick={() => handleDeleteSource(s.id, node.id, s.title)}>
                                Delete
                              </button>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>
      )}
    </div>
  );
}
