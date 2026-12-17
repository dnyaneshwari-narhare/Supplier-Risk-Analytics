"""Generate STAR_SCHEMA.md (Mermaid ERD + table catalogue) from schema.json"""
import json
from pathlib import Path
here = Path(__file__).parent
S = json.load(open(here / "schema.json"))
L = ["# Star Schema (Galaxy / Constellation)\n",
     "The supplier-risk, ESG and geopolitical facts share conformed dimensions (`dim_company`, `dim_country`, `dim_date`). "
     "The logistics-orders, shipment and production-quality datasets carry no supplier or country key, so they are modelled as separate stars rather than forced joins.\n",
     "```mermaid", "erDiagram"]
for r in S["relationships"]:
    card = "||--||" if r["cardinality"] == "one-to-one" else "}o--||"
    L.append(f'    {r["from_table"]} {card} {r["to_table"]} : "{r["from_column"]}"')
for t in S["tables"]:
    if t["type"] == "master": continue
    L.append(f'    {t["name"]} {{')
    for c in t["columns"]:
        if c["role"] in ("primary_key", "foreign_key"):
            L.append(f'        {"int" if "int" in c["dtype"] else "string"} {c["name"]} {"PK" if c["role"]=="primary_key" else "FK"}')
    L.append("    }")
L += ["```\n", "## Table catalogue\n", "| Table | Type | Rows | Grain | Source |", "|---|---|---:|---|---|"]
for t in S["tables"]:
    L.append(f'| `{t["name"]}` | {t["type"]} | {t["row_count"]:,} | {t["grain"]} | {t["source_file"]} |')
L += ["\n## Relationships\n", "| From (many) | To (one) | Cardinality |", "|---|---|---|"]
for r in S["relationships"]:
    L.append(f'| `{r["from_table"]}.{r["from_column"]}` | `{r["to_table"]}.{r["to_column"]}` | {r["cardinality"]} |')
L += ["\n## Design notes\n",
      "- **Surrogate integer keys** on all dimensions; natural keys (ticker, ISO3, raw label) retained as attributes.",
      "- **`dim_country_alias`** keeps every raw label (English/German) mapped to one `country_key` - lineage back to the source files.",
      "- **Annual-grain facts** (`fact_geopolitical_risk`) join `dim_date` on the first day of the year (`YYYY0101`).",
      "- **`fact_production_quality`** and **`fact_shipment`** have no date in the source; the delivery star joins only its three descriptive dimensions.",
      "- **`master_dataset`** is a denormalised table (supplier + country risk + benchmarks) for flat analysis; it is not part of the relationship graph.",
      "- **`ref_global_benchmark`** is a disconnected reference table used by benchmark measures."]
(here / "STAR_SCHEMA.md").write_text("\n".join(L), encoding="utf-8")
print("ok")
