# Star Schema Validation Report

| Check | Result | Detail |
|---|---|---|
| dim_date: PK 'date_key' unique & not null | PASS | 5,479 rows |
| dim_country: PK 'country_key' unique & not null | PASS | 181 rows |
| dim_country_alias: PK 'alias_key' unique & not null | PASS | 306 rows |
| dim_company: PK 'company_key' unique & not null | PASS | 722 rows |
| dim_risk_level: PK 'risk_level_key' unique & not null | PASS | 3 rows |
| dim_customer: PK 'customer_key' unique & not null | PASS | 12 rows |
| dim_location: PK 'location_key' unique & not null | PASS | 17 rows |
| dim_business_type: PK 'business_type_key' unique & not null | PASS | 3 rows |
| dim_warehouse: PK 'warehouse_key' unique & not null | PASS | 5 rows |
| dim_ship_mode: PK 'ship_mode_key' unique & not null | PASS | 3 rows |
| dim_product_importance: PK 'importance_key' unique & not null | PASS | 3 rows |
| fact_supplier_risk: PK 'supplier_id' unique & not null | PASS | 500 rows |
| fact_esg_score: PK 'company_key' unique & not null | PASS | 722 rows |
| fact_geopolitical_risk: PK 'geo_risk_key' unique & not null | PASS | 1,917 rows |
| fact_logistics_orders: PK 'order_line_key' unique & not null | PASS | 126,255 rows |
| fact_shipment: PK 'shipment_id' unique & not null | PASS | 10,999 rows |
| fact_production_quality: PK 'batch_key' unique & not null | PASS | 3,240 rows |
| ref_global_benchmark: PK 'metric' unique & not null | PASS | 6 rows |
| FK fact_supplier_risk.company_key -> dim_company.company_key | PASS | 0 orphans |
| FK fact_supplier_risk.country_key -> dim_country.country_key | PASS | 0 orphans |
| FK fact_supplier_risk.risk_level_key -> dim_risk_level.risk_level_key | PASS | 0 orphans |
| FK fact_esg_score.company_key -> dim_company.company_key | PASS | 0 orphans |
| FK fact_esg_score.processed_date_key -> dim_date.date_key | PASS | 0 orphans |
| FK fact_geopolitical_risk.country_key -> dim_country.country_key | PASS | 0 orphans |
| FK fact_geopolitical_risk.date_key -> dim_date.date_key | PASS | 0 orphans |
| FK dim_country_alias.country_key -> dim_country.country_key | PASS | 0 orphans |
| FK fact_logistics_orders.date_key -> dim_date.date_key | PASS | 0 orphans |
| FK fact_logistics_orders.customer_key -> dim_customer.customer_key | PASS | 0 orphans |
| FK fact_logistics_orders.location_key -> dim_location.location_key | PASS | 0 orphans |
| FK fact_logistics_orders.business_type_key -> dim_business_type.business_type_key | PASS | 0 orphans |
| FK fact_shipment.warehouse_key -> dim_warehouse.warehouse_key | PASS | 0 orphans |
| FK fact_shipment.ship_mode_key -> dim_ship_mode.ship_mode_key | PASS | 0 orphans |
| FK fact_shipment.importance_key -> dim_product_importance.importance_key | PASS | 0 orphans |
| fact_supplier_risk rows == source rows (500) | PASS |  |
| fact_logistics_orders rows == source | PASS | 126,255 |
| revenue reconciles to source | PASS | 330,736,257.09 |
| shipments rows == source | PASS |  |
| geo rows == source (no rows lost to harmonisation) | PASS | 1,917 |
| fact_esg rows == ESG source | PASS |  |
| master rows == 500 & unique supplier | PASS |  |
| master Country_Avg_Risk reconciles to supplier means (per raw label) | PASS |  |
| benchmarks reconcile to supplier means | PASS |  |
| FSS == ESG total_score via company | PASS |  |
| dim_country has ISO3 for all rows | PASS | 181 countries |

**44/44 checks passed.**

## Table summary

| Table | Type | Rows | Grain |
|---|---|---:|---|
| dim_date | dimension | 5,479 | one row per calendar day 2011-2025 |
| dim_country | dimension | 181 | one row per real country (ISO3) |
| dim_country_alias | dimension | 306 | one row per raw country label |
| dim_company | dimension | 722 | one row per listed company (ticker) |
| dim_risk_level | dimension | 3 | one row per Risk_Level |
| dim_customer | dimension | 12 | one row per customer |
| dim_location | dimension | 17 | one row per US city |
| dim_business_type | dimension | 3 | one row per mile stage |
| dim_warehouse | dimension | 5 | one row per warehouse block |
| dim_ship_mode | dimension | 3 | one row per shipment mode |
| dim_product_importance | dimension | 3 | one row per importance tier |
| fact_supplier_risk | fact | 500 | one row per supplier |
| fact_esg_score | fact | 722 | one row per company (latest ESG snapshot) |
| fact_geopolitical_risk | fact | 1,917 | one row per country per year |
| fact_logistics_orders | fact | 126,255 | one row per date x customer x city x business type |
| fact_shipment | fact | 10,999 | one row per shipment |
| fact_production_quality | fact | 3,240 | one row per production batch |
| ref_global_benchmark | reference | 6 | one row per metric |
| master_dataset | master | 500 | one row per supplier |