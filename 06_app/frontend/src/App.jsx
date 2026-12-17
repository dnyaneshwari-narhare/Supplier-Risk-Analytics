import React, { useState } from "react";
import { api } from "./api.js";
import { useApi } from "./lib/useApi.js";
import Summary from "./components/Summary.jsx";
import DataSources from "./components/DataSources.jsx";
import ModelGraph from "./components/ModelGraph.jsx";
import FieldExplorer from "./components/FieldExplorer.jsx";
import Sheets from "./components/Sheets.jsx";
import Lineage from "./components/Lineage.jsx";
import Calcs from "./components/Calcs.jsx";

export const UI_VERSION = "1.2.0";
const TABS = [
  ["sources", "Data sources"],
  ["model", "Data model"],
  ["fields", "Field explorer"],
  ["sheets", "Worksheets & dashboards"],
  ["lineage", "Lineage"],
  ["calcs", "Calculations & parameters"],
];

export default function App() {
  const [tab, setTab] = useState("sources");
  const [version, setVersion] = useState(0);
  const [uploadMsg, setUploadMsg] = useState(null);
  const wb = useApi("/workbook", undefined, version);
  const health = useApi("/health", undefined, version);

  async function onUpload(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadMsg({ kind: "info", text: `Uploading ${file.name}…` });
    try {
      const r = await api.upload(file);
      setUploadMsg({ kind: "ok", text: `Loaded ${file.name}: ${r.counts.data_sources} data sources, ${r.counts.tables} tables` });
      setVersion((v) => v + 1);
    } catch (err) {
      setUploadMsg({ kind: "err", text: err.message });
    }
    e.target.value = "";
  }

  return (
    <div className="app">
      <header className="top">
        <div>
          <h1>Tableau Metadata Explorer</h1>
          <p className="sub">
            {wb.data
              ? <>Workbook <b>{wb.data.file}</b> · format {wb.data.format_version} · {wb.data.platform ?? "n/a"} · <span className="muted">{wb.data.origin}</span></>
              : wb.error ? "No workbook loaded" : "Loading…"}
          </p>
        </div>
        <label className="btn">
          Upload .twb / .twbx
          <input type="file" accept=".twb,.twbx" onChange={onUpload} hidden data-testid="upload-input" />
        </label>
      </header>

      {uploadMsg && <div className={`banner ${uploadMsg.kind}`} role="status">{uploadMsg.text}</div>}
      {wb.error && <div className="banner err" role="alert">{wb.error.message}</div>}

      {wb.data && <Summary counts={wb.data.counts} />}

      <nav className="tabs" role="tablist">
        {TABS.map(([id, label]) => (
          <button key={id} role="tab" aria-selected={tab === id} className={tab === id ? "tab active" : "tab"} onClick={() => setTab(id)}>
            {label}
          </button>
        ))}
      </nav>

      <main>
        {tab === "sources" && <DataSources version={version} />}
        {tab === "model" && <ModelGraph version={version} />}
        {tab === "fields" && <FieldExplorer version={version} />}
        {tab === "sheets" && <Sheets version={version} />}
        {tab === "lineage" && <Lineage version={version} />}
        {tab === "calcs" && <Calcs version={version} />}
      </main>
      <footer className="muted foot" data-testid="versions">
        UI {UI_VERSION} · API {health.data?.version ?? "unknown (old backend - please update)"}
      </footer>
    </div>
  );
}