"use client";

import { useState } from "react";
import { search, SearchResult } from "@/lib/api";
import styles from "../panels.module.css";
import MovePanel from "../watchdog/MovePanel";

/** Search the vector database directly, without asking the chat model. */
export default function SearchBox({ onMoved }: { onMoved: () => void }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResult[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [moving, setMoving] = useState<string | null>(null);

  const run = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!query.trim()) return;
    setBusy(true);
    setError("");
    try {
      setResults((await search.query({ query })).results);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className={styles.panel}>
      <h3>Search your files</h3>
      <form className={styles.folder} onSubmit={run}>
        <input
          className="input"
          aria-label="Search your files"
          placeholder="What are you looking for?"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <button className="btn btn-primary" type="submit" disabled={busy || !query.trim()}>
          {busy ? "Searching…" : "Search"}
        </button>
      </form>
      <p className={styles.muted}>Your search words are sent to OpenAI (masked). No answer is written.</p>
      {error && <p className={styles.error}>{error}</p>}
      {results?.length === 0 && <p>Nothing found.</p>}
      {results && results.length > 0 && (
        <ul className={styles.results}>
          {results.map((r, i) => (
            <li key={i}>
              <strong>{r.title}</strong> <span className={styles.muted}>match {r.score.toFixed(2)}</span>
              {r.path && <span className={styles.muted}>{r.path}</span>}
              <span className={styles.snippet}>{r.chunk_text}</span>
              {r.path && (
                <button className="btn btn-ghost" onClick={() => setMoving(r.path)}>Move or rename</button>
              )}
            </li>
          ))}
        </ul>
      )}
      {moving && (
        <MovePanel
          path={moving}
          onClose={() => setMoving(null)}
          onMoved={() => {
            run();
            onMoved();
          }}
        />
      )}
    </section>
  );
}
