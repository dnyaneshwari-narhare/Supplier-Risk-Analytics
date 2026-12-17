import React from "react";

const LABELS = {
  data_sources: "Data sources", tables: "Tables", columns: "Columns", relationships: "Relationships",
  calculated_fields: "Calculated fields", parameters: "Parameters", worksheets: "Worksheets", dashboards: "Dashboards",
};

export default function Summary({ counts }) {
  return (
    <section className="cards" aria-label="Workbook summary">
      {Object.entries(LABELS).map(([k, label]) => (
        <div className="card" key={k}>
          <div className="num" data-testid={`count-${k}`}>{counts[k]?.toLocaleString() ?? "–"}</div>
          <div className="lbl">{label}</div>
        </div>
      ))}
    </section>
  );
}
