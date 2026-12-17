import io, sys, zipfile
from pathlib import Path
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.main import app, ROOT  # noqa: E402

TWB = ROOT / "04_tableau" / "Supplier_Risk_Data_Map.twb"


def client():
    return TestClient(app)


def test_startup_and_summary():
    with client() as c:
        assert c.get("/api/health").json()["workbook_loaded"] is True
        wb = c.get("/api/workbook").json()
        assert wb["counts"]["data_sources"] == 6 and wb["file"] == TWB.name


def test_datasources_and_detail():
    with client() as c:
        ds = c.get("/api/datasources").json()
        assert [d["caption"] for d in ds][0] == "Supplier Risk Model"
        d = c.get("/api/datasources/Supplier Risk Model").json()
        assert d["table_count"] == 8 and len(d["relationships"]) == 7
        assert c.get("/api/datasources/nope").status_code == 404


def test_graph_edges_reference_nodes():
    with client() as c:
        g = c.get("/api/graph", params={"datasource": "Supplier Risk Model"}).json()[0]
        ids = {n["id"] for n in g["nodes"]}
        assert len(ids) == 8 and max(n["degree"] for n in g["nodes"]) >= 3
        assert g["edges"] and all(e["source"] in ids and e["target"] in ids for e in g["edges"])
        assert c.get("/api/graph", params={"datasource": "x"}).status_code == 404


def test_fields_search_filter_paging():
    with client() as c:
        r = c.get("/api/fields", params={"search": "country_key", "limit": 3}).json()
        assert r["total"] >= 4 and len(r["items"]) == 3
        r2 = c.get("/api/fields", params={"datasource": "Master Dataset", "datatype": "real", "limit": 500}).json()
        assert r2["total"] > 10 and all(i["datatype"] == "real" for i in r2["items"])
        assert c.get("/api/fields", params={"limit": 0}).status_code == 422


def test_other_collections():
    with client() as c:
        assert len(c.get("/api/worksheets").json()) == 2
        assert c.get("/api/dashboards").json()[0]["name"] == "Data Source Map"
        assert c.get("/api/parameters").json()[0]["caption"] == "High Risk Threshold"
        assert len(c.get("/api/calculated-fields").json()) == 3
        assert c.get("/api/lineage").json()[0]["source_files"] == ["master_dataset.csv"]


def test_upload_valid_and_invalid():
    with client() as c:
        ok = c.post("/api/upload", files={"file": ("copy.twb", TWB.read_bytes(), "application/xml")})
        assert ok.status_code == 200 and ok.json()["counts"]["tables"] == 20
        assert c.get("/api/workbook").json()["file"] == "copy.twb"
        assert c.post("/api/upload", files={"file": ("x.txt", b"hi")}).status_code == 400
        assert c.post("/api/upload", files={"file": ("bad.twb", b"<not xml")}).status_code == 400
        assert c.post("/api/upload", files={"file": ("bad.twbx", b"notzip")}).status_code == 400
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z: z.writestr("a.twb", TWB.read_bytes())
        assert c.post("/api/upload", files={"file": ("p.twbx", buf.getvalue())}).status_code == 200
        c.post("/api/reload")
