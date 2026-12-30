"use client";

import { useEffect, useState } from "react";
import { flow, FlowEvent, FlowStatus, FlowStep } from "@/lib/api";
import FlowMap from "./FlowMap";
import { MODULES, STATE_LABEL } from "./modules";
import styles from "./flow.module.css";

const EXAMPLES = {
  document: "Hosting invoice paid with card 4111 1111 1111 1111. Questions to someone@example.com.",
  question: "What did the hosting invoice say?",
};

export default function FlowPage() {
  const [mode, setMode] = useState<"dry" | "live">("dry");
  const [kind, setKind] = useState<"document" | "question">("document");
  const [text, setText] = useState(EXAMPLES.document);
  const [steps, setSteps] = useState<FlowStep[]>([]);
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [events, setEvents] = useState<FlowEvent[]>([]);
  const [picked, setPicked] = useState<number | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [status, setStatus] = useState<FlowStatus | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    flow.status().then(setStatus).catch((e: Error) => setError(e.message));
  }, []);

  // Live mode shows what the backend recorded, refreshed every two seconds.
  useEffect(() => {
    if (mode !== "live") return;
    const poll = () => flow.events().then(setEvents).catch((e: Error) => setError(e.message));
    poll();
    const id = setInterval(poll, 2000);
    return () => clearInterval(id);
  }, [mode]);

  useEffect(() => {
    if (!playing) return;
    const id = setTimeout(() => {
      if (index + 1 < steps.length) setIndex(index + 1);
      else setPlaying(false);
    }, 2200);
    return () => clearTimeout(id);
  }, [playing, index, steps.length]);

  const run = async () => {
    setError("");
    try {
      setSteps(await flow.simulate(text, kind));
      setIndex(0);
      setPlaying(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : "The dry run failed");
    }
  };

  const step = mode === "dry" ? steps[index] : undefined;
  const event = mode === "live" ? (events.find((e) => e.id === picked) ?? events.at(-1)) : undefined;
  const info = MODULES.find((m) => m.id === selected);

  return (
    <div className={styles.page}>
      <header>
        <h2>How your information flows</h2>
        <p className={styles.muted}>
          Click a box to see what it does.
          {status && ` Stored now: ${status.sources} source(s), ${status.chunks} chunk(s). ${
            status.watch_folders ? `${status.watch_folders} folder(s) watched.` : "No folders watched yet."
          }${status.openai_key ? "" : " No OpenAI key is set."}`}
        </p>
      </header>

      <div className={styles.tabs}>
        <button className={`btn ${mode === "dry" ? "btn-primary" : "btn-ghost"}`} onClick={() => setMode("dry")}>
          Try it (nothing is sent)
        </button>
        <button className={`btn ${mode === "live" ? "btn-primary" : "btn-ghost"}`} onClick={() => setMode("live")}>
          Live activity
        </button>
      </div>

      {mode === "dry" && (
        <div className={styles.controls}>
          <select
            className="input"
            aria-label="What to follow"
            value={kind}
            onChange={(e) => {
              const next = e.target.value as "document" | "question";
              setKind(next);
              setText(EXAMPLES[next]);
              setSteps([]);
              setPlaying(false);
            }}
          >
            <option value="document">Follow a document</option>
            <option value="question">Follow a question</option>
          </select>
          <textarea className="input" rows={2} value={text} onChange={(e) => setText(e.target.value)} />
          <button className="btn btn-primary" onClick={run} disabled={!text.trim()}>Run</button>
        </div>
      )}

      {error && <p className={styles.error}>{error}</p>}

      <FlowMap
        from={step?.from ?? event?.source ?? null}
        to={step?.to ?? event?.module ?? null}
        stepKey={step ? `dry-${index}` : `live-${event?.id}`}
        selected={selected}
        onSelect={(id) => setSelected(id === selected ? null : id)}
      />

      {info && (
        <section className={styles.panel}>
          <h3>{info.name} <span className={styles.badge}>{STATE_LABEL[info.state]}</span></h3>
          <p>{info.does}</p>
          <p className={styles.muted}><strong>Today:</strong> {info.today}</p>
          <p className={styles.muted}><strong>Code:</strong> <code>{info.code}</code></p>
        </section>
      )}

      {mode === "dry" && step && (
        <section className={styles.panel}>
          <div className={styles.stepper}>
            <button className="btn btn-ghost" onClick={() => { setPlaying(false); setIndex(index - 1); }} disabled={index === 0}>Back</button>
            <button className="btn btn-ghost" onClick={() => { if (!playing && index === steps.length - 1) setIndex(0); setPlaying(!playing); }}>
              {playing ? "Pause" : "Play"}
            </button>
            <button className="btn btn-ghost" onClick={() => { setPlaying(false); setIndex(index + 1); }} disabled={index === steps.length - 1}>Next</button>
            <span className={styles.muted}>Step {index + 1} of {steps.length}</span>
          </div>
          <h3>{step.title}</h3>
          <p>{step.detail}</p>
          {step.data && <pre className={styles.data}>{step.data}</pre>}
        </section>
      )}

      {mode === "live" && (
        <section className={styles.panel}>
          {events.length === 0 ? (
            <p className={styles.muted}>Nothing yet. Add something, load a file or ask a question, and it appears here.</p>
          ) : (
            <>
              {event?.sent && (
                <>
                  <h3>Sent to OpenAI (first part, as sent)</h3>
                  <pre className={styles.data}>{event.sent}</pre>
                </>
              )}
              <ul className={styles.events}>
                {[...events].reverse().map((e) => (
                  <li key={e.id}>
                    <button className={e.id === event?.id ? styles.eventActive : ""} onClick={() => setPicked(e.id)}>
                      <span className={styles.muted}>{new Date(e.time).toLocaleTimeString()}</span>
                      <strong>{MODULES.find((m) => m.id === e.module)?.name ?? e.module}</strong>
                      <span>{e.title}{e.detail && ` — ${e.detail}`}</span>
                    </button>
                  </li>
                ))}
              </ul>
              {picked !== null && <button className="btn btn-ghost" onClick={() => setPicked(null)}>Follow the latest</button>}
            </>
          )}
        </section>
      )}
    </div>
  );
}
