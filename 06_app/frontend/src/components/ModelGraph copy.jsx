import React, { useMemo, useState } from "react";
import { useApi } from "../lib/useApi.js";
import { radialLayout } from "../lib/layout.js";
import { Status, typeClass } from "./ui.jsx";

const W = 900, H = 560, NW = 150, NH = 38;
const FILL = { fact: "#1F4E79", dim: "#27AE60", ref: "#8E44AD", other: "#7F8C8D" };

function Graph({ g }) {
  const [hover, setHover] = useState(null);
  const pos = useMemo(() => radialLayout(g.nodes, g.edges, W, H), [g]);
  const edgeHot = (e) => hover && (e.source === hover || e.target === hover);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="graph" role="img" aria-label={`Data model for ${g.datasource}`}>
      {g.edges.map((e, i) => {
        const a = pos[e.source], b = pos[e.target];
        if (!a || !b) return null;
        return (
          <g key={i} className={edgeHot(e) ? "edge hot" : "edge"}>
            <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} />
            <text x={(a.x + b.x) / 2} y={(a.y + b.y) / 2 - 4} textAnchor="middle">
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
            <text x={NW / 2} y={16} textAnchor="middle" className="n1">{n.label.length > 22 ? n.label.slice(0, 21) + "…" : n.label}</text>
            <text x={NW / 2} y={30} textAnchor="middle" className="n2">{n.columns} cols</text>
            <title>{n.id} ← {n.source_file}</title>
          </g>
        );
      })}
    </svg>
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
