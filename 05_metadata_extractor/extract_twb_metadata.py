"""
Extract metadata from a Tableau workbook (.twb XML, or a .twbx package that contains one).

    python extract_twb_metadata.py ../04_tableau/Supplier_Risk_Data_Map.twb -o metadata.json

Output structure (JSON):
    workbook      : version / build / platform / counts
    data_sources  : connections, tables (with columns), relationships/joins, calculated fields, parameters
    worksheets    : data sources used, fields (with aggregation), shelves, mark type, filters
    dashboards    : size, zones (worksheet / text / other), worksheets placed
    lineage       : worksheet -> data source -> tables -> source files (flattened, easy to chart)
Handles: relationship-model data sources (object-graph), legacy joins (<relation type='join'>),
custom SQL (<relation type='text'>), named connections, parameters, calculated fields.
"""
import argparse, json, re, sys, zipfile
from pathlib import Path
from lxml import etree


# Hardened parser: no entity expansion / DTD loading / network access (XXE & billion-laughs safe)
PARSER = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False)
MAX_TWB_BYTES = 200 * 1024 * 1024   # refuse to inflate a packaged workbook beyond this


def load_root(path: Path):
    if path.suffix.lower() == ".twbx":
        with zipfile.ZipFile(path) as z:
            name = next((n for n in z.namelist() if n.lower().endswith(".twb")), None)
            if not name:
                raise ValueError("no .twb found inside .twbx")
            if z.getinfo(name).file_size > MAX_TWB_BYTES:
                raise ValueError("embedded .twb is too large")
            data = z.read(name)
            extras = [n for n in z.namelist() if not n.lower().endswith(".twb")]
        return etree.fromstring(data, PARSER), extras
    return etree.parse(str(path), PARSER).getroot(), []


def clean(name):
    """'[Sales]' -> 'Sales'"""
    return re.sub(r"^\[|\]$", "", name or "")


def ref(name):
    """'[Orders].[CustID]' -> 'Orders.CustID'"""
    return (name or "").replace("].[", ".").strip("[]")


def conn_info(c):
    keep = ["class", "directory", "filename", "server", "dbname", "schema", "port", "username", "authentication", "channel"]
    d = {k: c.get(k) for k in keep if c.get(k) not in (None, "")}
    return d


