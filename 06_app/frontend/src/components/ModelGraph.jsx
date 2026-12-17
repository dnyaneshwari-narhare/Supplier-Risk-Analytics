import React, { useMemo, useState } from "react";
import { useApi } from "../lib/useApi.js";
import { layeredLayout } from "../lib/layout.js";
import { Status, typeClass } from "./ui.jsx";

const NW = 160, NH = 42;
// Tableau names tables 'dim_company.csv'. Normalise here too, so the diagram still works against an older API.
export const bare = (s = "") => s.replace(/\.(csv|txt|tsv|xlsx?)$/i, "");
function normalise(g) {
  const nodes = g.nodes.map((n) => ({ ...n, id: bare(n.id), label: bare(n.label) }));
  const ids = new Set(nodes.map((n) => n.id));
  const all = g.edges.map((e) => ({ ...e, source: bare(e.source), target: bare(e.target) }));
  const edges = all.filter((e) => ids.has(e.source) && ids.has(e.target));
  return { ...g, nodes, edges, unmatched: all.length - edges.length };
}
const FILL = { fact: "#1F4E79", dim: "#27AE60", ref: "#8E44AD", other: "#7F8C8D" };

function Graph({ g: raw }) {
  const g = useMemo(() => normalise(raw), [raw]);
  const [hover, setHover] = useState(null);
  const { pos, width, height } = useMemo(() => layeredLayout(g.nodes, g.edges, { nodeW: NW, nodeH: NH }), [g]);
  const edgeHot = (e) => hover && (e.source === hover || e.target === hover);
  return (
    <>
    {g.unmatched > 0 && <p className="banner err" role="alert">{g.unmatched} relationship(s) could not be matched to a table, so they are not drawn.</p>}
    <svg viewBox={`0 0 ${width} ${height}`} className="graph" style={{ maxHeight: Math.max(260, height) }} role="img" aria-label={`Data model for ${g.datasource}`}>
      {g.edges.map((e, i) => {
        const a = pos[e.source], b = pos[e.target];
        if (!a || !b) return null;
        const dy = Math.sign(b.y - a.y);                       // leave from the facing edge of each box
        const x1 = a.x, y1 = a.y + dy * (NH / 2), x2 = b.x, y2 = b.y - dy * (NH / 2);
        return (
          <g key={i} className={edgeHot(e) ? "edge hot" : "edge"}>
            <line x1={x1} y1={y1} x2={x2} y2={y2} />
            <text x={(x1 + x2) / 2} y={(y1 + y2) / 2 - 4} textAnchor="middle">
              {e.left_column === e.right_column ? e.left_column : `${e.left_column} = ${e.right_column}`}
            </text>
          </g>
        );
      })}
      {g.nodes.map((n) => {
        const p = pos[n.id];
        if (!p) return null;
        return (
          <g key={n.id} transform={`translate(${p.x - NW / 2},${p.y - NH / 2})`} onMouseEnter={() => setHover(n.id)} onMouseLeave={() => setHover(null)} className="node">
            <rect width={NW} height={NH} rx="8" fill={FILL[typeClass(n.id)]} opacity={hover && hover !== n.id ? 0.55 : 1} />
            <text x={NW / 2} y={18} textAnchor="middle" className="n1">{n.label.length > 24 ? n.label.slice(0, 23) + "…" : n.label}</text>
            <text x={NW / 2} y={33} textAnchor="middle" className="n2">{n.columns} cols</text>
            <title>{n.id} ← {n.source_file}</title>
          </g>
        );
      })}
    </svg>
    </>
  );
}

export default function ModelGraph({ version }) {
  const st = useApi("/graph", undefined, version);
  const [sel, setSel] = useState(0);
  const idx = st.data && sel < st.data.length ? sel : 0;
  return (
    <Status state={st}>
      {st.data && (
        <>
          <div className="toolbar">
            <label>Data source{" "}
              <select value={idx} onChange={(e) => setSel(Number(e.target.value))} aria-label="Data source">
                {st.data.map((g, i) => <option key={g.datasource} value={i}>{g.datasource} ({g.nodes.length} tables)</option>)}
              </select>
            </label>
            <span className="legend">
              {["fact", "dim", "ref", "other"].map((k) => <span key={k}><i style={{ background: FILL[k] }} /> {k}</span>)}
            </span>
          </div>
          {st.data[idx] && <Graph g={st.data[idx]} />}
          {st.data[idx]?.edges.length === 0 && <p className="muted">This data source has no relationships (single table).</p>}
        </>
      )}
    </Status>
  );
}