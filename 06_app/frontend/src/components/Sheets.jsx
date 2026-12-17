import React from "react";
import { useApi } from "../lib/useApi.js";
import { Status } from "./ui.jsx";

function DashboardPreview({ d }) {
  const w = Number(d.size?.maxwidth ?? 1400), h = Number(d.size?.maxheight ?? 900);
  const pct = (v) => `${(Number(v) / 1000).toFixed(2)}%`;
  return (
    <div className="dash" style={{ aspectRatio: `${w} / ${h}` }} role="img" aria-label={`Layout of ${d.name}`}>
      {d.zones.filter((z) => z.w && z.x != null).map((z) => (
        <div key={z.id} className={`zone ${z.type}`} style={{ left: pct(z.x), top: pct(z.y), width: pct(z.w), height: pct(z.h) }} title={z.name ?? z.text}>
                    <span>{z.type === "worksheet" ? `▦ ${z.name}` : z.type === "bitmap" ? "🖼 Image" : (z.text || "").split("\n")[0]}</span>
        </div>
      ))}
    </div>
  );
}

export default function Sheets({ version }) {
  const ws = useApi("/worksheets", undefined, version);
  const db = useApi("/dashboards", undefined, version);
  return (
    <>
      <h2>Dashboards</h2>
      <Status state={db}>
        {db.data?.map((d) => (
          <section key={d.name} className="panel">
            <h3>{d.name} <span className="muted">· {d.zone_count} zones · {d.worksheets.length} worksheets{d.size ? ` · ${d.size.maxwidth}×${d.size.maxheight}` : ""}</span></h3>
            <DashboardPreview d={d} />
          </section>
        ))}
        {db.data?.length === 0 && <p className="muted">No dashboards.</p>}
      </Status>
      <h2>Worksheets</h2>
      <Status state={ws}>
        <div className="grid2">
          {ws.data?.map((w) => (
            <section key={w.name} className="panel">
              <h3>{w.name}</h3>
              <p className="muted">{w.mark_type ?? "–"} mark · {w.data_sources.join(", ") || "no data source"}</p>
              <table className="grid small">
                <thead><tr><th>Field</th><th>Agg</th><th>Role</th></tr></thead>
                <tbody>{w.fields.map((f, i) => <tr key={i}><td className="mono">{f.field}</td><td>{f.aggregation ?? "–"}</td><td>{f.role}</td></tr>)}</tbody>
              </table>
              <p className="mono small">rows: {w.rows ?? "–"}<br />cols: {w.columns ?? "–"}</p>
              {w.filters.length > 0 && <p className="small">Filters: {w.filters.map((f) => f.column).join(", ")}</p>}
            </section>
          ))}
        </div>
      </Status>
    </>
  );
}
