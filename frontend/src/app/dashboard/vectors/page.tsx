"use client";

import { useCallback, useEffect, useState } from "react";
import { vectors, VectorMapData, VectorPoint } from "@/lib/api";
import { ADDED_EVENT } from "../capture/Capture";
import VectorCanvas, { sourceColor } from "./VectorCanvas";
import IndexPanel from "../files/IndexPanel";
import SearchBox from "./SearchBox";

export default function VectorMapPage() {
  const [data, setData] = useState<VectorMapData | null>(null);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState<VectorPoint | null>(null);
  const [sourceId, setSourceId] = useState<string | null>(null);

  const load = useCallback(
    () =>
      vectors
        .map()
        .then((map) => {
          setData(map);
          setError("");
        })
        .catch((err) => setError((err as Error).message)),
    [],
  );

  useEffect(() => {
    load();
    // New items are embedded in the background, so look again shortly after.
    let timers: ReturnType<typeof setTimeout>[] = [];
    const onAdded = () => {
      timers = [2000, 6000, 15000].map((ms) => setTimeout(load, ms));
    };
    window.addEventListener(ADDED_EVENT, onAdded);
    return () => {
      window.removeEventListener(ADDED_EVENT, onAdded);
      timers.forEach(clearTimeout);
    };
  }, [load]);

  const sources = data ? [...new Map(data.points.map((p) => [p.source_id, p.title]))] : [];
  const neighbours =
    data && selected
      ? data.edges
          .filter((e) => e.a === selected.id || e.b === selected.id)
          .map((e) => ({ point: data.points.find((p) => p.id === (e.a === selected.id ? e.b : e.a)), similarity: e.similarity }))
          .sort((a, b) => b.similarity - a.similarity)
      : [];
  const panel: React.CSSProperties = { border: "1px solid var(--border-color)", borderRadius: "var(--radius-md)", background: "var(--bg-card)" };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 12, minHeight: "100%" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", gap: 12 }}>
        <div>
          <h2 style={{ marginBottom: 4 }}>Vector Map</h2>
          <p style={{ color: "var(--text-secondary)", fontSize: "0.85rem" }}>
            Each dot is a stored chunk. Lines join it to its closest matches. Dot positions are a flattened view, so
            trust the lines and scores over distance.
          </p>
          {data && data.total > 0 && (
            <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", marginTop: 4 }}>
              {data.points.length < data.total ? `${data.points.length} newest of ${data.total}` : data.total} vectors ·{" "}
              {data.model} · {data.dimensions} dimensions
            </p>
          )}
        </div>
        <button className="btn btn-ghost" onClick={load} title="Refresh">↻</button>
      </div>

      <IndexPanel onDone={load} />
      <SearchBox />

      {error && <p style={{ color: "var(--error)" }}>Could not load the map: {error}</p>}

      {data && data.points.length === 0 ? (
        <p style={{ color: "var(--text-muted)" }}>The vector store is empty. Build the vector map above.</p>
      ) : (
        data && (
          <div style={{ height: 520, flexShrink: 0, display: "flex", gap: 12 }}>
            <div style={{ ...panel, flex: 1, minWidth: 0 }}>
              <VectorCanvas data={data} selectedId={selected?.id ?? null} sourceId={sourceId} onSelect={setSelected} />
            </div>
            <aside style={{ ...panel, width: 280, flexShrink: 0, overflowY: "auto", padding: 14, fontSize: "0.82rem" }}>
              {selected ? (
                <>
                  <button className="btn btn-ghost" style={{ fontSize: "0.75rem", padding: "2px 8px" }} onClick={() => setSelected(null)}>← All sources</button>
                  <p style={{ fontWeight: 600, marginTop: 8 }}>{selected.title}</p>
                  <p style={{ color: "var(--text-muted)", fontSize: "0.72rem" }}>chunk {selected.chunk_index + 1}</p>
                  <p style={{ color: "var(--text-secondary)", whiteSpace: "pre-wrap", overflowWrap: "anywhere", margin: "8px 0 14px" }}>{selected.text}</p>
                  <p style={{ fontWeight: 600, marginBottom: 6 }}>Closest matches</p>
                  {neighbours.map(({ point, similarity }) =>
                    point ? (
                      <button key={point.id} className="btn btn-ghost" style={{ width: "100%", justifyContent: "space-between", padding: "4px 6px", fontSize: "0.78rem" }} onClick={() => setSelected(point)}>
                        <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{point.title}</span>
                        <span style={{ color: "var(--text-muted)" }}>{similarity.toFixed(2)}</span>
                      </button>
                    ) : null,
                  )}
                </>
              ) : (
                <>
                  <p style={{ fontWeight: 600, marginBottom: 8 }}>Sources ({sources.length})</p>
                  {sources.map(([id, title]) => (
                    <button key={id} className="btn btn-ghost" style={{ width: "100%", justifyContent: "flex-start", padding: "4px 6px", fontSize: "0.78rem", background: sourceId === id ? "var(--bg-hover)" : "transparent" }} onClick={() => setSourceId(sourceId === id ? null : id)}>
                      <span style={{ width: 10, height: 10, borderRadius: "50%", background: sourceColor(id), flexShrink: 0 }} />
                      <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{title}</span>
                    </button>
                  ))}
                  <p style={{ color: "var(--text-muted)", marginTop: 12 }}>Click a dot to read the chunk. Drag to pan, scroll to zoom.</p>
                </>
              )}
            </aside>
          </div>
        )
      )}
    </div>
  );
}
