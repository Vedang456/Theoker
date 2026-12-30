"use client";

import { useEffect, useRef } from "react";
import type { VectorMapData, VectorPoint } from "@/lib/api";
import { useTheme } from "@/lib/theme-context";

/** A stable colour per source. */
export function sourceColor(id: string): string {
  let hash = 2166136261; // FNV-1a, so similar ids land on unrelated hues
  for (const ch of id) hash = Math.imul(hash ^ ch.charCodeAt(0), 16777619) >>> 0;
  return `hsl(${hash % 360}, 65%, 52%)`;
}

interface Props {
  data: VectorMapData;
  selectedId: string | null;
  sourceId: string | null; // highlight one source
  onSelect: (point: VectorPoint | null) => void;
}

const RADIUS = 7;

export default function VectorCanvas({ data, selectedId, sourceId, onSelect }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  // Pan and zoom survive redraws.
  const view = useRef({ scale: 1, ox: 0, oy: 0 });
  const { theme } = useTheme();

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;

    const byId = new Map(data.points.map((p) => [p.id, p]));
    let hover: VectorPoint | null = null;

    const screen = (p: VectorPoint) => {
      const fit = Math.min(canvas.clientWidth, canvas.clientHeight) * 0.42;
      const { scale, ox, oy } = view.current;
      return {
        x: canvas.clientWidth / 2 + ox + p.x * fit * scale,
        y: canvas.clientHeight / 2 + oy - p.y * fit * scale,
      };
    };

    const draw = () => {
      const dpr = window.devicePixelRatio || 1;
      canvas.width = canvas.clientWidth * dpr;
      canvas.height = canvas.clientHeight * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const css = getComputedStyle(document.documentElement);
      const text = css.getPropertyValue("--text-primary").trim();
      const muted = css.getPropertyValue("--text-muted").trim();
      const dimmed = (p: VectorPoint) => sourceId !== null && p.source_id !== sourceId;

      for (const edge of data.edges) {
        const a = byId.get(edge.a);
        const b = byId.get(edge.b);
        if (!a || !b) continue;
        const touches = edge.a === selectedId || edge.b === selectedId;
        const from = screen(a);
        const to = screen(b);
        ctx.strokeStyle = touches ? text : muted;
        ctx.globalAlpha = touches ? 0.9 : dimmed(a) || dimmed(b) ? 0.08 : Math.max(0.12, edge.similarity * 0.6);
        ctx.lineWidth = touches ? 1.6 : 1;
        ctx.beginPath();
        ctx.moveTo(from.x, from.y);
        ctx.lineTo(to.x, to.y);
        ctx.stroke();
      }

      for (const p of data.points) {
        const { x, y } = screen(p);
        ctx.globalAlpha = dimmed(p) ? 0.15 : 1;
        ctx.fillStyle = sourceColor(p.source_id);
        ctx.beginPath();
        ctx.arc(x, y, p.id === selectedId ? RADIUS + 3 : RADIUS, 0, Math.PI * 2);
        ctx.fill();
        if (p.id === selectedId) {
          ctx.strokeStyle = text;
          ctx.lineWidth = 2;
          ctx.stroke();
        }
      }

      // Labels: every point while the map is small, otherwise only the hovered one.
      ctx.globalAlpha = 1;
      ctx.font = "11px sans-serif";
      ctx.textAlign = "center";
      ctx.fillStyle = muted;
      const labelled = data.points.length <= 40 ? data.points : hover ? [hover] : [];
      for (const p of labelled) {
        if (dimmed(p)) continue;
        const { x, y } = screen(p);
        ctx.fillStyle = p === hover || p.id === selectedId ? text : muted;
        ctx.fillText(p.title.slice(0, 32), x, y + RADIUS + 13);
      }
    };

    const local = (e: MouseEvent) => {
      const rect = canvas.getBoundingClientRect();
      return { x: e.clientX - rect.left, y: e.clientY - rect.top };
    };
    const hit = (e: MouseEvent) => {
      const at = local(e);
      return (
        data.points.find((p) => {
          const s = screen(p);
          return Math.hypot(s.x - at.x, s.y - at.y) <= RADIUS + 4;
        }) ?? null
      );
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
          draw();
        }
        return;
      }
      const next = hit(e);
      canvas.style.cursor = next ? "pointer" : "grab";
      if (next !== hover) {
        hover = next;
        draw();
      }
    };
    const onUp = (e: PointerEvent) => {
      if (drag && !drag.moved) onSelect(hit(e));
      drag = null;
    };
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const at = local(e);
      const v = view.current;
      const scale = Math.min(20, Math.max(0.3, v.scale * (e.deltaY < 0 ? 1.15 : 1 / 1.15)));
      // Keep the point under the cursor where it is.
      const cx = at.x - canvas.clientWidth / 2;
      const cy = at.y - canvas.clientHeight / 2;
      v.ox = cx - ((cx - v.ox) / v.scale) * scale;
      v.oy = cy - ((cy - v.oy) / v.scale) * scale;
      v.scale = scale;
      draw();
    };

    draw();
    const resize = new ResizeObserver(draw);
    resize.observe(canvas);
    canvas.addEventListener("pointerdown", onDown);
    canvas.addEventListener("pointermove", onMove);
    canvas.addEventListener("pointerup", onUp);
    canvas.addEventListener("wheel", onWheel, { passive: false });
    return () => {
      resize.disconnect();
      canvas.removeEventListener("pointerdown", onDown);
      canvas.removeEventListener("pointermove", onMove);
      canvas.removeEventListener("pointerup", onUp);
      canvas.removeEventListener("wheel", onWheel);
    };
  }, [data, selectedId, sourceId, onSelect, theme]);

  return <canvas ref={canvasRef} style={{ width: "100%", height: "100%", display: "block", cursor: "grab", touchAction: "none" }} />;
}
