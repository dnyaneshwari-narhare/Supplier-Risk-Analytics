import React from "react";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "../App.jsx";

const counts = { data_sources: 2, tables: 4, columns: 20, relationships: 2, calculated_fields: 1, parameters: 1, worksheets: 1, dashboards: 1 };
const dsList = [
  { name: "fed.a", caption: "Supplier Risk Model", connection_class: "federated", table_count: 3, column_count: 12, relationship_count: 2 },
  { name: "fed.b", caption: "Master Dataset", connection_class: "federated", table_count: 1, column_count: 8, relationship_count: 0 },
];
const detail = {
  caption: "Supplier Risk Model",
  connections: [{ class: "textscan", filename: "fact_supplier_risk.csv", directory: "C:/data" }],
  tables: [
    { name: "fact_supplier_risk.csv", column_count: 2, columns: [{ name: "supplier_id", datatype: "integer", ordinal: 0 }, { name: "country_key", datatype: "integer", ordinal: 1 }] },
    { name: "dim_country.csv", column_count: 1, columns: [{ name: "country_key", datatype: "integer", ordinal: 0 }] },
  ],
  relationships: [{ left_table: "fact_supplier_risk", left_column: "country_key", right_table: "dim_country", right_column: "country_key", operator: "=" }],
  joins: [],
};
const graph = [{ datasource: "Supplier Risk Model", nodes: [
  { id: "fact_supplier_risk", label: "fact_supplier_risk", columns: 2, degree: 1, source_file: "fact_supplier_risk.csv" },
  { id: "dim_country", label: "dim_country", columns: 1, degree: 1, source_file: "dim_country.csv" }],
  edges: [{ source: "fact_supplier_risk", target: "dim_country", left_column: "country_key", right_column: "country_key" }] }];

function route(url) {
  const u = new URL(url, "http://x");
  const p = u.pathname;
  if (p === "/api/workbook") return { file: "t.twb", format_version: "18.1", platform: "win", origin: "extracted", counts };
  if (p === "/api/datasources") return dsList;
  if (p.startsWith("/api/datasources/")) return detail;
  if (p === "/api/graph") return graph;
  if (p === "/api/fields") return { total: 1, items: [{ column: "risk_score", datatype: "real", table: "fact_supplier_risk.csv", datasource: "Supplier Risk Model", source_file: "fact_supplier_risk.csv" }] };
  if (p === "/api/lineage") return [{ worksheet: "WS1", data_source: "Master Dataset", tables: ["master_dataset.csv"], source_files: ["master_dataset.csv"], dashboards: ["D1"] }];
  if (p === "/api/worksheets") return [];
  if (p === "/api/dashboards") return [];
  if (p === "/api/calculated-fields") return [{ name: "c1", caption: "Risk Gap", data_source: "X", datatype: "real", role: "measure", formula: "AVG([a])" }];
  if (p === "/api/parameters") return [];
  throw new Error("unmocked " + url);
}

beforeEach(() => {
  global.fetch = vi.fn((url, opts) => {
    if (opts?.method === "POST") return Promise.resolve({ ok: true, json: async () => ({ counts }) });
    try { return Promise.resolve({ ok: true, json: async () => route(url) }); }
    catch (e) { return Promise.resolve({ ok: false, statusText: "boom", json: async () => ({ detail: e.message }) }); }
  });
});

test("shows workbook summary counts and default data-source detail", async () => {
  render(<App />);
  expect(await screen.findByText("t.twb")).toBeInTheDocument();
  expect(screen.getByTestId("count-tables")).toHaveTextContent("4");
  expect(await screen.findByRole("heading", { name: "Supplier Risk Model" })).toBeInTheDocument();
  expect(screen.getByText("fact_supplier_risk.csv", { selector: "b" })).toBeInTheDocument();
});

test("expands a table to reveal its columns", async () => {
  render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: /dim_country\.csv/ }));
  expect(await screen.findByText("country_key", { selector: "td" })).toBeInTheDocument();
});

test("data model tab draws one node per table and an edge label", async () => {
  render(<App />);
  await userEvent.click(await screen.findByRole("tab", { name: "Data model" }));
  const svg = await screen.findByRole("img", { name: /Data model for Supplier Risk Model/ });
  expect(within(svg).getByText("fact_supplier_risk")).toBeInTheDocument();
  expect(within(svg).getByText("dim_country")).toBeInTheDocument();
  expect(within(svg).getByText("country_key")).toBeInTheDocument();
});

test("field explorer queries the API with the search term", async () => {
  render(<App />);
  await userEvent.click(await screen.findByRole("tab", { name: "Field explorer" }));
  await userEvent.type(await screen.findByLabelText("Search fields"), "risk");
  await waitFor(() => expect(global.fetch.mock.calls.some(([u]) => String(u).includes("/api/fields?") && String(u).includes("search=risk"))).toBe(true));
  expect(await screen.findByText("risk_score")).toBeInTheDocument();
});

test("lineage and calculation tabs render rows", async () => {
  render(<App />);
  await userEvent.click(await screen.findByRole("tab", { name: "Lineage" }));
  expect(await screen.findByText("WS1")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("tab", { name: /Calculations/ }));
  expect(await screen.findByText("AVG([a])")).toBeInTheDocument();
});

test("upload posts the file and shows a success banner", async () => {
  render(<App />);
  const input = await screen.findByTestId("upload-input");
  await userEvent.upload(input, new File(["<workbook/>"], "new.twb", { type: "application/xml" }));
  expect(await screen.findByText(/Loaded new\.twb/)).toBeInTheDocument();
  expect(global.fetch.mock.calls.some(([, o]) => o?.method === "POST")).toBe(true);
});

test("API failure is surfaced to the user", async () => {
  global.fetch = vi.fn(() => Promise.resolve({ ok: false, statusText: "x", json: async () => ({ detail: "503: No workbook loaded" }) }));
  render(<App />);
  expect((await screen.findAllByRole("alert"))[0]).toHaveTextContent("No workbook loaded");
});
