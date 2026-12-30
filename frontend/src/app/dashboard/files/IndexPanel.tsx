"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { IndexStatus, watchdog } from "@/lib/api";
import styles from "./files.module.css";

/** Says whether the vector map is out of date. It never updates on its own. */
export default function IndexPanel({ onDone }: { onDone?: () => void }) {
  const [status, setStatus] = useState<IndexStatus | null>(null);
  const [code, setCode] = useState(false);
  const [error, setError] = useState("");

  const [checking, setChecking] = useState(false);
  const refresh = useCallback(
    (fresh = false) =>
      watchdog
        .indexStatus(code, fresh)
        .then((s) => {
          setStatus(s);
          setError("");
        })
        .catch((e: Error) => setError(e.message))
        .finally(() => setChecking(false)),
    [code],
  );

  useEffect(() => {
    refresh();
  }, [refresh]);

  const running = status?.progress.running ?? false;
  useEffect(() => {
    if (!running) return;
    const id = setInterval(async () => {
      const next = await watchdog.indexStatus(code).catch(() => null);
      if (!next) return;
      setStatus(next);
      if (!next.progress.running) onDone?.();
    }, 2000);
    return () => clearInterval(id);
  }, [running, code, onDone]);

  const start = async () => {
    setError("");
    try {
      await watchdog.indexStart(code);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not start");
    }
    refresh();
  };

  if (!status) {
    return error ? <p className={styles.error}>{error}</p> : <p className={styles.muted}>Checking the vector map…</p>;
  }
  if (!status.configured) {
    return (
      <section className={styles.panel}>
        <h3>Vector map</h3>
        <p>Add a folder to read on the <Link href="/dashboard/files">Files</Link> screen, then build the map.</p>
      </section>
    );
  }

  const { progress } = status;
  const changes = (status.new ?? 0) + (status.changed ?? 0) + (status.deleted ?? 0);
  const first = !status.indexed;

  return (
    <section className={styles.panel}>
      <h3>Vector map</h3>
      {running ? (
        <>
          <p>Updating: {progress.done + progress.skipped} of {progress.total} files ({progress.skipped} skipped).</p>
          <progress value={progress.done + progress.skipped} max={progress.total || 1} />
          <div className={styles.actions}>
            <button className="btn btn-ghost" onClick={() => watchdog.indexStop()}>Stop (you can continue later)</button>
          </div>
        </>
      ) : (
        <>
          <p>
            {changes === 0
              ? `Up to date: ${status.indexed} file(s).`
              : `${first ? "Not built yet" : "Out of date"}: ${status.new} new, ${status.changed} changed, ${status.deleted} deleted.`}
          </p>
          <label className={styles.muted}>
            <input type="checkbox" checked={code} onChange={(e) => setCode(e.target.checked)} /> Include code files
          </label>
          {changes > 0 && (
            <p className={styles.muted}>
              The text of new and changed files is sent to OpenAI, masked, without a preview of each one.
            </p>
          )}
          <div className={styles.actions}>
            <button className="btn btn-ghost" disabled={checking} onClick={() => { setChecking(true); refresh(true); }}>
              {checking ? "Checking…" : "Check again"}
            </button>
            <button className="btn btn-primary" disabled={changes === 0} onClick={start}>
              {first ? "Build vector map" : "Update"}
            </button>
          </div>
        </>
      )}
      {!running && progress.total > 0 && (
        <p className={styles.muted}>
          Last run: {progress.done} indexed, {progress.skipped} skipped (sensitive, empty or unreadable),{" "}
          {progress.removed} removed.
        </p>
      )}
      {progress.error && !running && <p className={styles.error}>{progress.error}</p>}
      {error && <p className={styles.error}>{error}</p>}
    </section>
  );
}
