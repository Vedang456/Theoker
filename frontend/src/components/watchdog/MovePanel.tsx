"use client";

import { useEffect, useState } from "react";
import { Moved, MoveTarget, watchdog } from "@/lib/api";
import styles from "../panels.module.css";

type Mode = "rename" | "move";

/** Move or rename a file, or one of the folders it is in. The backend decides what is allowed. */
export default function MovePanel({ path, onClose, onMoved }: { path: string; onClose: () => void; onMoved: () => void }) {
  const [targets, setTargets] = useState<MoveTarget[]>([]);
  const [target, setTarget] = useState<MoveTarget | null>(null);
  const [mode, setMode] = useState<Mode>("rename");
  const [value, setValue] = useState(""); // the new name (without extension) or folder
  const [done, setDone] = useState<Moved | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const choose = (next: MoveTarget, nextMode: Mode) => {
    setTarget(next);
    setMode(nextMode);
    setValue(nextMode === "rename" ? next.stem : next.parent);
    setError("");
  };

  useEffect(() => {
    watchdog
      .moveOptions(path)
      .then(({ targets }) => {
        setTargets(targets);
        choose(targets[0], "rename");
      })
      .catch((e: Error) => setError(e.message));
  }, [path]);

  const send = async (action: Mode, from: string, to: string, undoing: boolean) => {
    setBusy(true);
    setError("");
    try {
      const result = await (action === "move" ? watchdog.move(from, to) : watchdog.rename(from, to));
      if (undoing) onClose();
      else setDone(result);
      onMoved();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not do that");
    } finally {
      setBusy(false);
    }
  };

  const unchanged = !target || !value.trim() || value === (mode === "rename" ? target.stem : target.parent);

  return (
    <div className={styles.overlay}>
      <section className={`${styles.panel} ${styles.dialog}`} role="dialog" aria-label="Move or rename">
        <h3>Move or rename</h3>
        {done ? (
          <>
            <p>
              {done.undo.action === "move" ? "Moved" : "Renamed"} on your computer. {done.files}{" "}
              {done.files === 1 ? "entry" : "entries"} updated, nothing re-embedded.
            </p>
            <p className={styles.muted}>From {done.from}</p>
            <p className={styles.muted}>To {done.to}</p>
            <div className={styles.actions}>
              <button
                className="btn btn-ghost"
                disabled={busy}
                onClick={() => send(done.undo.action, done.undo.path, done.undo.value, true)}
              >
                Undo
              </button>
              <button className="btn btn-primary" onClick={onClose}>Done</button>
            </div>
          </>
        ) : (
          target && (
            <form
              className={styles.folders}
              onSubmit={(e) => {
                e.preventDefault();
                send(mode, target.path, mode === "rename" ? value + target.extension : value, false);
              }}
            >
              <div className={styles.folder}>
                {(["rename", "move"] as const).map((m) => (
                  <button
                    key={m}
                    type="button"
                    className={`btn ${mode === m ? "btn-primary" : "btn-ghost"}`}
                    aria-pressed={mode === m}
                    onClick={() => choose(target, m)}
                  >
                    {m === "rename" ? "Rename" : "Move"}
                  </button>
                ))}
              </div>
              <label className={styles.muted} htmlFor="move-what">What to change</label>
              <select
                id="move-what"
                className="input"
                value={target.path}
                onChange={(e) => choose(targets.find((t) => t.path === e.target.value) ?? target, mode)}
              >
                {targets.map((t) => (
                  <option key={t.path} value={t.path}>
                    {t.kind === "file" ? "This file: " : "Folder: "}
                    {t.name}
                  </option>
                ))}
              </select>
              <label className={styles.muted} htmlFor="move-value">
                {mode === "rename" ? "New name" : "Move into folder"}
              </label>
              <div className={styles.folder}>
                <input id="move-value" className="input" value={value} onChange={(e) => setValue(e.target.value)} />
                {mode === "rename" && target.extension && <span title="The file type stays the same">{target.extension}</span>}
              </div>
              <p className={styles.muted}>
                New location: {mode === "rename" ? `${target.parent}/${value}${target.extension}` : `${value}/${target.name}`}
              </p>
              {target.warning && <p className={styles.warning}>{target.warning}</p>}
              <div className={styles.actions}>
                <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
                <button type="submit" className="btn btn-primary" disabled={busy || unchanged}>
                  {busy ? "Working…" : mode === "move" ? "Move on my computer" : "Rename on my computer"}
                </button>
              </div>
            </form>
          )
        )}
        {error && <p className={styles.error}>{error}</p>}
        {!target && !done && (
          <div className={styles.actions}>
            <button className="btn btn-ghost" onClick={onClose}>Close</button>
          </div>
        )}
      </section>
    </div>
  );
}
