import React, { useEffect, useState } from "react";
import { useApi } from "../lib/useApi.js";
import { Status, typeClass } from "./ui.jsx";

function Detail({ caption, version }) {
  const st = useApi(`/datasources/${encodeURIComponent(caption)}`, undefined, version);
  const [open, setOpen] = useState(null);
  useEffect(() => setOpen(null), [caption]);
  return (
    <Status state={st}>
      {st.data && (
        <div className="detail">
          <h2>{st.data.caption}</h2>
          <h3>Connections</h3>
          <table className="grid">
            <thead><tr><th>Class</th><th>File / DB</th><th>Location</th></tr></thead>
            <tbody>
              {st.data.connections.map((c, i) => (
                <tr key={i}><td>{c.class}</td><td>{c.filename ?? c.dbname ?? "–"}</td><td className="mono">{c.directory ?? c.server ?? "–"}</td></tr>
              ))}
            </tbody>
          </table>

          <h3>Tables ({st.data.tables.length})</h3>
          {st.data.tables.map((t) => (
            <div key={t.name} className="acc">
              <button className="acc-h" aria-expanded={open === t.name} onClick={() => setOpen(open === t.name ? null : t.name)}>
                <span className={`pill ${typeClass(t.name)}`}>{typeClass(t.name)}</span>
                <b>{t.name}</b>
                <span className="muted"> · {t.column_count} columns</span>
              </button>
              {open === t.name && (
                <table className="grid small">
                  <thead><tr><th>#</th><th>Column</th><th>Type</th></tr></thead>
                  <tbody>{t.columns.map((c) => <tr key={c.name}><td>{c.ordinal}</td><td className="mono">{c.name}</td><td>{c.datatype}</td></tr>)}</tbody>
                </table>
              )}
            </div>
          ))}

          {(st.data.relationships.length > 0 || st.data.joins.length > 0) && <h3>Relationships</h3>}
          {st.data.relationships.length > 0 && (
            <table className="grid">
              <thead><tr><th>Left</th><th></th><th>Right</th></tr></thead>
              <tbody>
                {st.data.relationships.map((r, i) => (
                  <tr key={i}>
                    <td className="mono">{r.left_table}.{r.left_column}</td><td>{r.operator}</td><td className="mono">{r.right_table}.{r.right_column}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {st.data.joins.map((j, i) => <p key={i} className="mono">{j.join_type} join: {j.columns.join(" = ")}</p>)}
        </div>
      )}
    </Status>
  );
}

export default function DataSources({ version }) {
  const list = useApi("/datasources", undefined, version);
  const [sel, setSel] = useState(null);
  const current = sel && list.data?.some((d) => d.caption === sel) ? sel : list.data?.[0]?.caption;
  return (
    <Status state={list}>
      <div className="split">
        <ul className="list" aria-label="Data sources">
          {list.data?.map((d) => (
            <li key={d.name}>
              <button className={current === d.caption ? "item active" : "item"} onClick={() => setSel(d.caption)}>
                <b>{d.caption}</b>
                <span className="muted">{d.table_count} tables · {d.relationship_count} relationships · {d.connection_class}</span>
              </button>
            </li>
          ))}
        </ul>
        {current && <Detail caption={current} version={version} />}
      </div>
    </Status>
  );
}
