"use client";

import { useRef, useEffect, useState, useCallback } from "react";
import { KnowledgeNode, GraphEdge, NodeSubGraph, nodes as nodesApi } from "@/lib/api";

interface SimNode {
  id: string;
  name: string;
  summary: string | null;
  kind: "category" | "source";
  count: number; // sources (category) or entities (source) — drives radius + label
  x: number;
  y: number;
  vx: number;
  vy: number;
  r: number; // world radius
  fixed?: boolean;
}

interface Props {
  nodes: KnowledgeNode[];
  edges: GraphEdge[];
}

interface Drill {
  id: string;
  name: string;
  summary: string | null;
}

function cssVar(name: string, fallback: string): string {
  if (typeof window === "undefined") return fallback;
  const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return v || fallback;
}

export default function KnowledgeGraph({ nodes, edges }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const wrapRef = useRef<HTMLDivElement>(null);
  const [selected, setSelected] = useState<SimNode | null>(null);

  // Drill-down: when a category node is clicked we zoom into its own sub-graph
  // (sources as nodes, shared-entity edges). `drill` is the category we're inside;
  // null means we're at the top-level category graph.
  const [drill, setDrill] = useState<Drill | null>(null);
  const [subgraph, setSubgraph] = useState<NodeSubGraph | null>(null);
  const [loading, setLoading] = useState(false);

  // Fetch the sub-graph when we drill into a category.
  useEffect(() => {
    if (!drill) {
      setSubgraph(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setSubgraph(null);
    setSelected(null);
    // Recenter & reset zoom for the new level so the sub-graph isn't off-screen.
    const wrap = wrapRef.current;
    if (wrap) view.current = { scale: 1, ox: wrap.clientWidth / 2, oy: wrap.clientHeight / 2 };
    nodesApi
      .subgraph(drill.id)
      .then((sg) => {
        if (!cancelled) setSubgraph(sg);
      })
      .catch(() => {
        if (!cancelled) setSubgraph({ id: drill.id, name: drill.name, summary: drill.summary, sources: [], edges: [] });
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [drill]);

  // The nodes/edges actually rendered depend on the level we're at.
  const activeNodes: { id: string; name: string; summary: string | null; kind: "category" | "source"; count: number }[] =
    drill
      ? (subgraph?.sources ?? []).map((s) => ({
          id: s.id,
          name: s.title,
          summary: s.summary,
          kind: "source" as const,
          count: s.entity_count,
        }))
      : nodes.map((n) => ({
          id: n.id,
          name: n.name,
          summary: n.summary,
          kind: "category" as const,
          count: n.source_count,
        }));
  const activeEdges: GraphEdge[] = drill ? subgraph?.edges ?? [] : edges;

  // Mutable simulation state kept in refs so the rAF loop isn't torn down on each render.
  const simNodes = useRef<Map<string, SimNode>>(new Map());
  const simEdges = useRef<GraphEdge[]>([]);
  const view = useRef({ scale: 1, ox: 0, oy: 0 });
  const alpha = useRef(1);
  const interacting = useRef(false); // dragging/panning — keep simulating

  // Rebuild sim graph when data changes (preserving positions of existing nodes).
  // Re-runs across level changes too, so drilling in swaps categories → sources.
  useEffect(() => {
    const prev = simNodes.current;
    const next = new Map<string, SimNode>();
    const n = activeNodes.length || 1;
    activeNodes.forEach((node, i) => {
      const existing = prev.get(node.id);
      const angle = (i / n) * Math.PI * 2;
      const radius = 140;
      next.set(node.id, {
        id: node.id,
        name: node.name,
        summary: node.summary,
        kind: node.kind,
        count: node.count,
        x: existing?.x ?? Math.cos(angle) * radius + (Math.random() - 0.5) * 20,
        y: existing?.y ?? Math.sin(angle) * radius + (Math.random() - 0.5) * 20,
        vx: 0,
        vy: 0,
        r: 10 + Math.sqrt(node.count) * 6,
      });
    });
    simNodes.current = next;
    simEdges.current = activeEdges;
    alpha.current = 1; // reheat
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [nodes, edges, drill, subgraph]);

  const step = useCallback(() => {
    // Optimization: once the layout settles and nothing is being dragged, stop
    // recomputing physics (the O(n^2) part) — saves CPU while the graph sits idle.
    if (alpha.current <= 0.025 && !interacting.current) return;
    const ns = Array.from(simNodes.current.values());
    const a = alpha.current;
    const REP = 7000;
    const SPRING = 0.03;
    const LINK_LEN = 120;
    const CENTER = 0.025;
    const DAMP = 0.82;

    // Repulsion (O(n^2) — fine for the node counts here).
    for (let i = 0; i < ns.length; i++) {
      for (let j = i + 1; j < ns.length; j++) {
        const a1 = ns[i], b1 = ns[j];
        let dx = a1.x - b1.x, dy = a1.y - b1.y;
        let d2 = dx * dx + dy * dy;
        if (d2 < 0.01) { dx = Math.random(); dy = Math.random(); d2 = 1; }
        const d = Math.sqrt(d2);
        const f = (REP / d2) * a;
        const fx = (dx / d) * f, fy = (dy / d) * f;
        a1.vx += fx; a1.vy += fy;
        b1.vx -= fx; b1.vy -= fy;
      }
    }
    // Springs along edges.
    for (const e of simEdges.current) {
      const s = simNodes.current.get(e.source), t = simNodes.current.get(e.target);
      if (!s || !t) continue;
      const dx = t.x - s.x, dy = t.y - s.y;
      const d = Math.hypot(dx, dy) || 1;
      const f = (d - LINK_LEN) * SPRING * a;
      const fx = (dx / d) * f, fy = (dy / d) * f;
      s.vx += fx; s.vy += fy;
      t.vx -= fx; t.vy -= fy;
    }
    // Centering + integrate.
    for (const node of ns) {
      if (node.fixed) { node.vx = 0; node.vy = 0; continue; }
      node.vx += -node.x * CENTER * a;
      node.vy += -node.y * CENTER * a;
      node.vx *= DAMP; node.vy *= DAMP;
      node.x += node.vx; node.y += node.vy;
    }
    alpha.current = Math.max(0.02, a * 0.99);
  }, []);

  // rAF render loop + interaction.
  useEffect(() => {
    const canvas = canvasRef.current, wrap = wrapRef.current;
    if (!canvas || !wrap) return;
    const ctx = canvas.getContext("2d")!;
    let raf = 0;

    const resize = () => {
      const dpr = window.devicePixelRatio || 1;
      const w = wrap.clientWidth, h = wrap.clientHeight;
      canvas.width = w * dpr; canvas.height = h * dpr;
      canvas.style.width = w + "px"; canvas.style.height = h + "px";
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      if (view.current.ox === 0 && view.current.oy === 0) {
        view.current.ox = w / 2; view.current.oy = h / 2;
      }
    };
    const ro = new ResizeObserver(resize);
    ro.observe(wrap);
    resize();

    const draw = () => {
      step();
      const w = wrap.clientWidth, h = wrap.clientHeight;
      const { scale, ox, oy } = view.current;
      const accent = cssVar("--accent-primary", "#e0a43a");
      const accent2 = cssVar("--accent-secondary", "#7fae9b");
      const text = cssVar("--text-secondary", "#b0a892");
      const textHi = cssVar("--text-primary", "#efe9dc");
      ctx.clearRect(0, 0, w, h);

      // Edges — use the higher-contrast secondary text colour so links read clearly
      // in both themes (the border colour was nearly invisible on light paper).
      ctx.strokeStyle = text;
      ctx.lineCap = "round";
      for (const e of simEdges.current) {
        const s = simNodes.current.get(e.source), t = simNodes.current.get(e.target);
        if (!s || !t) continue;
        ctx.globalAlpha = 0.45 + Math.min(0.35, (e.weight - 1) * 0.15);
        ctx.lineWidth = 1.6 + (e.weight - 1) * 0.9;
        ctx.beginPath();
        ctx.moveTo(s.x * scale + ox, s.y * scale + oy);
        ctx.lineTo(t.x * scale + ox, t.y * scale + oy);
        ctx.stroke();
      }
      ctx.globalAlpha = 1;

      // Nodes + labels.
      for (const node of simNodes.current.values()) {
        const sx = node.x * scale + ox, sy = node.y * scale + oy;
        const r = node.r * scale;
        const isSel = selected?.id === node.id;
        ctx.beginPath();
        ctx.arc(sx, sy, r, 0, Math.PI * 2);
        // Sources (inside a drilled category) read in the secondary accent so the
        // two graph levels are visually distinct.
        ctx.fillStyle = node.kind === "source" ? accent2 : accent;
        ctx.fill();
        if (isSel) {
          ctx.lineWidth = 2.5;
          ctx.strokeStyle = textHi;
          ctx.stroke();
        }
        ctx.fillStyle = isSel ? textHi : text;
        ctx.font = `${isSel ? "600 " : ""}${Math.max(11, 12 * Math.min(scale, 1.4))}px var(--font-sans), sans-serif`;
        ctx.textAlign = "center";
        ctx.fillText(node.name, sx, sy + r + 14);
      }
      raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);

    // ── Interaction ──
    let mode: "idle" | "node" | "pan" = "idle";
    let dragNode: SimNode | null = null;
    let downX = 0, downY = 0, moved = 0;
    let startOx = 0, startOy = 0;

    const toWorld = (sx: number, sy: number) => {
      const { scale, ox, oy } = view.current;
      return { x: (sx - ox) / scale, y: (sy - oy) / scale };
    };
    const hit = (sx: number, sy: number): SimNode | null => {
      const wp = toWorld(sx, sy);
      let best: SimNode | null = null, bestD = Infinity;
      for (const node of simNodes.current.values()) {
        const d = Math.hypot(node.x - wp.x, node.y - wp.y);
        if (d < node.r + 6 && d < bestD) { best = node; bestD = d; }
      }
      return best;
    };
    const pos = (e: PointerEvent) => {
      const rect = canvas.getBoundingClientRect();
      return { x: e.clientX - rect.left, y: e.clientY - rect.top };
    };

    const onDown = (e: PointerEvent) => {
      const p = pos(e);
      downX = p.x; downY = p.y; moved = 0;
      const node = hit(p.x, p.y);
      if (node) { mode = "node"; dragNode = node; node.fixed = true; }
      else { mode = "pan"; startOx = view.current.ox; startOy = view.current.oy; }
      interacting.current = true;
      canvas.setPointerCapture(e.pointerId);
    };
    const onMove = (e: PointerEvent) => {
      if (mode === "idle") return;
      const p = pos(e);
      moved += Math.abs(p.x - downX) + Math.abs(p.y - downY);
      if (mode === "node" && dragNode) {
        const wp = toWorld(p.x, p.y);
        dragNode.x = wp.x; dragNode.y = wp.y;
        alpha.current = Math.max(alpha.current, 0.4);
      } else if (mode === "pan") {
        view.current.ox = startOx + (p.x - downX);
        view.current.oy = startOy + (p.y - downY);
      }
    };
    const onUp = (e: PointerEvent) => {
      const p = pos(e);
      if (mode === "node" && dragNode) {
        dragNode.fixed = false;
        if (moved < 5) {
          // Click a category → drill into its sub-graph; click a source → show details.
          if (dragNode.kind === "category") {
            setDrill({ id: dragNode.id, name: dragNode.name, summary: dragNode.summary });
          } else {
            setSelected(dragNode);
          }
        }
      } else if (mode === "pan" && moved < 5) {
        setSelected(null); // click empty → deselect
      }
      mode = "idle"; dragNode = null; interacting.current = false;
      try { canvas.releasePointerCapture(e.pointerId); } catch { /* ignore */ }
    };
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const p = pos(e as unknown as PointerEvent);
      const factor = e.deltaY < 0 ? 1.1 : 1 / 1.1;
      const v = view.current;
      const wx = (p.x - v.ox) / v.scale, wy = (p.y - v.oy) / v.scale;
      v.scale = Math.min(3, Math.max(0.3, v.scale * factor));
      v.ox = p.x - wx * v.scale; v.oy = p.y - wy * v.scale;
    };

    canvas.addEventListener("pointerdown", onDown);
    canvas.addEventListener("pointermove", onMove);
    canvas.addEventListener("pointerup", onUp);
    canvas.addEventListener("wheel", onWheel, { passive: false });

    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      canvas.removeEventListener("pointerdown", onDown);
      canvas.removeEventListener("pointermove", onMove);
      canvas.removeEventListener("pointerup", onUp);
      canvas.removeEventListener("wheel", onWheel);
    };
  }, [step, selected]);

  return (
    <div
      ref={wrapRef}
      style={{
        position: "relative",
        height: "62vh",
        minHeight: 380,
        background: "var(--bg-secondary)",
        border: "1px solid var(--border-color)",
        borderRadius: "var(--radius-lg)",
        overflow: "hidden",
      }}
    >
      <canvas ref={canvasRef} style={{ display: "block", cursor: "grab", touchAction: "none" }} />

      {!drill && nodes.length === 0 && (
        <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center", color: "var(--text-muted)", fontSize: "0.9rem" }}>
          No knowledge nodes yet — add a source to grow the graph.
        </div>
      )}

      {drill && loading && (
        <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center", color: "var(--text-muted)", fontSize: "0.9rem" }}>
          Opening {drill.name}…
        </div>
      )}

      {drill && !loading && (subgraph?.sources.length ?? 0) === 0 && (
        <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center", color: "var(--text-muted)", fontSize: "0.9rem" }}>
          No sources inside {drill.name} yet.
        </div>
      )}

      {/* Breadcrumb / back control — only while drilled into a category. */}
      {drill ? (
        <button
          onClick={() => setDrill(null)}
          style={{
            position: "absolute", top: 10, left: 12, display: "flex", alignItems: "center", gap: 6,
            background: "var(--bg-card)", border: "1px solid var(--accent-border)",
            borderRadius: "var(--radius-sm)", padding: "5px 10px", cursor: "pointer",
            fontSize: "0.78rem", color: "var(--text-primary)", boxShadow: "var(--shadow-sm)",
          }}
        >
          ← All nodes <span style={{ color: "var(--text-muted)" }}>/</span>
          <strong style={{ color: "var(--accent-secondary)" }}># {drill.name}</strong>
        </button>
      ) : (
        <div style={{ position: "absolute", top: 10, left: 12, fontSize: "0.72rem", color: "var(--text-muted)" }}>
          drag nodes · scroll to zoom · drag background to pan · click a node to open its sources
        </div>
      )}

      {selected && (
        <div
          style={{
            position: "absolute", bottom: 14, right: 14, width: 280, maxWidth: "70%",
            background: "var(--bg-card)", border: "1px solid var(--accent-border)",
            borderRadius: "var(--radius-md)", padding: 16, boxShadow: "var(--shadow-lg)",
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
            <strong style={{ color: "var(--accent-secondary)" }}>
              {selected.kind === "category" ? `# ${selected.name}` : selected.name}
            </strong>
            <button onClick={() => setSelected(null)} style={{ background: "none", border: "none", color: "var(--text-muted)", cursor: "pointer", fontSize: "1rem" }}>×</button>
          </div>
          <div style={{ fontSize: "0.72rem", color: "var(--text-muted)", marginTop: 2 }}>
            {selected.kind === "category"
              ? `${selected.count} ${selected.count === 1 ? "source" : "sources"}`
              : `${selected.count} ${selected.count === 1 ? "entity" : "entities"}`}
          </div>
          <p style={{ fontSize: "0.85rem", color: "var(--text-secondary)", lineHeight: 1.5, marginTop: 8 }}>
            {selected.summary || "No summary yet."}
          </p>
        </div>
      )}
    </div>
  );
}
