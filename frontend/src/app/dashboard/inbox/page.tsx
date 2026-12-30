"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { KnowledgeNode, KnowledgeNodeDetail, nodes, topics, TopicStatus } from "@/lib/api";
import MovePanel from "@/components/watchdog/MovePanel";
import styles from "@/components/panels.module.css";

const SHOWN = 100; // files listed under an opened topic

export default function KnowledgePage() {
  const [list, setList] = useState<KnowledgeNode[]>([]);
  const [status, setStatus] = useState<TopicStatus | null>(null);
  const [open, setOpen] = useState<KnowledgeNodeDetail | null>(null);
  const [moving, setMoving] = useState<string | null>(null);
  const [building, setBuilding] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(
    () =>
      Promise.all([nodes.list(), topics.status()])
        .then(([n, s]) => {
          setList(n);
          setStatus(s);
        })
        .catch((e: Error) => setError(e.message)),
    [],
  );

  useEffect(() => {
    load();
  }, [load]);

  const build = async () => {
    setBuilding(true);
    setError("");
    setOpen(null);
    try {
      await topics.build();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not build the topics");
    } finally {
      setBuilding(false);
      load();
    }
  };

  const toggle = async (id: string) => {
    if (open?.id === id) return setOpen(null);
    try {
      setOpen(await nodes.get(id));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not open the topic");
    }
  };

  return (
    <div className={styles.page}>
      <header>
        <h2>Knowledge</h2>
        <p className={styles.muted}>
          Topics are groups of files that sit close together on the <Link href="/dashboard/vectors">vector map</Link>.
        </p>
      </header>

      {status && (
        <section className={styles.panel}>
          <p>
            {status.files === 0
              ? "Nothing is indexed yet. Build the vector map first."
              : status.unassigned === 0
                ? `Up to date: ${status.files} files in ${status.topics} topics.`
                : `${status.unassigned} of ${status.files} files are not in a topic yet.`}
          </p>
          <p className={styles.muted}>
            Updating the vector map adds new files to these topics. Rebuild regroups everything and replaces them. To name them, a few file names and short masked excerpts from each
            group are sent to OpenAI.
          </p>
          <div className={styles.actions}>
            <button className="btn btn-primary" disabled={building || status.building || !status.files} onClick={build}>
              {building || status.building ? "Building topics…" : status.topics ? "Rebuild topics" : "Build topics"}
            </button>
          </div>
        </section>
      )}

      {error && <p className={styles.error}>{error}</p>}
      {moving && (
        <MovePanel
          path={moving}
          onClose={() => setMoving(null)}
          onMoved={() => {
            if (open) nodes.get(open.id).then(setOpen).catch(() => setOpen(null));
          }}
        />
      )}

      {list.map((node) => (
        <section key={node.id} className={styles.panel}>
          <div className={styles.folder}>
            <button className="btn btn-ghost" aria-expanded={open?.id === node.id} onClick={() => toggle(node.id)}>
              {open?.id === node.id ? "▼" : "▶"} <strong>{node.name}</strong>
              <span className={styles.muted}>{node.source_count} files</span>
            </button>
            <Link className="btn btn-ghost" href={`/dashboard/vectors?topic=${encodeURIComponent(node.name)}`}>
              Show on map
            </Link>
          </div>
          {node.summary && <p className={styles.muted}>{node.summary}</p>}
          {open?.id === node.id && (
            <ul className={styles.results}>
              {open.sources.slice(0, SHOWN).map((s) => (
                <li key={s.id}>
                  <strong>{s.title}</strong>
                  {s.path && <span className={styles.muted}> {s.path} </span>}
                  {s.path && <button className="btn btn-ghost" onClick={() => setMoving(s.path!)}>Move or rename</button>}
                </li>
              ))}
              {open.sources.length > SHOWN && (
                <li className={styles.muted}>{open.sources.length - SHOWN} more. Use “Show on map” to see all of them.</li>
              )}
            </ul>
          )}
        </section>
      ))}
    </div>
  );
}