def extract_datasource(ds):
    caption = ds.get("caption") or ds.get("name")
    out = {"name": ds.get("name"), "caption": caption, "version": ds.get("version"),
           "has_connection": ds.get("hasconnection", "true") != "false",
           "connections": [], "tables": [], "joins": [], "relationships": [],
           "calculated_fields": [], "parameters": [], "column_overrides": 0}
    conn = ds.find("connection")
    named = {}
    if conn is not None:
        out["connection_class"] = conn.get("class")
        for nc in conn.findall("named-connections/named-connection"):
            inner = nc.find("connection")
            info = conn_info(inner) if inner is not None else {}
            info["name"] = nc.get("name"); info["caption"] = nc.get("caption")
            named[nc.get("name")] = info
            out["connections"].append(info)
        if not named:                     # simple (non-federated) connection
            info = conn_info(conn); info["name"] = None
            out["connections"].append(info)

        # ---- tables / joins (skip the copies stored inside object-graph)
        md_cols = {}
        for rec in conn.findall("metadata-records/metadata-record[@class='column']"):
            parent = clean(rec.findtext("parent-name"))
            md_cols.setdefault(parent, []).append({
                "name": clean(rec.findtext("local-name")), "remote_name": rec.findtext("remote-name"),
                "datatype": rec.findtext("local-type"), "aggregation": rec.findtext("aggregation"),
                "ordinal": int(rec.findtext("ordinal") or 0), "nullable": rec.findtext("contains-null") == "true"})
        for rel in conn.iter("relation"):
            t = rel.get("type")
            if t == "collection":
                continue
            if t == "join":
                clauses = []
                for ex in rel.findall("clause/expression/expression"):
                    clauses.append(ref(ex.get("op")))
                out["joins"].append({"join_type": rel.get("join"), "columns": clauses})
                continue
            if t not in ("table", "text"):
                continue
            tname = rel.get("name")
            cols = [{"name": c.get("name"), "datatype": c.get("datatype"), "ordinal": int(c.get("ordinal", 0))}
                    for c in rel.findall("columns/column")]
            if not cols:
                cols = sorted(md_cols.get(tname, []), key=lambda c: c["ordinal"])
            cinfo = named.get(rel.get("connection"), {})
            out["tables"].append({
                "name": tname, "physical_table": clean(rel.get("table")), "type": t,
                "connection": rel.get("connection"), "source_file": cinfo.get("filename"),
                "directory": cinfo.get("directory"), "connection_class": cinfo.get("class"),
                "custom_sql": (rel.text or "").strip() if t == "text" else None,
                "column_count": len(cols), "columns": cols})

    # ---- relationships (object model)
    og = ds.find("object-graph")
    if og is not None:
        # Match relationship ends to tables by the object's underlying relation name (stable), not its display caption,
        # which the author can rename in Tableau.
        obj, cap = {}, {}
        for o in og.findall("objects/object"):
            inner = o.find("properties/relation")
            obj[o.get("id")] = (inner.get("name") if inner is not None and inner.get("name") else o.get("caption"))
            cap[o.get("id")] = o.get("caption")
        def field(op):
            """'[country_key (dim_country.csv)]' -> 'country_key' (Tableau adds '(table)' to disambiguate duplicates)"""
            return re.sub(r"\s\([^)]*\)$", "", clean(op))

        for r in og.findall("relationships/relationship"):
            outer = r.find("expression")
            ex = r.findall("expression/expression")
            fe, se = r.find("first-end-point"), r.find("second-end-point")
            # Column names live in the expression; end-points only carry the object-id (older files also had 'name').
            lcol = field(ex[0].get("op")) if len(ex) > 0 else fe.get("name")
            rcol = field(ex[1].get("op")) if len(ex) > 1 else se.get("name")
            out["relationships"].append({
                "left_table": obj.get(fe.get("object-id")), "left_column": lcol,
                "right_table": obj.get(se.get("object-id")), "right_column": rcol,
                "left_caption": cap.get(fe.get("object-id")), "right_caption": cap.get(se.get("object-id")),
                "operator": outer.get("op") if outer is not None else "="})

    # ---- fields: calculated + parameters
    for col in ds.findall("column"):
        calc = col.find("calculation")
        if col.get("param-domain-type"):
            rng = col.find("range")
            out["parameters"].append({
                "name": clean(col.get("name")), "caption": col.get("caption"), "datatype": col.get("datatype"),
                "domain": col.get("param-domain-type"), "current_value": col.get("value"),
                "range": dict(rng.attrib) if rng is not None else None,
                "members": [m.get("value") for m in col.findall("members/member")]})
        elif calc is not None:
            out["calculated_fields"].append({
                "name": clean(col.get("name")), "caption": col.get("caption"), "datatype": col.get("datatype"),
                "role": col.get("role"), "type": col.get("type"), "formula": calc.get("formula")})
        else:
            out["column_overrides"] += 1
    out["table_count"] = len(out["tables"])
    out["column_count"] = sum(t["column_count"] for t in out["tables"])
    return out


def extract_worksheet(ws, ds_by_name):
    view = ws.find("table/view")
    used = []
    if view is not None:
        for d in view.findall("datasources/datasource"):
            used.append(d.get("caption") or ds_by_name.get(d.get("name"), d.get("name")))
    fields = []
    if view is not None:
        for dep in view.findall("datasource-dependencies"):
            dname = ds_by_name.get(dep.get("datasource"), dep.get("datasource"))
            inst = {clean(i.get("column")): i for i in dep.findall("column-instance")}
            for c in dep.findall("column"):
                cn = clean(c.get("name")); i = inst.get(cn)
                calc = c.find("calculation")
                fields.append({"datasource": dname, "field": c.get("caption") or cn, "datatype": c.get("datatype"),
                               "role": c.get("role"), "aggregation": i.get("derivation") if i is not None else None,
                               "calculated": calc is not None, "formula": calc.get("formula") if calc is not None else None})
    filters = [{"column": clean(f.get("column").split(".")[-1]), "class": f.get("class")}
               for f in (view.findall("filter") if view is not None else []) if f.get("column")]
    mark = ws.find("table/panes/pane/mark")
    return {"name": ws.get("name"), "data_sources": sorted(set(used)), "fields": fields,
            "rows": (ws.findtext("table/rows") or "").strip() or None,
            "columns": (ws.findtext("table/cols") or "").strip() or None,
            "mark_type": mark.get("class") if mark is not None else None, "filters": filters}


