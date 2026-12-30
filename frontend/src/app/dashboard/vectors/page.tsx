"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { vectors, VectorMapData, VectorPoint } from "@/lib/api";
import { OTHER, PALETTE } from "@/components/vectors/fields";
import MapFilters, { MapView, START } from "@/components/vectors/MapFilters";
import MapSidebar from "@/components/vectors/MapSidebar";
import { muted, panel } from "@/components/vectors/mapStyles";
import SearchBox from "@/components/vectors/SearchBox";
import VectorCanvas from "@/components/vectors/VectorCanvas";
import IndexPanel from "@/components/watchdog/IndexPanel";
import MovePanel from "@/components/watchdog/MovePanel";

export default function VectorMapPage() {
  const [data, setData] = useState<VectorMapData | null>(null);
  const [error, setError] = useState("");
  const [view, setView] = useState<MapView>(START);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [moving, setMoving] = useState<string | null>(null);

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
  }, [load]);

  const points = useMemo(() => data?.points ?? [], [data]);
  const { filters, query, colourBy, hideOthers } = view;

  // The biggest groups get a colour of their own; the rest are grey.
  const colours = useMemo(
    () => new Map((data?.groups?.[colourBy] ?? []).slice(0, PALETTE.length).map((g, i) => [g.value, PALETTE[i]])),
    [data, colourBy],
  );
  const colourOf = useCallback((p: VectorPoint) => colours.get(p[colourBy]) ?? OTHER, [colours, colourBy]);
  const matches = useCallback(
    (p: VectorPoint) => {
      const q = query.trim().toLowerCase();
      return (
        (!filters.folder || p.folder === filters.folder) &&
        (!filters.kind || p.kind === filters.kind) &&
        (!q || `${p.title} ${p.path ?? ""} ${p.text}`.toLowerCase().includes(q))
      );
    },
    [filters, query],
  );
  const shown = useMemo(() => points.filter(matches).length, [points, matches]);
  const selected = points.find((p) => p.id === selectedId) ?? null;
  const onSelect = useCallback((p: VectorPoint | null) => setSelectedId(p?.id ?? null), []);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 12, minHeight: "100%" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", gap: 12 }}>
        <div>
          <h2 style={{ marginBottom: 4 }}>Vector Map</h2>
          <p style={{ color: "var(--text-secondary)", fontSize: "0.85rem" }}>
            One dot per file. Files about similar things sit close together.
          </p>
          {data && points.length > 0 && (
            <p style={muted}>
              {points.length} files · {data.total_chunks} vectors · {data.model} · {data.dimensions} dimensions · placed
              with {data.method}
            </p>
          )}
        </div>
        <button className="btn btn-ghost" onClick={load} title="Refresh">↻</button>
      </div>

      <IndexPanel onDone={load} />
      <SearchBox onMoved={load} />
      {moving && <MovePanel path={moving} onClose={() => setMoving(null)} onMoved={load} />}

      {error && <p style={{ color: "var(--error)" }}>Could not load the map: {error}</p>}
      {!data && !error && <p style={muted}>Placing your files on the map. This can take a little while the first time.</p>}
      {data && points.length === 0 && <p style={{ color: "var(--text-muted)" }}>The vector store is empty. Build the vector map above.</p>}

      {data && points.length > 0 && (
        <>
          <MapFilters data={data} view={view} shown={shown} onChange={setView} />
          <div style={{ height: 600, flexShrink: 0, display: "flex", gap: 12 }}>
            <div style={{ ...panel, flex: 1, minWidth: 0 }}>
              <VectorCanvas points={points} colourOf={colourOf} matches={matches} hideOthers={hideOthers} selectedId={selectedId} onSelect={onSelect} />
            </div>
            <MapSidebar
              data={data}
              view={view}
              colours={colours}
              selected={selected}
              onChange={setView}
              onClear={() => setSelectedId(null)}
              onMove={setMoving}
            />
          </div>
        </>
      )}
    </div>
  );
}
