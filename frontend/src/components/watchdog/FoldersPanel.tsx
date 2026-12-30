"use client";

import { useEffect, useState } from "react";
import { Folders, watchdog } from "@/lib/api";
import styles from "../panels.module.css";

type Kind = "watch" | "never_send";

const LABEL: Record<Kind, { title: string; hint: string; placeholder: string }> = {
  watch: { title: "Folders to read", hint: "Only these are listed and indexed.", placeholder: "~" },
  never_send: {
    title: "Never send",
    hint: "Listed, but their contents never leave this computer.",
    placeholder: "~/Documents/work",
  },
};

/** Choose what Theoker may read. Saved on this computer. */
export default function FoldersPanel({ onChange }: { onChange: () => void }) {
  const [folders, setFolders] = useState<Folders | null>(null);
  const [draft, setDraft] = useState<Record<Kind, string>>({ watch: "", never_send: "" });
  const [error, setError] = useState("");

  useEffect(() => {
    watchdog.folders().then(setFolders).catch((e: Error) => setError(e.message));
  }, []);

  if (!folders) return error ? <p className={styles.error}>{error}</p> : null;

  const save = async (kind: Kind, paths: string[]) => {
    const current = { watch: folders.watch.map((f) => f.path), never_send: folders.never_send.map((f) => f.path) };
    const next = { ...current, [kind]: paths };
    setError("");
    try {
      setFolders(await watchdog.saveFolders(next.watch, next.never_send));
      setDraft((d) => ({ ...d, [kind]: "" }));
      onChange();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save");
    }
  };

  return (
    <details className={styles.panel}>
      <summary>
        Change folders: reading {folders.watch.map((f) => f.path).join(", ") || "nothing"}
        {folders.never_send.length > 0 && `, ${folders.never_send.length} never sent`}
      </summary>
      {(["watch", "never_send"] as Kind[]).map((kind) => (
        <div key={kind} className={styles.folders}>
          <h3>{LABEL[kind].title}</h3>
          <p className={styles.muted}>{LABEL[kind].hint}</p>
          {folders[kind].map((folder) => (
            <div key={folder.path} className={styles.folder}>
              <span>
                {folder.path}
                {!folder.exists && <span className={styles.error}> not found</span>}
              </span>
              <button
                className="btn btn-ghost"
                onClick={() => save(kind, folders[kind].map((f) => f.path).filter((p) => p !== folder.path))}
              >
                Remove
              </button>
            </div>
          ))}
          <form
            className={styles.folder}
            onSubmit={(e) => {
              e.preventDefault();
              if (draft[kind].trim()) save(kind, [...folders[kind].map((f) => f.path), draft[kind]]);
            }}
          >
            <input
              className="input"
              aria-label={LABEL[kind].title}
              placeholder={LABEL[kind].placeholder}
              value={draft[kind]}
              onChange={(e) => setDraft((d) => ({ ...d, [kind]: e.target.value }))}
            />
            <button className="btn btn-ghost" type="submit">Add folder</button>
          </form>
        </div>
      ))}
      {error && <p className={styles.error}>{error}</p>}
    </details>
  );
}
