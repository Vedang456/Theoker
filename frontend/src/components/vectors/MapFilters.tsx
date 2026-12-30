"use client";

import type { CSSProperties } from "react";
import type { VectorMapData } from "@/lib/api";
import { Field, FIELDS } from "./fields";

export interface MapView {
  filters: Record<Field, string>;
  query: string;
  colourBy: Field;
  hideOthers: boolean;
}

export const START: MapView = { filters: { topic: "", folder: "", kind: "" }, query: "", colourBy: "topic", hideOthers: false };

const label: CSSProperties = { display: "flex", flexDirection: "column", gap: 3, fontSize: "0.75rem", color: "var(--text-secondary)" };

interface Props {
  data: VectorMapData;
  view: MapView;
  shown: number;
  onChange: (view: MapView) => void;
}

export default function MapFilters({ data, view, shown, onChange }: Props) {
  const total = data.points.length;
  return (
    <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "flex-end" }}>
      {FIELDS.map((f) => (
        <label key={f.key} style={label}>
          {f.label}
          <select
            className="input"
            style={{ maxWidth: 260 }}
            value={view.filters[f.key]}
            onChange={(e) => onChange({ ...view, filters: { ...view.filters, [f.key]: e.target.value } })}
          >
            <option value="">All ({total})</option>
            {data.groups[f.key].map((g) => (
              <option key={g.value} value={g.value}>{g.value} ({g.count})</option>
            ))}
          </select>
        </label>
      ))}
      <label style={label}>
        Find on the map
        <input className="input" placeholder="name, folder or words" value={view.query} onChange={(e) => onChange({ ...view, query: e.target.value })} />
      </label>
      <label style={label}>
        Colour by
        <select className="input" value={view.colourBy} onChange={(e) => onChange({ ...view, colourBy: e.target.value as Field })}>
          {FIELDS.map((f) => <option key={f.key} value={f.key}>{f.label}</option>)}
        </select>
      </label>
      <label style={label}>
        Other files
        <select className="input" value={view.hideOthers ? "hide" : "dim"} onChange={(e) => onChange({ ...view, hideOthers: e.target.value === "hide" })}>
          <option value="dim">Dim</option>
          <option value="hide">Hide</option>
        </select>
      </label>
      <button className="btn btn-ghost" onClick={() => onChange({ ...view, filters: START.filters, query: "" })}>Reset</button>
      <strong style={{ marginLeft: "auto", fontSize: "0.85rem" }}>{shown} of {total} shown</strong>
    </div>
  );
}
