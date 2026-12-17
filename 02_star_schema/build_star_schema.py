"""
Build the galaxy/star schema + master dataset.
    python build_star_schema.py [input_dir]
Outputs (relative to this folder):
    data/dim_*.csv, data/fact_*.csv, data/ref_global_benchmark.csv
    master_dataset.csv, master_dataset.xlsx (data + dictionary)
    schema.json          <- single source of truth for Power BI spec, Tableau .twb and the metadata API
    validation_report.md
"""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd
from country_harmonization import build_country_lookup

IN = Path(sys.argv[1] if len(sys.argv) > 1 else "/mnt/user-data/uploads")
OUT = Path(__file__).parent
DATA = OUT / "data"; DATA.mkdir(exist_ok=True)

# ------------------------------------------------------------------ load
sup = pd.read_csv(IN / "final_supplier_risk_data.csv")
esg = pd.read_csv(IN / "financial_stability_index_ESG.csv")
geo = pd.read_csv(IN / "Geopolitical_risk.csv"); geo.columns = [c.strip() for c in geo.columns]
cr = pd.read_csv(IN / "country_risk_analysis.csv")
gb = pd.read_csv(IN / "global_benchmarks.csv").rename(columns={"Unnamed: 0": "Metric"})
otd = pd.read_csv(IN / "On_time_delivery.csv")
dq = pd.read_csv(IN / "defect_rate_or_quality_score.csv")
lt = pd.read_csv(IN / "lead_time_variability.csv", parse_dates=["WorkDate"])

T = {}          # table name -> DataFrame
META = {}       # table name -> dict(type, grain, source, pk, description)

def register(name, df, ttype, grain, source, pk, desc):
    T[name] = df.reset_index(drop=True)
    META[name] = dict(type=ttype, grain=grain, source=source, pk=pk, description=desc)

# ------------------------------------------------------------------ dim_date
dates = pd.date_range("2011-01-01", "2025-12-31", freq="D")
dim_date = pd.DataFrame({
    "date_key": dates.strftime("%Y%m%d").astype(int), "full_date": dates.date,
    "year": dates.year, "quarter": dates.quarter, "quarter_label": "Q" + dates.quarter.astype(str),
    "month": dates.month, "month_name": dates.strftime("%B"), "year_month": dates.strftime("%Y-%m"),
    "week_of_year": dates.isocalendar().week.values, "day_of_month": dates.day,
    "day_of_week": dates.dayofweek + 1, "day_name": dates.strftime("%A"),
    "is_weekend": (dates.dayofweek >= 5).astype(int)})
register("dim_date", dim_date, "dimension", "one row per calendar day 2011-2025", "generated", "date_key",
         "Conformed calendar. Annual-grain facts use date_key = YYYY0101.")

# ------------------------------------------------------------------ country + alias
raw = pd.concat([geo.Region, cr.Country, sup.Country]).unique()
lk = build_country_lookup(raw)
dim_country = (lk.drop_duplicates("country_name")[["country_name", "iso3", "continent"]]
               .sort_values("country_name").reset_index(drop=True))
dim_country.insert(0, "country_key", np.arange(1, len(dim_country) + 1))
ck = dim_country.set_index("country_name").country_key
alias = lk.copy()
alias["country_key"] = alias.country_name.map(ck)
alias["in_supplier_file"] = alias.raw_name.isin(sup.Country).astype(int)
alias["in_country_risk_file"] = alias.raw_name.isin(cr.Country).astype(int)
alias["in_geopolitical_file"] = alias.raw_name.isin(geo.Region).astype(int)
alias.insert(0, "alias_key", np.arange(1, len(alias) + 1))
alias = alias[["alias_key", "raw_name", "country_key", "alias_is_non_english",
               "in_supplier_file", "in_country_risk_file", "in_geopolitical_file"]]
