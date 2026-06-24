"use client";

import React from "react";

/**
 * Tiny, dependency-free Markdown renderer for chat bubbles.
 *
 * Supports the subset LLMs actually emit: **bold**, *italic*, `inline code`, bullet lists
 * (- / *), numbered lists (1.), and paragraphs. It builds React elements (never
 * dangerouslySetInnerHTML), so model output can't inject markup — safe by construction.
 * Partial/unclosed markup during streaming just renders as literal text until it closes,
 * exactly like ChatGPT.
 */

const codeStyle: React.CSSProperties = {
  background: "var(--bg-hover)",
  padding: "1px 5px",
  borderRadius: 4,
  fontSize: "0.85em",
  fontFamily: "var(--font-mono, monospace)",
};

const INLINE = /(\*\*([^*]+)\*\*|\*([^*]+)\*|`([^`]+)`)/g;

function renderInline(text: string, keyPrefix: string): React.ReactNode[] {
  const nodes: React.ReactNode[] = [];
  let last = 0;
  let i = 0;
  let m: RegExpExecArray | null;
  INLINE.lastIndex = 0;
  while ((m = INLINE.exec(text)) !== null) {
    if (m.index > last) nodes.push(text.slice(last, m.index));
    if (m[2] !== undefined) nodes.push(<strong key={`${keyPrefix}-b${i}`}>{m[2]}</strong>);
    else if (m[3] !== undefined) nodes.push(<em key={`${keyPrefix}-i${i}`}>{m[3]}</em>);
    else if (m[4] !== undefined) nodes.push(<code key={`${keyPrefix}-c${i}`} style={codeStyle}>{m[4]}</code>);
    last = m.index + m[0].length;
    i++;
  }
  if (last < text.length) nodes.push(text.slice(last));
  return nodes;
}

export default function Markdown({ text }: { text: string }) {
  const lines = text.split("\n");
  const blocks: React.ReactNode[] = [];
  let para: string[] = [];
  let list: { ordered: boolean; items: string[] } | null = null;
  let key = 0;

  const flushPara = () => {
    if (!para.length) return;
    blocks.push(
      <p key={`p${key++}`} style={{ lineHeight: 1.6, margin: blocks.length ? "8px 0 0" : 0 }}>
        {renderInline(para.join(" "), `p${key}`)}
      </p>,
    );
    para = [];
  };
  const flushList = () => {
    if (!list) return;
    const items = list.items.map((it, idx) => <li key={idx}>{renderInline(it, `li${key}-${idx}`)}</li>);
    blocks.push(
      list.ordered
        ? <ol key={`ol${key++}`} style={{ margin: "6px 0 0", paddingLeft: 22, lineHeight: 1.6 }}>{items}</ol>
        : <ul key={`ul${key++}`} style={{ margin: "6px 0 0", paddingLeft: 22, lineHeight: 1.6 }}>{items}</ul>,
    );
    list = null;
  };

  for (const raw of lines) {
    const line = raw.trimEnd();
    const bullet = line.match(/^\s*[-*]\s+(.*)$/);
    const numbered = line.match(/^\s*\d+\.\s+(.*)$/);

    if (bullet) {
      flushPara();
      if (!list || list.ordered) { flushList(); list = { ordered: false, items: [] }; }
      list.items.push(bullet[1]);
    } else if (numbered) {
      flushPara();
      if (!list || !list.ordered) { flushList(); list = { ordered: true, items: [] }; }
      list.items.push(numbered[1]);
    } else if (line.trim() === "") {
      flushPara();
      flushList();
    } else {
      flushList();
      para.push(line);
    }
  }
  flushPara();
  flushList();

  return <>{blocks}</>;
}
