"use client";

import Link from "next/link";
import { useState, useEffect, useCallback } from "react";
import {
  knowledge, nodes as nodesApi, topics as topicsApi,
  KnowledgeNode, KnowledgeNodeDetail, SourceBrief,
} from "@/lib/api";
import { ADDED_EVENT } from "../capture/Capture";

export default function InboxPage() {
  const [nodeList, setNodeList] = useState<KnowledgeNode[]>([]);
  const [uncat, setUncat] = useState<SourceBrief[]>([]);
  const [expanded, setExpanded] = useState<Record<string, KnowledgeNodeDetail | undefined>>({});

  const loadGraph = useCallback(
    () =>
      Promise.all([nodesApi.list(), knowledge.uncategorized()])
        .then(([n, u]) => {
          setNodeList(n);
          setUncat(u);
        })
        .catch((err) => console.error(err)),
    [],
  );

  useEffect(() => {
    loadGraph();
    // Something was added from the capture dialog. The second load covers a slow commit.
    let later: ReturnType<typeof setTimeout>;
    const onAdded = () => {
      loadGraph();
      later = setTimeout(loadGraph, 1500);
    };
    window.addEventListener(ADDED_EVENT, onAdded);
    return () => {
      window.removeEventListener(ADDED_EVENT, onAdded);
      clearTimeout(later);
    };
  }, [loadGraph]);

  // Live refresh for as long as anything is still being processed.
  const processing = uncat.some((s) => s.status === "processing");
  useEffect(() => {
    if (!processing) return;
    const id = setInterval(loadGraph, 3000);
    return () => clearInterval(id);
  }, [processing, loadGraph]);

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
        Press <strong>N</strong>, or drop or paste anything into the app. It is sorted into topics automatically. Files indexed from your computer are not sorted into
        topics: search them on the <Link href="/dashboard/vectors">Vector map</Link>.
      </p>

      {uncat.length > 0 && (
        <div className="card" style={{ marginBottom: 24, borderColor: "var(--warning)" }}>
          <strong>{processing ? "Processing" : "Not categorised yet"} ({uncat.length})</strong>
          <p style={{ fontSize: "0.82rem", color: "var(--text-secondary)", marginTop: 6 }}>
            Items appear in their topics once processed. If one stays here, retry it.
          </p>
          <div style={{ display: "flex", flexDirection: "column", gap: 8, marginTop: 12 }}>
            {uncat.map(s => (
              <div key={s.id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, fontSize: "0.85rem" }}>
                <div style={{ display: "flex", gap: 8, alignItems: "center", minWidth: 0 }}>
                  <span style={{ fontSize: "0.66rem", background: "var(--bg-hover)", padding: "2px 6px", borderRadius: 4, textTransform: "uppercase" }}>{s.type}</span>
                  <span style={{ color: "var(--text-secondary)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{s.title}</span>
                  {s.status === "processing" && <span style={{ color: "var(--accent-secondary)", fontSize: "0.72rem" }}>processing…</span>}
                  {s.status === "failed" && <span style={{ color: "var(--error)", fontSize: "0.72rem" }}>failed</span>}
                </div>
                <div style={{ display: s.status === "processing" ? "none" : "flex", gap: 4, flexShrink: 0 }}>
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
          <button className="btn btn-ghost" style={{ fontSize: "0.8rem" }} disabled={tidying} onClick={handleTidy} title="Merge near-duplicate topics">{tidying ? "…" : "✦ Tidy"}</button>
          <button className="btn btn-ghost" style={{ fontSize: "0.8rem" }} onClick={loadGraph} title="Refresh">↻</button>
        </div>
      </div>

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
    </div>
  );
}