alias["alias_is_non_english"] = alias.alias_is_non_english.astype(int)
register("dim_country", dim_country, "dimension", "one row per real country (ISO3)", "derived from 3 files",
         "country_key", "Canonical English country name, ISO3 and continent.")
register("dim_country_alias", alias, "dimension", "one row per raw country label", "derived from 3 files",
         "alias_key", "Bridge from raw (English/German) labels to the canonical country.")
raw2ck = alias.set_index("raw_name").country_key

# ------------------------------------------------------------------ company (ESG superset)
dc = esg.rename(columns={"name": "company_name", "logo": "logo_url", "weburl": "web_url"})
dim_company = dc[["ticker", "company_name", "exchange", "currency", "industry", "web_url", "logo_url", "cik"]].copy()
dim_company["industry"] = dim_company.industry.fillna("Unknown")
dim_company["is_supplier"] = dim_company.ticker.isin(sup.Ticker).astype(int)
dim_company = dim_company.merge(sup[["Ticker", "Supplier_ID"]].rename(columns={"Ticker": "ticker", "Supplier_ID": "supplier_id"}),
                                on="ticker", how="left")
dim_company.insert(0, "company_key", np.arange(1, len(dim_company) + 1))
register("dim_company", dim_company, "dimension", "one row per listed company (ticker)", "financial_stability_index_ESG.csv",
         "company_key", "722 companies from the ESG universe; 500 are suppliers (is_supplier=1).")
tick2ck = dim_company.set_index("ticker").company_key

# ------------------------------------------------------------------ risk level
dim_risk = pd.DataFrame({"risk_level": ["Low", "Medium", "High"], "sort_order": [1, 2, 3]})
mm = sup.groupby("Risk_Level").Risk_Score.agg(["min", "max"])
dim_risk["observed_min_score"] = dim_risk.risk_level.map(mm["min"]).round(6)
dim_risk["observed_max_score"] = dim_risk.risk_level.map(mm["max"]).round(6)
dim_risk.insert(0, "risk_level_key", [1, 2, 3])
register("dim_risk_level", dim_risk, "dimension", "one row per Risk_Level", "final_supplier_risk_data.csv",
         "risk_level_key", "Low <0.40, Medium 0.40-0.70, High >=0.70 (observed bounds shown). NB Is_High_Risk uses a 0.60 cut.")
rl = dim_risk.set_index("risk_level").risk_level_key

# ------------------------------------------------------------------ logistics dims
def simple_dim(values, name, key, col, extra=None, desc=""):
    d = pd.DataFrame({col: sorted(values)})
    if extra is not None:
        d = d.merge(extra, on=col, how="left")
    d.insert(0, key, np.arange(1, len(d) + 1))
    return d

dim_customer = simple_dim(lt.Customer.unique(), "dim_customer", "customer_key", "customer_name")
CAT = {"Amazon": "E-commerce", "Shein": "E-commerce", "Walmart": "Mass retail", "Target": "Mass retail",
       "Costco": "Mass retail", "Home Depot": "Home improvement", "Lowes": "Home improvement",
       "T.J. Maxx": "Off-price retail", "Home Goods": "Off-price retail",
       "Chick-Fil-A": "Restaurant", "Chipotle": "Restaurant", "Starbucks": "Restaurant"}
dim_customer["customer_segment"] = dim_customer.customer_name.map(CAT).fillna("Other")
CITY = {  # city: (state, lat, lon)  - approximate city-centre coordinates for map visuals
    "Atlanta": ("GA", 33.749, -84.388), "Birmingham": ("AL", 33.521, -86.802), "Chicago": ("IL", 41.878, -87.630),
    "Dallas": ("TX", 32.777, -96.797), "Detroit": ("MI", 42.331, -83.046), "Houston": ("TX", 29.760, -95.370),
    "Los Angeles": ("CA", 34.052, -118.244), "Miami": ("FL", 25.762, -80.192), "Milwaukee": ("WI", 43.039, -87.907),
    "Minneapolis": ("MN", 44.978, -93.265), "Nashville": ("TN", 36.163, -86.781), "New York": ("NY", 40.713, -74.006),
    "Sacramento": ("CA", 38.582, -121.494), "San Diego": ("CA", 32.716, -117.161),
    "San Francisco": ("CA", 37.775, -122.419), "Seattle": ("WA", 47.606, -122.332), "Tampa Bay": ("FL", 27.951, -82.458)}
