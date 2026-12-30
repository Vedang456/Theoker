"use client";

import { useEffect, useRef, useState } from "react";
import type { VectorPoint } from "@/lib/api";
import { useTheme } from "@/lib/theme-context";

interface Props {
  points: VectorPoint[];
  colourOf: (point: VectorPoint) => string;
  matches: (point: VectorPoint) => boolean;
  hideOthers: boolean; // otherwise the rest stay as faint grey dots
  selectedId: string | null;
  onSelect: (point: VectorPoint | null) => void;
}

const RADIUS = 5;

/** Dots with a hover card. Drag to pan, scroll to zoom. */
export default function VectorCanvas({ points, colourOf, matches, hideOthers, selectedId, onSelect }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const view = useRef({ scale: 1, ox: 0, oy: 0 }); // survives redraws
  const [hover, setHover] = useState<{ point: VectorPoint; x: number; y: number } | null>(null);
  const { theme } = useTheme();

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;

    const screen = (p: VectorPoint) => {
      const fit = Math.min(canvas.clientWidth, canvas.clientHeight) * 0.46;
      const { scale, ox, oy } = view.current;
      return { x: canvas.clientWidth / 2 + ox + p.x * fit * scale, y: canvas.clientHeight / 2 + oy - p.y * fit * scale };
    };

    const dot = (p: VectorPoint, radius: number) => {
      const { x, y } = screen(p);
      ctx.beginPath();
      ctx.arc(x, y, radius, 0, Math.PI * 2);
      ctx.fill();
    };

    const draw = () => {
      const dpr = window.devicePixelRatio || 1;
      canvas.width = canvas.clientWidth * dpr;
      canvas.height = canvas.clientHeight * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const css = getComputedStyle(document.documentElement);

      if (!hideOthers) {
        ctx.globalAlpha = 0.25;
        ctx.fillStyle = css.getPropertyValue("--text-muted").trim();
        for (const p of points) if (!matches(p)) dot(p, RADIUS - 1.5);
      }
      ctx.globalAlpha = 0.85;
      for (const p of points) {
        if (!matches(p)) continue;
        ctx.fillStyle = colourOf(p);
        dot(p, RADIUS);
      }
      const selected = points.find((p) => p.id === selectedId);
      if (selected) {
        ctx.globalAlpha = 1;
        ctx.fillStyle = colourOf(selected);
        dot(selected, RADIUS + 3);
        ctx.strokeStyle = css.getPropertyValue("--text-primary").trim();
        ctx.lineWidth = 2;
        ctx.stroke();
      }
    };

    const local = (e: MouseEvent) => {
      const rect = canvas.getBoundingClientRect();
      return { x: e.clientX - rect.left, y: e.clientY - rect.top };
    };
    const hit = (e: MouseEvent) => {
      const at = local(e);
      let best: VectorPoint | null = null;
      let distance = RADIUS + 4;
      for (const p of points) {
        if (!matches(p)) continue;
        const s = screen(p);
        const d = Math.hypot(s.x - at.x, s.y - at.y);
        if (d <= distance) [best, distance] = [p, d];
      }
      return best;
    };

    let drag: { x: number; y: number; moved: boolean } | null = null;
    const onDown = (e: PointerEvent) => {
      drag = { x: e.clientX, y: e.clientY, moved: false };
      canvas.setPointerCapture(e.pointerId);
    };
    const onMove = (e: PointerEvent) => {
      if (drag) {
        const dx = e.clientX - drag.x;
        const dy = e.clientY - drag.y;
        if (drag.moved || Math.hypot(dx, dy) > 4) {
          view.current.ox += dx;
          view.current.oy += dy;
          drag = { x: e.clientX, y: e.clientY, moved: true };
          setHover(null);
          draw();
        }
        return;
      }
      const point = hit(e);
      canvas.style.cursor = point ? "pointer" : "grab";
      setHover(point ? { point, ...local(e) } : null);
    };
    const onUp = (e: PointerEvent) => {
      if (drag && !drag.moved) onSelect(hit(e));
      drag = null;
    };
    const onLeave = () => setHover(null);
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const at = local(e);
      const v = view.current;
      const scale = Math.min(40, Math.max(0.3, v.scale * (e.deltaY < 0 ? 1.15 : 1 / 1.15)));
      // Keep the point under the cursor where it is.
      const cx = at.x - canvas.clientWidth / 2;
      const cy = at.y - canvas.clientHeight / 2;
      v.ox = cx - ((cx - v.ox) / v.scale) * scale;
      v.oy = cy - ((cy - v.oy) / v.scale) * scale;
      v.scale = scale;
      setHover(null);
      draw();
    };

    draw();
    const resize = new ResizeObserver(draw);
    resize.observe(canvas);
    canvas.addEventListener("pointerdown", onDown);
    canvas.addEventListener("pointermove", onMove);
    canvas.addEventListener("pointerup", onUp);
    canvas.addEventListener("pointerleave", onLeave);
    canvas.addEventListener("wheel", onWheel, { passive: false });
    return () => {
      resize.disconnect();
      canvas.removeEventListener("pointerdown", onDown);
      canvas.removeEventListener("pointermove", onMove);
      canvas.removeEventListener("pointerup", onUp);
      canvas.removeEventListener("pointerleave", onLeave);
      canvas.removeEventListener("wheel", onWheel);
    };
  }, [points, colourOf, matches, hideOthers, selectedId, onSelect, theme]);

  return (
    <div style={{ position: "relative", width: "100%", height: "100%", overflow: "hidden" }}>
      <canvas ref={canvasRef} style={{ width: "100%", height: "100%", display: "block", cursor: "grab", touchAction: "none" }} />
      {hover && (
        <div
          style={{
            position: "absolute", left: hover.x, top: hover.y, width: 300, pointerEvents: "none",
            transform: `translate(${hover.x > 340 ? "-105%" : "12px"}, ${hover.y > 200 ? "-105%" : "12px"})`,
            background: "var(--bg-card)", border: "1px solid var(--border-color)", borderRadius: "var(--radius-sm)",
            padding: 10, fontSize: "0.75rem", overflowWrap: "anywhere", zIndex: 5,
          }}
        >
          <strong>{hover.point.title}</strong>
          <div style={{ color: "var(--text-muted)" }}>{hover.point.path ?? hover.point.folder}</div>
          <div style={{ color: "var(--text-muted)" }}>{hover.point.kind} · {hover.point.chunks} chunk(s)</div>
          <div style={{ marginTop: 4 }}>{hover.point.text.slice(0, 160)}</div>
        </div>
      )}
    </div>
  );
}
