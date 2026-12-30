"use client";

import { useCallback, useEffect, useState } from "react";
import { Catalog, FilePreview, FileState, watchdog, WatchedFile } from "@/lib/api";
import styles from "@/components/panels.module.css";
import IndexPanel from "@/components/watchdog/IndexPanel";
import FoldersPanel from "@/components/watchdog/FoldersPanel";
import MovePanel from "@/components/watchdog/MovePanel";

const STATE: Record<FileState, string> = {
  cataloged: "Listed only",
  loading: "Loading…",
  loaded: "Loaded",
  changed: "Changed on disk",
  missing: "Gone from disk",
  failed: "Failed",
  never_send: "Never send",
  unsupported: "Type not supported",
};

const size = (bytes: number) =>
  bytes < 1024 * 1024 ? `${Math.ceil(bytes / 1024)} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`;

export default function FilesPage() {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState<{ file: WatchedFile; preview: FilePreview } | null>(null);
  const [moving, setMoving] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [typed, setTyped] = useState("");
  const [version, setVersion] = useState(0); // bumps when the folders change

  const refresh = useCallback(
    () => watchdog.list(query).then(setCatalog).catch((e: Error) => setError(e.message)),
    [query],
  );

  useEffect(() => {
    refresh();
  }, [refresh, version]);

  // Filter once typing pauses.
  useEffect(() => {
    const id = setTimeout(() => setQuery(typed), 300);
    return () => clearTimeout(id);
  }, [typed]);

  const loading = catalog?.files.some((f) => f.state === "loading");
  useEffect(() => {
    if (!loading) return;
    const id = setInterval(refresh, 2000);
    return () => clearInterval(id);
  }, [loading, refresh]);

  const act = async (action: () => Promise<unknown>) => {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setBusy(false);
      refresh();
    }
  };

  const hidden = open ? Object.entries(open.preview.hidden) : [];

  return (
    <div className={styles.page}>
      <header>
        <h2>Files on your computer</h2>
        <p className={styles.muted}>
          Watchdog lists names and dates only. A file is read into Theoker when you approve it.
        </p>
      </header>

      {error && <p className={styles.error}>{error}</p>}

      <IndexPanel key={version} onDone={refresh} />
      <FoldersPanel onChange={() => setVersion((v) => v + 1)} />

      {moving && <MovePanel path={moving} onClose={() => setMoving(null)} onMoved={refresh} />}

      {!catalog && !error && <p className={styles.muted}>Listing your files…</p>}

      {catalog && catalog.folders.length > 0 && (
        <>
          <p className={styles.muted}>
            Watching {catalog.folders.map((f) => f.path + (f.exists ? "" : " (not found)")).join(", ")}.{" "}
            {catalog.cataloged} listed, {catalog.loaded} loaded, using {size(catalog.used_bytes)} of{" "}
            {size(catalog.limit_bytes)}.
          </p>
          <input
            className="input"
            placeholder="Filter by name or folder"
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
          />
        </>
      )}

      {open && (
        <section className={styles.panel}>
          <h3>{open.file.name}: what would be sent</h3>
          <p>
            {open.preview.characters} characters in {open.preview.chunks} chunk(s).{" "}
            {hidden.length
              ? `Hidden: ${hidden.map(([label, n]) => `${n} × ${label.toLowerCase()}`).join(", ")}.`
              : "Nothing sensitive was recognised."}
          </p>
          <pre className={styles.data}>{open.preview.sample}</pre>
          <p className={styles.muted}>Check this. Names, addresses and unusual formats are not masked.</p>
          <div className={styles.actions}>
            <button
              className="btn btn-primary"
              disabled={busy}
              onClick={() => act(async () => { await watchdog.load(open.file.path); setOpen(null); })}
            >
              Approve and load
            </button>
            <button className="btn btn-ghost" onClick={() => setOpen(null)}>Cancel</button>
          </div>
        </section>
      )}

      <ul className={styles.list}>
        {catalog?.files.map((file) => (
          <li key={file.path} className={styles.row}>
            <div className={styles.name}>
              <strong>{file.name}</strong>
              <span className={styles.muted}>{file.path}</span>
              {file.error && <span className={styles.error}>{file.error}</span>}
            </div>
            <span className={styles.muted}>{file.size ? size(file.size) : ""}</span>
            <span className={`${styles.state} ${styles[file.state] ?? ""}`}>{STATE[file.state]}</span>
            <div className={styles.actions}>
              {file.actions.includes("preview") && (
                <button
                  className="btn btn-ghost"
                  disabled={busy}
                  onClick={() => act(async () => setOpen({ file, preview: await watchdog.preview(file.path) }))}
                >
                  Preview
                </button>
              )}
              {file.actions.includes("move") && (
                <button className="btn btn-ghost" onClick={() => setMoving(file.path)}>Move</button>
              )}
              {file.actions.includes("release") && (
                <button className="btn btn-ghost" disabled={busy} onClick={() => act(() => watchdog.release(file.path))}>
                  Release
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>
      {catalog && catalog.matching > catalog.files.length && (
        <p className={styles.muted}>Showing {catalog.files.length} of {catalog.matching}. Filter to find more.</p>
      )}
    </div>
  );
}