dim_location = simple_dim(lt.Location.unique(), "dim_location", "location_key", "city")
dim_location["state"] = dim_location.city.map(lambda c: CITY[c][0])
dim_location["latitude"] = dim_location.city.map(lambda c: CITY[c][1])
dim_location["longitude"] = dim_location.city.map(lambda c: CITY[c][2])
dim_location["country"] = "United States"
bt_order = {"First Mile": 1, "Middle Mile": 2, "Final Mile": 3}
dim_bt = pd.DataFrame({"business_type": list(bt_order), "sort_order": list(bt_order.values())})
dim_bt.insert(0, "business_type_key", [1, 2, 3])
dim_wh = simple_dim(otd.Warehouse_block.unique(), "dim_warehouse", "warehouse_key", "warehouse_block")
dim_mode = simple_dim(otd.Mode_of_Shipment.unique(), "dim_ship_mode", "ship_mode_key", "ship_mode")
imp_order = {"low": 1, "medium": 2, "high": 3}
dim_imp = pd.DataFrame({"product_importance": list(imp_order), "sort_order": list(imp_order.values())})
dim_imp.insert(0, "importance_key", [1, 2, 3])

register("dim_customer", dim_customer, "dimension", "one row per customer", "lead_time_variability.csv", "customer_key", "12 retail/food customers with a derived segment.")
register("dim_location", dim_location, "dimension", "one row per US city", "lead_time_variability.csv", "location_key", "17 US cities; state and approximate lat/lon added for maps.")
register("dim_business_type", dim_bt, "dimension", "one row per mile stage", "lead_time_variability.csv", "business_type_key", "First / Middle / Final mile.")
register("dim_warehouse", dim_wh, "dimension", "one row per warehouse block", "On_time_delivery.csv", "warehouse_key", "Warehouse blocks A-F.")
register("dim_ship_mode", dim_mode, "dimension", "one row per shipment mode", "On_time_delivery.csv", "ship_mode_key", "Flight / Road / Ship.")
register("dim_product_importance", dim_imp, "dimension", "one row per importance tier", "On_time_delivery.csv", "importance_key", "Low / Medium / High.")

# ------------------------------------------------------------------ facts
# supplier risk
s = sup.copy()
w21 = geo[geo.Year == 2021].set_index("Region").WRI
s["_has21"] = s.Country.map(w21).notna()
fact_sup = pd.DataFrame({
    "supplier_id": s.Supplier_ID,
    "company_key": s.Ticker.map(tick2ck),
    "country_key": s.Country.map(raw2ck),
    "risk_level_key": s.Risk_Level.map(rl),
    "raw_country_label": s.Country,
    "financial_stability_score": s.Financial_Stability_Score,
    "on_time_rate": s.OnTime_Rate, "defect_rate": s.Defect_Rate,
    "lead_time_variability": s.LeadTime_Variability,
    "geopolitical_risk_index": s.Geopolitical_Risk_Index,
    "risk_score": s.Risk_Score, "is_high_risk": s.Is_High_Risk,
    "geo_index_is_default": ((~s._has21) & (s.Geopolitical_Risk_Index == 5.86)).astype(int)})
register("fact_supplier_risk", fact_sup, "fact", "one row per supplier", "final_supplier_risk_data.csv", "supplier_id",
         "Supplier-level KPIs and composite risk score.")

