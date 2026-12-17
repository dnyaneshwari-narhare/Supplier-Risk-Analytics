# Star Schema (Galaxy / Constellation)

The supplier-risk, ESG and geopolitical facts share conformed dimensions (`dim_company`, `dim_country`, `dim_date`). The logistics-orders, shipment and production-quality datasets carry no supplier or country key, so they are modelled as separate stars rather than forced joins.

```mermaid
erDiagram
    fact_supplier_risk }o--|| dim_company : "company_key"
    fact_supplier_risk }o--|| dim_country : "country_key"
    fact_supplier_risk }o--|| dim_risk_level : "risk_level_key"
    fact_esg_score ||--|| dim_company : "company_key"
    fact_esg_score }o--|| dim_date : "processed_date_key"
    fact_geopolitical_risk }o--|| dim_country : "country_key"
    fact_geopolitical_risk }o--|| dim_date : "date_key"
    dim_country_alias }o--|| dim_country : "country_key"
    fact_logistics_orders }o--|| dim_date : "date_key"
    fact_logistics_orders }o--|| dim_customer : "customer_key"
    fact_logistics_orders }o--|| dim_location : "location_key"
    fact_logistics_orders }o--|| dim_business_type : "business_type_key"
    fact_shipment }o--|| dim_warehouse : "warehouse_key"
    fact_shipment }o--|| dim_ship_mode : "ship_mode_key"
    fact_shipment }o--|| dim_product_importance : "importance_key"
    dim_date {
        int date_key PK
    }
    dim_country {
        int country_key PK
    }
    dim_country_alias {
        int alias_key PK
        int country_key FK
    }
    dim_company {
        int company_key PK
    }
    dim_risk_level {
        int risk_level_key PK
    }
    dim_customer {
        int customer_key PK
    }
    dim_location {
        int location_key PK
    }
    dim_business_type {
        int business_type_key PK
    }
    dim_warehouse {
        int warehouse_key PK
    }
    dim_ship_mode {
        int ship_mode_key PK
    }
    dim_product_importance {
        int importance_key PK
    }
    fact_supplier_risk {
        int supplier_id PK
        int company_key FK
        int country_key FK
        int risk_level_key FK
    }
    fact_esg_score {
        int company_key PK
        int processed_date_key FK
    }
    fact_geopolitical_risk {
        int geo_risk_key PK
        int country_key FK
        int date_key FK
    }
    fact_logistics_orders {
        int order_line_key PK
        int date_key FK
        int customer_key FK
        int location_key FK
        int business_type_key FK
    }
    fact_shipment {
        int shipment_id PK
        int warehouse_key FK
        int ship_mode_key FK
        int importance_key FK
    }
    fact_production_quality {
        int batch_key PK
    }
    ref_global_benchmark {
        string metric PK
    }
```

## Table catalogue

| Table | Type | Rows | Grain | Source |
|---|---|---:|---|---|
| `dim_date` | dimension | 5,479 | one row per calendar day 2011-2025 | generated |
| `dim_country` | dimension | 181 | one row per real country (ISO3) | derived from 3 files |
| `dim_country_alias` | dimension | 306 | one row per raw country label | derived from 3 files |
| `dim_company` | dimension | 722 | one row per listed company (ticker) | financial_stability_index_ESG.csv |
| `dim_risk_level` | dimension | 3 | one row per Risk_Level | final_supplier_risk_data.csv |
| `dim_customer` | dimension | 12 | one row per customer | lead_time_variability.csv |
| `dim_location` | dimension | 17 | one row per US city | lead_time_variability.csv |
| `dim_business_type` | dimension | 3 | one row per mile stage | lead_time_variability.csv |
| `dim_warehouse` | dimension | 5 | one row per warehouse block | On_time_delivery.csv |
| `dim_ship_mode` | dimension | 3 | one row per shipment mode | On_time_delivery.csv |
| `dim_product_importance` | dimension | 3 | one row per importance tier | On_time_delivery.csv |
| `fact_supplier_risk` | fact | 500 | one row per supplier | final_supplier_risk_data.csv |
| `fact_esg_score` | fact | 722 | one row per company (latest ESG snapshot) | financial_stability_index_ESG.csv |
| `fact_geopolitical_risk` | fact | 1,917 | one row per country per year | Geopolitical_risk.csv |
| `fact_logistics_orders` | fact | 126,255 | one row per date x customer x city x business type | lead_time_variability.csv |
| `fact_shipment` | fact | 10,999 | one row per shipment | On_time_delivery.csv |
| `fact_production_quality` | fact | 3,240 | one row per production batch | defect_rate_or_quality_score.csv |
| `ref_global_benchmark` | reference | 6 | one row per metric | global_benchmarks.csv |
| `master_dataset` | master | 500 | one row per supplier | final_supplier_risk_data.csv + country_risk_analysis.csv + global_benchmarks.csv |

## Relationships

| From (many) | To (one) | Cardinality |
|---|---|---|
| `fact_supplier_risk.company_key` | `dim_company.company_key` | many-to-one |
| `fact_supplier_risk.country_key` | `dim_country.country_key` | many-to-one |
| `fact_supplier_risk.risk_level_key` | `dim_risk_level.risk_level_key` | many-to-one |
| `fact_esg_score.company_key` | `dim_company.company_key` | one-to-one |
| `fact_esg_score.processed_date_key` | `dim_date.date_key` | many-to-one |
| `fact_geopolitical_risk.country_key` | `dim_country.country_key` | many-to-one |
| `fact_geopolitical_risk.date_key` | `dim_date.date_key` | many-to-one |
| `dim_country_alias.country_key` | `dim_country.country_key` | many-to-one |
| `fact_logistics_orders.date_key` | `dim_date.date_key` | many-to-one |
| `fact_logistics_orders.customer_key` | `dim_customer.customer_key` | many-to-one |
| `fact_logistics_orders.location_key` | `dim_location.location_key` | many-to-one |
| `fact_logistics_orders.business_type_key` | `dim_business_type.business_type_key` | many-to-one |
| `fact_shipment.warehouse_key` | `dim_warehouse.warehouse_key` | many-to-one |
| `fact_shipment.ship_mode_key` | `dim_ship_mode.ship_mode_key` | many-to-one |
| `fact_shipment.importance_key` | `dim_product_importance.importance_key` | many-to-one |

## Design notes

- **Surrogate integer keys** on all dimensions; natural keys (ticker, ISO3, raw label) retained as attributes.
- **`dim_country_alias`** keeps every raw label (English/German) mapped to one `country_key` - lineage back to the source files.
- **Annual-grain facts** (`fact_geopolitical_risk`) join `dim_date` on the first day of the year (`YYYY0101`).
- **`fact_production_quality`** and **`fact_shipment`** have no date in the source; the delivery star joins only its three descriptive dimensions.
- **`master_dataset`** is a denormalised table (supplier + country risk + benchmarks) for flat analysis; it is not part of the relationship graph.
- **`ref_global_benchmark`** is a disconnected reference table used by benchmark measures.