def zone_text(z):
    return "".join(r.text or "" for r in z.iter("run")).replace("Æ", "").strip()


def extract_dashboard(db):
    sz = db.find("size")
    zs, sheets = [], []
    # Only the main layout: Tableau repeats the zones inside <devicelayouts> (phone/tablet layouts).
    for z in db.findall("zones//zone"):
        t = z.get("type-v2") or ("worksheet" if z.get("name") else "other")
        if t in ("layout-basic", "layout-flow"):
            continue
        entry = {"id": z.get("id"), "type": t if z.get("name") is None else "worksheet",
                 "name": z.get("name"), "x": z.get("x"), "y": z.get("y"), "w": z.get("w"), "h": z.get("h")}
        if t == "text":
            entry["text"] = zone_text(z)
        if z.get("name") and t != "text":
            sheets.append(z.get("name"))
        zs.append(entry)
    return {"name": db.get("name"),
            "size": dict(sz.attrib) if sz is not None else None,
            "worksheets": sorted(set(sheets)), "zone_count": len(zs), "zones": zs,
            "device_layouts": [d.get("name") or d.get("device-type") for d in db.findall("devicelayouts/devicelayout")]}


def extract(path):
    path = Path(path)
    root, extras = load_root(path)
    ds_nodes = root.findall("datasources/datasource")
    ds_by_name = {d.get("name"): (d.get("caption") or d.get("name")) for d in ds_nodes}
    data_sources = [extract_datasource(d) for d in ds_nodes]
    real_ds = [d for d in data_sources if d["has_connection"]]
    worksheets = [extract_worksheet(w, ds_by_name) for w in root.findall("worksheets/worksheet")]
    dashboards = [extract_dashboard(d) for d in root.findall("dashboards/dashboard")]

    by_cap = {d["caption"]: d for d in data_sources}
    lineage = []
    for w in worksheets:
        for dsn in w["data_sources"]:
            d = by_cap.get(dsn)
            if not d:
                continue
            lineage.append({"worksheet": w["name"], "data_source": dsn,
                            "tables": [t["name"] for t in d["tables"]],
                            "source_files": sorted({t["source_file"] for t in d["tables"] if t["source_file"]}),
                            "dashboards": [db["name"] for db in dashboards if w["name"] in db["worksheets"]]})
    params = [dict(p, data_source=d["caption"]) for d in data_sources for p in d["parameters"]]
    calcs = [dict(c, data_source=d["caption"]) for d in data_sources for c in d["calculated_fields"]]
    return {
        "workbook": {
            "file": path.name, "format_version": root.get("version"), "original_version": root.get("original-version"),
            "source_build": root.get("source-build"), "platform": root.get("source-platform"),
            "packaged_files": extras,
            "counts": {"data_sources": len(real_ds), "tables": sum(d["table_count"] for d in real_ds),
                       "columns": sum(d["column_count"] for d in real_ds),
                       "relationships": sum(len(d["relationships"]) for d in real_ds),
                       "calculated_fields": len(calcs), "parameters": len(params),
                       "worksheets": len(worksheets), "dashboards": len(dashboards)}},
        "data_sources": real_ds, "parameters": params, "calculated_fields": calcs,
        "worksheets": worksheets, "dashboards": dashboards, "lineage": lineage}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("workbook"); ap.add_argument("-o", "--out", default="metadata.json")
    a = ap.parse_args()
    meta = extract(a.workbook)
    Path(a.out).write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    c = meta["workbook"]["counts"]
    print(f"wrote {a.out}: " + ", ".join(f"{v} {k}" for k, v in c.items()))


if __name__ == "__main__":
    main()