# esg
e = esg.copy(); e["d"] = pd.to_datetime(e.last_processing_date, format="%d-%m-%Y")
fact_esg = pd.DataFrame({
    "company_key": e.ticker.map(tick2ck), "processed_date_key": e.d.dt.strftime("%Y%m%d").astype(int),
    "environment_score": e.environment_score, "social_score": e.social_score, "governance_score": e.governance_score,
    "total_score": e.total_score, "environment_grade": e.environment_grade, "environment_level": e.environment_level,
    "social_grade": e.social_grade, "social_level": e.social_level, "governance_grade": e.governance_grade,
    "governance_level": e.governance_level, "total_grade": e.total_grade, "total_level": e.total_level})
register("fact_esg_score", fact_esg, "fact", "one row per company (latest ESG snapshot)", "financial_stability_index_ESG.csv",
         "company_key", "ESG pillar scores/grades; total_score == supplier Financial_Stability_Score.")

# geopolitical
g = geo.copy(); g["country_key"] = g.Region.map(raw2ck)
assert not g.duplicated(["country_key", "Year"]).any(), "duplicate country-year after harmonisation"
fact_geo = pd.DataFrame({
    "country_key": g.country_key, "date_key": g.Year * 10000 + 101,
    "world_risk_index": g.WRI, "exposure": g.Exposure, "vulnerability": g.Vulnerability,
    "susceptibility": g.Susceptibility, "lack_of_coping_capabilities": g["Lack of Coping Capabilities"],
    "lack_of_adaptive_capacities": g["Lack of Adaptive Capacities"],
    "wri_category": g["WRI Category"], "exposure_category": g["Exposure Category"],
    "vulnerability_category": g["Vulnerability Category"], "susceptibility_category": g["Susceptibility Category"],
    "raw_region_label": g.Region})
fact_geo.insert(0, "geo_risk_key", np.arange(1, len(fact_geo) + 1))
register("fact_geopolitical_risk", fact_geo, "fact", "one row per country per year", "Geopolitical_risk.csv", "geo_risk_key",
         "World Risk Index components, harmonised to canonical countries. Annual grain: date_key = YYYY0101.")

# logistics orders
L = lt.copy()
fact_lt = pd.DataFrame({
    "date_key": L.WorkDate.dt.strftime("%Y%m%d").astype(int),
    "customer_key": L.Customer.map(dim_customer.set_index("customer_name").customer_key),
    "location_key": L.Location.map(dim_location.set_index("city").location_key),
    "business_type_key": L.BusinessType.map(dim_bt.set_index("business_type").business_type_key),
    "order_count": L.OrderCount, "number_of_pieces": L.NumberOfPieces, "total_revenue": L.TotalRevenue})
fact_lt.insert(0, "order_line_key", np.arange(1, len(fact_lt) + 1))
register("fact_logistics_orders", fact_lt, "fact", "one row per date x customer x city x business type",
         "lead_time_variability.csv", "order_line_key", "Daily order volume, pieces and revenue.")

# shipments
fact_ship = pd.DataFrame({
    "shipment_id": otd.ID,
    "warehouse_key": otd.Warehouse_block.map(dim_wh.set_index("warehouse_block").warehouse_key),
    "ship_mode_key": otd.Mode_of_Shipment.map(dim_mode.set_index("ship_mode").ship_mode_key),
    "importance_key": otd.Product_importance.map(dim_imp.set_index("product_importance").importance_key),
    "customer_gender": otd.Gender, "customer_care_calls": otd.Customer_care_calls,
    "customer_rating": otd.Customer_rating, "cost_of_product": otd.Cost_of_the_Product,
    "prior_purchases": otd.Prior_purchases, "discount_offered": otd.Discount_offered,
    "weight_gms": otd.Weight_in_gms, "reached_on_time_flag": otd["Reached.on.Time_Y.N"]})
register("fact_shipment", fact_ship, "fact", "one row per shipment", "On_time_delivery.csv", "shipment_id",
         "Shipment attributes + raw reached_on_time_flag (meaning of 1 to be confirmed, see EDA).")

