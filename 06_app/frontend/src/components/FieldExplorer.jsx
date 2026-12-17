import React, { useEffect, useState } from "react";
import { useApi, useDebounced } from "../lib/useApi.js";
import { Status } from "./ui.jsx";

const PAGE = 25;

export default function FieldExplorer({ version }) {
  const [search, setSearch] = useState("");
  const [ds, setDs] = useState("");
  const [dtype, setDtype] = useState("");
  const [offset, setOffset] = useState(0);
  const q = useDebounced(search);
  const sources = useApi("/datasources", undefined, version);
  const st = useApi("/fields", { search: q, datasource: ds, datatype: dtype, limit: PAGE, offset }, version);
  useEffect(() => setOffset(0), [q, ds, dtype]);
  const total = st.data?.total ?? 0;

  return (
    <>
      <div className="toolbar">
        <input type="search" placeholder="Search columns or tables…" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search fields" />
        <select value={ds} onChange={(e) => setDs(e.target.value)} aria-label="Filter by data source">
          <option value="">All data sources</option>
          {sources.data?.map((d) => <option key={d.name} value={d.caption}>{d.caption}</option>)}
        </select>
        <select value={dtype} onChange={(e) => setDtype(e.target.value)} aria-label="Filter by data type">
          <option value="">All types</option>
          {["integer", "real", "string", "date"].map((t) => <option key={t}>{t}</option>)}
        </select>
        <span className="muted" data-testid="field-total">{total.toLocaleString()} fields</span>
      </div>
      <Status state={st}>
        {st.data && (
          <>
            <table className="grid">
              <thead><tr><th>Column</th><th>Type</th><th>Table</th><th>Data source</th><th>Source file</th></tr></thead>
              <tbody>
                {st.data.items.map((f, i) => (
                  <tr key={i}><td className="mono">{f.column}</td><td>{f.datatype}</td><td>{f.table}</td><td>{f.datasource}</td><td className="mono">{f.source_file}</td></tr>
                ))}
                {st.data.items.length === 0 && <tr><td colSpan="5" className="muted">No matching fields.</td></tr>}
              </tbody>
            </table>
            <div className="pager">
              <button className="btn sm" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>← Prev</button>
              <span>{total ? `${offset + 1}–${Math.min(offset + PAGE, total)} of ${total}` : "0"}</span>
              <button className="btn sm" disabled={offset + PAGE >= total} onClick={() => setOffset(offset + PAGE)}>Next →</button>
            </div>
          </>
        )}
      </Status>
    </>
  );
}
