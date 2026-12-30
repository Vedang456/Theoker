"use client";

import type { VectorMapData, VectorPoint } from "@/lib/api";
import { FIELDS, PALETTE } from "./fields";
import type { MapView } from "./MapFilters";
import { muted, panel } from "./mapStyles";

interface Props {
  data: VectorMapData;
  view: MapView;
  colours: Map<string, string>;
  selected: VectorPoint | null;
  onChange: (view: MapView) => void;
  onClear: () => void;
  onMove: (path: string) => void;
}

/** The chosen file, or else what the colours mean. */
export default function MapSidebar({ data, view, colours, selected, onChange, onClear, onMove }: Props) {
  const { colourBy, filters } = view;
  const groups = data.groups[colourBy];
  const others = groups.slice(PALETTE.length).reduce((sum, g) => sum + g.count, 0);

  return (
    <aside style={{ ...panel, width: 280, flexShrink: 0, overflowY: "auto", padding: 14, fontSize: "0.82rem" }}>
      {selected ? (
        <>
          <button className="btn btn-ghost" style={{ fontSize: "0.75rem", padding: "2px 8px" }} onClick={onClear}>← Colours</button>
          <p style={{ fontWeight: 600, marginTop: 8, overflowWrap: "anywhere" }}>{selected.title}</p>
          <p style={muted}>{selected.path ?? selected.folder}</p>
          <p style={muted}>{selected.topic} · {selected.kind} · {selected.chunks} chunk(s)</p>
          {selected.path && (
            <button className="btn btn-ghost" style={{ fontSize: "0.75rem", padding: "2px 8px" }} onClick={() => onMove(selected.path!)}>Move or rename</button>
          )}
          <p style={{ color: "var(--text-secondary)", whiteSpace: "pre-wrap", overflowWrap: "anywhere", marginTop: 8 }}>{selected.text}</p>
        </>
      ) : (
        <>
          <p style={{ fontWeight: 600, marginBottom: 8 }}>{FIELDS.find((x) => x.key === colourBy)?.label}</p>
          {groups.slice(0, PALETTE.length).map(({ value, count }) => (
            <button
              key={value}
              className="btn btn-ghost"
              style={{ width: "100%", justifyContent: "flex-start", gap: 8, padding: "4px 6px", fontSize: "0.78rem", background: filters[colourBy] === value ? "var(--bg-hover)" : "transparent" }}
              onClick={() => onChange({ ...view, filters: { ...filters, [colourBy]: filters[colourBy] === value ? "" : value } })}
            >
              <span style={{ width: 10, height: 10, borderRadius: "50%", background: colours.get(value), flexShrink: 0 }} />
              <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{value}</span>
              <span style={{ marginLeft: "auto", color: "var(--text-muted)" }}>{count}</span>
            </button>
          ))}
          {others > 0 && <p style={muted}>Grey: {others} file(s) in smaller groups.</p>}
          <p style={{ ...muted, marginTop: 12 }}>Hover a dot to see the file. Click to keep it open. Drag to pan, scroll to zoom.</p>
        </>
      )}
    </aside>
  );
}