# production quality
q = dq.copy()
snake = {c: "".join("_" + ch.lower() if ch.isupper() else ch for ch in c).lstrip("_") for c in q.columns}
q = q.rename(columns=snake)
q["quality_band"] = pd.cut(dq.QualityScore, [0, 70, 85, 101], labels=["Low (<70)", "Medium (70-85)", "High (>=85)"],
                           right=False).astype(str)
q.insert(0, "batch_key", np.arange(1, len(q) + 1))
register("fact_production_quality", q, "fact", "one row per production batch", "defect_rate_or_quality_score.csv", "batch_key",
         "Production KPIs. No identifiers or dates in source, so this star has no dimensions.")

# reference benchmark
direction = {"OnTime_Rate": "higher", "Defect_Rate": "lower", "Financial_Stability_Score": "higher",
             "Geopolitical_Risk_Index": "lower", "LeadTime_Variability": "lower", "Risk_Score": "lower"}
ref = gb.rename(columns={"Metric": "metric", "Benchmark_Average": "benchmark_value"})
ref["better_direction"] = ref.metric.map(direction)
register("ref_global_benchmark", ref, "reference", "one row per metric", "global_benchmarks.csv", "metric",
         "Disconnected reference table for benchmark lines / variance measures.")

# ------------------------------------------------------------------ MASTER DATASET
bench = gb.set_index("Metric").Benchmark_Average
m = sup.copy()
m = m.merge(cr.rename(columns={"Rank": "Country_Rank"}), on="Country", how="left", validate="m:1")
m["Country_Risk_Status"] = m.Risk_Status.str.replace(r"[^A-Za-z ]", "", regex=True).str.strip().str.title()
m = m.drop(columns="Risk_Status")
m["Country_Canonical"] = m.Country.map(alias.set_index("raw_name").country_key).map(dim_country.set_index("country_key").country_name)
m["ISO3"] = m.Country_Canonical.map(dim_country.set_index("country_name").iso3)
m["Continent"] = m.Country_Canonical.map(dim_country.set_index("country_name").continent)
for k in bench.index:
    m[f"Benchmark_{k}"] = bench[k]
    m[f"Var_{k}"] = (m[k] - bench[k]).round(6)
    better = m[k] > bench[k] if direction[k] == "higher" else m[k] < bench[k]
    m[f"Beats_Benchmark_{k}"] = better.astype(int)
m["Benchmarks_Beaten_Count"] = m[[f"Beats_Benchmark_{k}" for k in bench.index]].sum(axis=1)
w21c = geo.assign(ck=geo.Region.map(raw2ck))[geo.Year == 2021].groupby("ck").WRI.first()
m["Geo_WRI_2021_Harmonised"] = m.Country.map(raw2ck).map(w21c)
m["Geo_Index_Is_Default"] = fact_sup.geo_index_is_default.values
first = ["Supplier_ID", "Supplier_Name", "Ticker", "Country", "Country_Canonical", "ISO3", "Continent",
         "Financial_Stability_Score", "OnTime_Rate", "Defect_Rate", "LeadTime_Variability",
         "Geopolitical_Risk_Index", "Risk_Score", "Risk_Level", "Is_High_Risk",
         "Country_Rank", "Country_Avg_Risk", "Country_Risk_Status"]
rest = [c for c in m.columns if c not in first]
master = m[first + rest]
assert len(master) == 500 and master.Supplier_ID.is_unique and master.Country_Avg_Risk.notna().all()

# ------------------------------------------------------------------ write data
for name, df in T.items():
    df.to_csv(DATA / f"{name}.csv", index=False)
master.to_csv(OUT / "master_dataset.csv", index=False)

