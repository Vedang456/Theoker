"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { IndexStatus, watchdog } from "@/lib/api";
import styles from "../panels.module.css";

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
  const changes = status.changes ?? 0;
  const first = status.first_build ?? false;
  const unassigned = status.unassigned ?? 0; // indexed, but in no topic yet
  const todo = changes + unassigned;

  return (
    <section className={styles.panel}>
      <h3>Vector map</h3>
      {running ? (
        <>
          <p>
            {progress.stage === "topics"
              ? "Sorting files into topics…"
              : `Updating: ${progress.done + progress.skipped} of ${progress.total} files (${progress.skipped} skipped).`}
          </p>
          <progress value={progress.done + progress.skipped} max={progress.total || 1} />
          <div className={styles.actions}>
            <button className="btn btn-ghost" onClick={() => watchdog.indexStop()}>Stop (you can continue later)</button>
          </div>
        </>
      ) : (
        <>
          <p>
            {changes === 0
              ? `Up to date: ${status.indexed} file(s).${unassigned ? ` ${unassigned} not in a topic yet.` : ""}`
              : `${first ? "Not built yet" : "Out of date"}: ${status.new} new, ${status.changed} changed, ${status.deleted} deleted.`}
          </p>
          <label className={styles.muted}>
            <input type="checkbox" checked={code} onChange={(e) => setCode(e.target.checked)} /> Include code files
          </label>
          {changes > 0 && (
            <p className={styles.muted}>
              The text of new and changed files is sent to OpenAI, masked, without a preview of each one. New files join
              the closest topic; on the first build, topics are also named from a few excerpts per group.
            </p>
          )}
          <div className={styles.actions}>
            <button className="btn btn-ghost" disabled={checking} onClick={() => { setChecking(true); refresh(true); }}>
              {checking ? "Checking…" : "Check again"}
            </button>
            <button className="btn btn-primary" disabled={todo === 0} onClick={start}>
              {first ? "Build vector map and topics" : "Update"}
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
