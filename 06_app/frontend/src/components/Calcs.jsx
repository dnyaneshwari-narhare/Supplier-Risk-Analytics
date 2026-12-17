import React from "react";
import { useApi } from "../lib/useApi.js";
import { Status } from "./ui.jsx";

export default function Calcs({ version }) {
  const calcs = useApi("/calculated-fields", undefined, version);
  const params = useApi("/parameters", undefined, version);
  return (
    <>
      <h2>Calculated fields</h2>
      <Status state={calcs}>
        <table className="grid">
          <thead><tr><th>Name</th><th>Data source</th><th>Type</th><th>Formula</th></tr></thead>
          <tbody>
            {calcs.data?.map((c) => (
              <tr key={c.data_source + c.name}><td>{c.caption ?? c.name}</td><td>{c.data_source}</td><td>{c.datatype} · {c.role}</td><td className="mono">{c.formula}</td></tr>
            ))}
            {calcs.data?.length === 0 && <tr><td colSpan="4" className="muted">None.</td></tr>}
          </tbody>
        </table>
      </Status>
      <h2>Parameters</h2>
      <Status state={params}>
        <table className="grid">
          <thead><tr><th>Name</th><th>Type</th><th>Domain</th><th>Current value</th></tr></thead>
          <tbody>
            {params.data?.map((p) => (
              <tr key={p.name}>
                <td>{p.caption ?? p.name}</td><td>{p.datatype}</td>
                <td>{p.domain}{p.range ? ` (${p.range.min}–${p.range.max}, step ${p.range.granularity})` : ""}{p.members?.length ? ` [${p.members.join(", ")}]` : ""}</td>
                <td>{p.current_value}</td>
              </tr>
            ))}
            {params.data?.length === 0 && <tr><td colSpan="4" className="muted">None.</td></tr>}
          </tbody>
        </table>
      </Status>
    </>
  );
}