DICT = {
    "Supplier_ID..Is_High_Risk": "From final_supplier_risk_data.csv (unchanged).",
    "Country": "Raw country label as supplied (mix of English and German).",
    "Country_Canonical / ISO3 / Continent": "Harmonised country from dim_country (added).",
    "Country_Rank / Country_Avg_Risk": "From country_risk_analysis.csv (joined on raw Country; 100% match).",
    "Country_Risk_Status": "country_risk_analysis.Risk_Status with emoji removed: Above Average / Below Average.",
    "Benchmark_<metric>": "global_benchmarks.csv value for the metric, repeated on every row.",
    "Var_<metric>": "Supplier value minus benchmark.",
    "Beats_Benchmark_<metric>": "1 if the supplier is better than benchmark (higher is better for OnTime_Rate and Financial_Stability_Score; lower is better for the rest).",
    "Benchmarks_Beaten_Count": "Sum of the six Beats_Benchmark flags (0-6).",
    "Geo_Index_Is_Default": "1 when the supplier's country label has no 2021 WRI row and the index is the constant 5.86.",
    "Geo_WRI_2021_Harmonised": "2021 World Risk Index found via the canonical country (added from Geopolitical_risk.csv).",
}
with pd.ExcelWriter(OUT / "master_dataset.xlsx", engine="openpyxl") as xw:
    master.to_excel(xw, sheet_name="master_dataset", index=False)
    pd.DataFrame({"column(s)": DICT.keys(), "definition": DICT.values()}).to_excel(xw, sheet_name="data_dictionary", index=False)
    for ws in xw.book.worksheets:
        ws.freeze_panes = "A2"
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(40, max(10, len(str(col[0].value)) + 2))

# ------------------------------------------------------------------ relationships + schema.json
REL = [  # (from_table, from_col, to_table, to_col, cardinality)
    ("fact_supplier_risk", "company_key", "dim_company", "company_key", "many-to-one"),
    ("fact_supplier_risk", "country_key", "dim_country", "country_key", "many-to-one"),
    ("fact_supplier_risk", "risk_level_key", "dim_risk_level", "risk_level_key", "many-to-one"),
    ("fact_esg_score", "company_key", "dim_company", "company_key", "one-to-one"),
    ("fact_esg_score", "processed_date_key", "dim_date", "date_key", "many-to-one"),
    ("fact_geopolitical_risk", "country_key", "dim_country", "country_key", "many-to-one"),
    ("fact_geopolitical_risk", "date_key", "dim_date", "date_key", "many-to-one"),
    ("dim_country_alias", "country_key", "dim_country", "country_key", "many-to-one"),
    ("fact_logistics_orders", "date_key", "dim_date", "date_key", "many-to-one"),
    ("fact_logistics_orders", "customer_key", "dim_customer", "customer_key", "many-to-one"),
    ("fact_logistics_orders", "location_key", "dim_location", "location_key", "many-to-one"),
    ("fact_logistics_orders", "business_type_key", "dim_business_type", "business_type_key", "many-to-one"),
    ("fact_shipment", "warehouse_key", "dim_warehouse", "warehouse_key", "many-to-one"),
    ("fact_shipment", "ship_mode_key", "dim_ship_mode", "ship_mode_key", "many-to-one"),
    ("fact_shipment", "importance_key", "dim_product_importance", "importance_key", "many-to-one"),
]
schema = {"project": "Supplier Risk Analytics", "generated_by": "build_star_schema.py",
          "tables": [], "relationships": []}
for name, df in T.items():
    mt = META[name]
    schema["tables"].append({
        "name": name, "type": mt["type"], "grain": mt["grain"], "source_file": mt["source"],
        "primary_key": mt["pk"], "description": mt["description"], "row_count": int(len(df)),
        "file": f"data/{name}.csv",
        "columns": [{"name": c, "dtype": str(df[c].dtype), "nullable": bool(df[c].isna().any()),
                     "distinct": int(df[c].nunique()),
                     "role": ("primary_key" if c == mt["pk"] else
                              "foreign_key" if any(r[0] == name and r[1] == c for r in REL) else
                              "measure" if pd.api.types.is_numeric_dtype(df[c]) and mt["type"] == "fact" else "attribute")}
                    for c in df.columns]})
