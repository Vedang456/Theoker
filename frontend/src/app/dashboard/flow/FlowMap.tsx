"use client";

import { EDGES, MODULES } from "./modules";
import styles from "./flow.module.css";

const at = (id: string) => MODULES.find((m) => m.id === id);

function line(from: string, to: string): string | null {
  const a = at(from);
  const b = at(to);
  return a && b ? `M ${a.x} ${a.y} L ${b.x} ${b.y}` : null;
}

export default function FlowMap({ from, to, stepKey, selected, onSelect }: {
  from: string | null;
  to: string | null;
  stepKey: string;
  selected: string | null;
  onSelect: (id: string) => void;
}) {
  const active = from && to ? line(from, to) : null;

  return (
    <svg viewBox="0 0 1000 510" className={styles.map} role="group" aria-label="How information moves">
      {EDGES.map(([a, b]) => (
        <path key={`${a}-${b}`} d={line(a, b)!} className={styles.edge} />
      ))}
      {active && (
        <>
          <path d={active} className={styles.edgeActive} />
          <circle key={stepKey} r="8" className={styles.packet} style={{ offsetPath: `path("${active}")` }} />
        </>
      )}
      {MODULES.map((m) => (
        <g
          key={m.id}
          role="button"
          tabIndex={0}
          aria-label={`${m.name}: ${m.short}`}
          onClick={() => onSelect(m.id)}
          onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && onSelect(m.id)}
          className={[
            styles.node,
            styles[m.state],
            m.id === to ? styles.nodeActive : "",
            m.id === selected ? styles.nodeSelected : "",
          ].join(" ")}
        >
          <rect x={m.x - 85} y={m.y - 30} width="170" height="60" rx="10" />
          <text x={m.x} y={m.y - 5} className={styles.nodeName}>{m.name}</text>
          <text x={m.x} y={m.y + 15} className={styles.nodeShort}>{m.short}</text>
        </g>
      ))}
    </svg>
  );
}
