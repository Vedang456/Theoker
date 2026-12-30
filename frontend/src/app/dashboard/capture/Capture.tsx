"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { knowledge, uploads } from "@/lib/api";
import styles from "./capture.module.css";

/** Fired on `window` after something is added, so open screens can refresh. */
export const ADDED_EVENT = "theoker:added";

function fmtSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

/** A note's title is its first line, without markdown heading marks. */
function titleFrom(text: string): string {
  const first = text.trim().split("\n")[0].replace(/^#+\s*/, "").trim();
  if (!first) return "Untitled note";
  return first.length > 80 ? `${first.slice(0, 79)}…` : first;
}

const carriesFiles = (e: DragEvent) => e.dataTransfer?.types.includes("Files") ?? false;

const isTyping = (target: EventTarget | null) =>
  target instanceof HTMLElement && (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName));

/**
 * The one way to add knowledge: type or paste text, attach or drop files, press Add.
 * Opens from the sidebar button, the N key, or by dropping / pasting anywhere in the app.
 */
export default function Capture() {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [keepFile, setKeepFile] = useState(false);
  const [saving, setSaving] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);
  const [dragging, setDragging] = useState(false);
  const [notice, setNotice] = useState("");
  const dialogRef = useRef<HTMLDialogElement>(null);

  const addFiles = useCallback((picked: File[]) => {
    if (!picked.length) return;
    const key = (f: File) => `${f.name}:${f.size}:${f.lastModified}`;
    setFiles((prev) => {
      const seen = new Set(prev.map(key));
      return [...prev, ...picked.filter((f) => !seen.has(key(f)))];
    });
    setOpen(true);
  }, []);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  useEffect(() => {
    if (!notice) return;
    const id = setTimeout(() => setNotice(""), 3000);
    return () => clearTimeout(id);
  }, [notice]);

  useEffect(() => {
    const onDragOver = (e: DragEvent) => {
      if (!carriesFiles(e)) return;
      e.preventDefault();
      setDragging(true);
    };
    const onDragLeave = (e: DragEvent) => {
      if (!e.relatedTarget) setDragging(false); // left the browser window
    };
    const onDrop = (e: DragEvent) => {
      if (!carriesFiles(e)) return;
      e.preventDefault();
      setDragging(false);
      addFiles(Array.from(e.dataTransfer?.files ?? []));
    };
    const onPaste = (e: ClipboardEvent) => {
      const pasted = Array.from(e.clipboardData?.files ?? []);
      if (pasted.length) {
        e.preventDefault();
        addFiles(pasted);
        return;
      }
      const value = e.clipboardData?.getData("text/plain");
      if (!value || isTyping(e.target)) return; // normal paste into a field
      e.preventDefault();
      setText((prev) => (prev ? `${prev}\n${value}` : value));
      setOpen(true);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() !== "n" || e.ctrlKey || e.metaKey || e.altKey || isTyping(e.target)) return;
      e.preventDefault();
      setOpen(true);
    };

    window.addEventListener("dragover", onDragOver);
    window.addEventListener("dragleave", onDragLeave);
    window.addEventListener("drop", onDrop);
    window.addEventListener("paste", onPaste);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("dragover", onDragOver);
      window.removeEventListener("dragleave", onDragLeave);
      window.removeEventListener("drop", onDrop);
      window.removeEventListener("paste", onPaste);
      window.removeEventListener("keydown", onKey);
    };
  }, [addFiles]);

  const count = files.length + (text.trim() ? 1 : 0);

  const submit = async () => {
    if (!count || saving) return;
    setSaving(true);
    setErrors([]);
    const failed: string[] = [];
    let added = 0;

    // Each item is cleared once saved, so retrying only resends the ones that failed.
    if (text.trim()) {
      try {
        await knowledge.create({ title: titleFrom(text), content: text, type: "note" });
        setText("");
        added += 1;
      } catch (err) {
        failed.push(`Note: ${(err as Error).message}`);
      }
    }
    for (const file of files) {
      try {
        await uploads.upload(file, keepFile);
        setFiles((prev) => prev.filter((f) => f !== file));
        added += 1;
      } catch (err) {
        failed.push(`${file.name}: ${(err as Error).message}`);
      }
    }

    setSaving(false);
    setErrors(failed);
    if (added) window.dispatchEvent(new Event(ADDED_EVENT));
    if (!failed.length) {
      setOpen(false);
      setNotice(`Added ${added} ${added === 1 ? "item" : "items"}. Processing…`);
    }
  };

  return (
    <>
      <button type="button" className={`btn btn-primary ${styles.trigger}`} onClick={() => setOpen(true)}>
        + Add <kbd className={styles.key}>N</kbd>
      </button>

      {dragging && !open && <div className={styles.dropHint}>Drop files to add them</div>}
      {notice && <div className={styles.notice} role="status">{notice}</div>}

      <dialog ref={dialogRef} className={styles.dialog} onClose={() => setOpen(false)} aria-label="Add knowledge">
        <form
          onSubmit={(e) => { e.preventDefault(); submit(); }}
          onKeyDown={(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); submit(); } }}
          className={styles.form}
        >
          <textarea
            className={`input ${styles.text}`}
            placeholder="Write or paste anything. Drop files here too."
            value={text}
            onChange={(e) => setText(e.target.value)}
            autoFocus
          />

          {files.length > 0 && (
            <ul className={styles.files}>
              {files.map((file) => (
                <li key={`${file.name}:${file.size}:${file.lastModified}`}>
                  <span>{file.name} <small>· {fmtSize(file.size)}</small></span>
                  <button type="button" aria-label={`Remove ${file.name}`} onClick={() => setFiles((prev) => prev.filter((f) => f !== file))}>×</button>
                </li>
              ))}
            </ul>
          )}

          {errors.map((error) => <p key={error} className={styles.error} role="alert">{error}</p>)}

          <div className={styles.footer}>
            <label className={`btn btn-ghost ${styles.attach}`}>
              📎 Attach files
              <input type="file" multiple hidden onChange={(e) => { addFiles(Array.from(e.target.files ?? [])); e.target.value = ""; }} />
            </label>
            {files.length > 0 && (
              <label className={styles.keep}>
                <input type="checkbox" checked={keepFile} onChange={(e) => setKeepFile(e.target.checked)} />
                Keep originals
              </label>
            )}
            <span className={styles.spacer} />
            <button type="button" className="btn btn-ghost" onClick={() => setOpen(false)}>Close</button>
            <button type="submit" className="btn btn-primary" disabled={!count || saving} title="Ctrl+Enter">
              {saving ? "Adding…" : "Add"}
            </button>
          </div>
        </form>
      </dialog>
    </>
  );
}
