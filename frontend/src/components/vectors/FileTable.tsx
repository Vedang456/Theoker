"use client";

import { useState } from "react";
import type { VectorPoint } from "@/lib/api";
import styles from "../panels.module.css";

const STEP = 100;

interface Props {
  points: VectorPoint[]; // the ones the filters show
  selectedId: string | null;
  onSelect: (point: VectorPoint) => void;
  onMove: (path: string) => void;
}

/** Everything behind the dots, as a list to scroll through and check. */
export default function FileTable({ points, selectedId, onSelect, onMove }: Props) {
  const [limit, setLimit] = useState(STEP);
  const rows = [...points].sort((a, b) => a.topic.localeCompare(b.topic) || a.title.localeCompare(b.title));

  return (
    <footer className={styles.panel} style={{ flexShrink: 0 }}>
      <h3>Files in the vector database ({points.length})</h3>
      <p className={styles.muted}>Follows the filters above. Click a name to highlight it on the map.</p>
      <div style={{ maxHeight: 480, overflow: "auto" }}>
        <ul className={styles.results} style={{ maxHeight: "none" }}>
          {rows.slice(0, limit).map((p) => (
            <li key={p.id} style={{ background: p.id === selectedId ? "var(--bg-hover)" : undefined }}>
              <div className={styles.folder}>
                <button className="btn btn-ghost" onClick={() => onSelect(p)}>{p.title}</button>
                <span className={styles.muted}>{p.topic} · {p.kind} · {p.chunks} chunk(s)</span>
                {p.path && <button className="btn btn-ghost" onClick={() => onMove(p.path!)}>Move or rename</button>}
              </div>
              <span className={styles.muted}>{p.path ?? p.folder}</span>
              <span className={styles.snippet}>{p.text.slice(0, 160)}</span>
            </li>
          ))}
        </ul>
        {points.length > limit && (
          <button className="btn btn-ghost" onClick={() => setLimit(limit + STEP)}>
            Show {Math.min(STEP, points.length - limit)} more of {points.length - limit}
          </button>
        )}
      </div>
    </footer>
  );
}
