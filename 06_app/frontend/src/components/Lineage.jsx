import React from "react";
import { useApi } from "../lib/useApi.js";
import { Status } from "./ui.jsx";

export default function Lineage({ version }) {
  const st = useApi("/lineage", undefined, version);
  return (
    <Status state={st}>
      <p className="muted">Each row traces a worksheet to its data source, underlying tables and source files.</p>
      <table className="grid">
        <thead><tr><th>Dashboard</th><th>Worksheet</th><th>Data source</th><th>Tables</th><th>Source files</th></tr></thead>
        <tbody>
          {st.data?.map((l, i) => (
            <tr key={i}>
              <td>{l.dashboards.join(", ") || "–"}</td><td>{l.worksheet}</td><td>{l.data_source}</td>
              <td className="mono">{l.tables.join(", ")}</td><td className="mono">{l.source_files.join(", ")}</td>
            </tr>
          ))}
          {st.data?.length === 0 && <tr><td colSpan="5" className="muted">No worksheet lineage found.</td></tr>}
        </tbody>
      </table>
    </Status>
  );
}
