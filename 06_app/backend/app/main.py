"""
Tableau Metadata API.

Serves metadata extracted from a Tableau workbook (.twb / .twbx) by ../../05_metadata_extractor.
State is held in memory; it is initialised from the default workbook and can be replaced by uploading
another workbook (POST /api/upload).

Run:  uvicorn app.main:app --reload --port 8000        (docs at /docs)
Env:  TWB_PATH        default workbook to extract on start-up
      METADATA_JSON   pre-extracted metadata used if TWB_PATH is missing
      CORS_ORIGINS    comma-separated list (default: http://localhost:5173)
"""
import json, os, re, sys, tempfile, threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from lxml import etree

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "05_metadata_extractor"))
from extract_twb_metadata import extract  # noqa: E402

DEFAULT_TWB = Path(os.getenv("TWB_PATH", ROOT / "04_tableau" / "Supplier_Risk_Data_Map.twb"))
DEFAULT_JSON = Path(os.getenv("METADATA_JSON", ROOT / "05_metadata_extractor" / "metadata.json"))
MAX_UPLOAD = 50 * 1024 * 1024

@asynccontextmanager
async def lifespan(_: FastAPI):
    _load_default()
    yield


API_VERSION = "1.2.0"
app = FastAPI(title="Tableau Metadata API", version=API_VERSION, lifespan=lifespan,
              description="Metadata extracted from Tableau workbook XML (.twb/.twbx)")
app.add_middleware(CORSMiddleware,
                   allow_origins=[o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")],
                   allow_methods=["GET", "POST"], allow_headers=["*"])

_lock = threading.Lock()
STATE: dict = {"meta": None, "origin": None}


def _load_default():
    if DEFAULT_TWB.exists():
        STATE.update(meta=extract(DEFAULT_TWB), origin=f"extracted from {DEFAULT_TWB.name}")
    elif DEFAULT_JSON.exists():
        STATE.update(meta=json.loads(DEFAULT_JSON.read_text(encoding="utf-8")), origin=f"loaded {DEFAULT_JSON.name}")
    else:
        STATE.update(meta=None, origin=None)


def meta() -> dict:
    if STATE["meta"] is None:
        raise HTTPException(503, "No workbook loaded. POST a .twb/.twbx to /api/upload.")
    return STATE["meta"]


def find_ds(key: str) -> dict:
    for d in meta()["data_sources"]:
        if key in (d["caption"], d["name"]):
            return d
    raise HTTPException(404, f"data source '{key}' not found")


# ---------------------------------------------------------------- endpoints
@app.get("/api/health")
def health():
    return {"status": "ok", "version": API_VERSION, "workbook_loaded": STATE["meta"] is not None, "origin": STATE["origin"]}


@app.get("/api/workbook")
def workbook():
    m = meta()
    return {**m["workbook"], "origin": STATE["origin"]}


@app.get("/api/datasources")
def datasources():
    return [{"name": d["name"], "caption": d["caption"], "connection_class": d.get("connection_class"),
             "table_count": d["table_count"], "column_count": d["column_count"],
             "relationship_count": len(d["relationships"]) + len(d["joins"]),
             "calculated_field_count": len(d["calculated_fields"]),
             "source_files": sorted({t["source_file"] for t in d["tables"] if t["source_file"]}),
             "tables": [t["name"] for t in d["tables"]]} for d in meta()["data_sources"]]


@app.get("/api/datasources/{key}")
def datasource(key: str):
    return find_ds(key)


def table_label(name: str) -> str:
    """'dim_company.csv' -> 'dim_company' (matches the object-graph caption Tableau uses for relationship ends)."""
    return re.sub(r"\.(csv|txt|xlsx?|tsv)$", "", name or "", flags=re.I)


@app.get("/api/graph")
def graph(datasource: Optional[str] = None):
    """Nodes (tables) and edges (relationships) for drawing the data model."""
    out = []
    for d in meta()["data_sources"]:
        if datasource and datasource not in (d["caption"], d["name"]):
            continue
        # Tableau names relationship ends like the table object ('dim_company.csv'); nodes use the bare label,
        # so normalise both sides or no edge would ever match a node.
        rels = [{**r, "left_table": table_label(r["left_table"]), "right_table": table_label(r["right_table"])}
                for r in d["relationships"]]
        degree: dict = {}
        for r in rels:
            for k in (r["left_table"], r["right_table"]):
                degree[k] = degree.get(k, 0) + 1
        out.append({
            "datasource": d["caption"],
            "nodes": [{"id": table_label(t["name"]), "label": table_label(t["name"]), "source_file": t["source_file"],
                       "columns": t["column_count"], "degree": degree.get(table_label(t["name"]), 0)}
                      for t in d["tables"]],
            "edges": [{"source": r["left_table"], "target": r["right_table"],
                       "left_column": r["left_column"], "right_column": r["right_column"]} for r in rels]})
    if datasource and not out:
        raise HTTPException(404, f"data source '{datasource}' not found")
    return out


@app.get("/api/fields")
def fields(search: str = "", datasource: Optional[str] = None, datatype: Optional[str] = None,
           table: Optional[str] = None, limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)):
    """Flattened column catalogue across all data sources, with search + paging."""
    s = search.lower().strip()
    rows = []
    for d in meta()["data_sources"]:
        if datasource and datasource not in (d["caption"], d["name"]):
            continue
        for t in d["tables"]:
            if table and table != t["name"]:
                continue
            for c in t["columns"]:
                if datatype and c.get("datatype") != datatype:
                    continue
                if s and s not in c["name"].lower() and s not in t["name"].lower():
                    continue
                rows.append({"datasource": d["caption"], "table": t["name"], "source_file": t["source_file"],
                             "column": c["name"], "datatype": c.get("datatype"), "ordinal": c.get("ordinal")})
    return {"total": len(rows), "offset": offset, "limit": limit, "items": rows[offset:offset + limit]}


@app.get("/api/worksheets")
def worksheets():
    return meta()["worksheets"]


@app.get("/api/dashboards")
def dashboards():
    return meta()["dashboards"]


@app.get("/api/lineage")
def lineage():
    return meta()["lineage"]


@app.get("/api/calculated-fields")
def calculated_fields():
    return meta()["calculated_fields"]


@app.get("/api/parameters")
def parameters():
    return meta()["parameters"]


@app.post("/api/reload")
def reload_default():
    with _lock:
        _load_default()
    return {"origin": STATE["origin"], "counts": meta()["workbook"]["counts"]}


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    name = (file.filename or "").lower()
    if not name.endswith((".twb", ".twbx")):
        raise HTTPException(400, "Only .twb or .twbx files are accepted")
    data = await file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, f"File larger than {MAX_UPLOAD // 1024 // 1024} MB")
    suffix = ".twbx" if name.endswith(".twbx") else ".twb"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(data); tmp_path = Path(tmp.name)
    try:
        extracted = extract(tmp_path)
    except (etree.XMLSyntaxError, ValueError, OSError) as e:
        raise HTTPException(400, f"Could not parse workbook: {e}")
    except Exception as e:  # zipfile.BadZipFile etc.
        raise HTTPException(400, f"Could not read workbook: {type(e).__name__}")
    finally:
        tmp_path.unlink(missing_ok=True)
    extracted["workbook"]["file"] = file.filename
    with _lock:
        STATE.update(meta=extracted, origin=f"uploaded {file.filename}")
    return {"origin": STATE["origin"], "counts": extracted["workbook"]["counts"]}