schema["tables"].append({
    "name": "master_dataset", "type": "master", "grain": "one row per supplier",
    "source_file": "final_supplier_risk_data.csv + country_risk_analysis.csv + global_benchmarks.csv",
    "primary_key": "Supplier_ID", "description": "Denormalised analytical table (supplier + country risk + benchmarks).",
    "row_count": int(len(master)), "file": "master_dataset.csv",
    "columns": [{"name": c, "dtype": str(master[c].dtype), "nullable": bool(master[c].isna().any()),
                 "distinct": int(master[c].nunique()), "role": "attribute"} for c in master.columns]})
for a, b, c, d, card in REL:
    schema["relationships"].append({"from_table": a, "from_column": b, "to_table": c, "to_column": d, "cardinality": card})
json.dump(schema, open(OUT / "schema.json", "w"), indent=2, default=str)

# ------------------------------------------------------------------ validation
V = []
def check(name, ok, detail=""):
    V.append((name, "PASS" if ok else "FAIL", detail)); 
    if not ok: print("FAIL:", name, detail)

for name, df in T.items():
    pk = META[name]["pk"]
    check(f"{name}: PK '{pk}' unique & not null", df[pk].is_unique and df[pk].notna().all(), f"{len(df):,} rows")
for a, b, c, d, _ in REL:
    miss = (~T[a][b].isin(T[c][d])).sum()
    check(f"FK {a}.{b} -> {c}.{d}", miss == 0, f"{miss} orphans")
check("fact_supplier_risk rows == source rows (500)", len(fact_sup) == len(sup))
check("fact_logistics_orders rows == source", len(fact_lt) == len(lt), f"{len(lt):,}")
check("revenue reconciles to source", abs(fact_lt.total_revenue.sum() - lt.TotalRevenue.sum()) < 0.01,
      f"{fact_lt.total_revenue.sum():,.2f}")
check("shipments rows == source", len(fact_ship) == len(otd))
check("geo rows == source (no rows lost to harmonisation)", len(fact_geo) == len(geo), f"{len(geo):,}")
check("fact_esg rows == ESG source", len(fact_esg) == len(esg))
check("master rows == 500 & unique supplier", len(master) == 500 and master.Supplier_ID.is_unique)
check("master Country_Avg_Risk reconciles to supplier means (per raw label)",
      (master.groupby("Country").Risk_Score.mean() - master.groupby("Country").Country_Avg_Risk.first()).abs().max() < 1e-6)
check("benchmarks reconcile to supplier means",
      all(abs(sup[k].mean() - bench[k]) < 1e-6 for k in bench.index))
check("FSS == ESG total_score via company", (fact_sup.merge(fact_esg, on="company_key")
      .eval("financial_stability_score == total_score")).all())
check("dim_country has ISO3 for all rows", dim_country.iso3.notna().all(), f"{len(dim_country)} countries")

rep = ["# Star Schema Validation Report\n", "| Check | Result | Detail |", "|---|---|---|"]
rep += [f"| {n} | {r} | {d} |" for n, r, d in V]
rep += ["", f"**{sum(r=='PASS' for _,r,_ in V)}/{len(V)} checks passed.**", "",
        "## Table summary", "", "| Table | Type | Rows | Grain |", "|---|---|---:|---|"]
rep += [f"| {t['name']} | {t['type']} | {t['row_count']:,} | {t['grain']} |" for t in schema["tables"]]
(OUT / "validation_report.md").write_text("\n".join(rep), encoding="utf-8")
print(f"{sum(r=='PASS' for _,r,_ in V)}/{len(V)} checks passed; tables: {len(T)}; master shape {master.shape}")
