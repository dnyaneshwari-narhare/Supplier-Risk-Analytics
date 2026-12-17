import json, sys, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from extract_twb_metadata import extract

ROOT = Path(__file__).resolve().parents[2]
GENERATED = ROOT / "04_tableau" / "Supplier_Risk_Data_Map.twb"

LEGACY = """<?xml version='1.0' encoding='utf-8' ?>
<workbook version='10.5' source-platform='mac'>
 <datasources>
  <datasource caption='Orders+Customers' name='sqlserver.abc' version='10.5'>
   <connection class='sqlserver' dbname='Sales' server='db01' username='bi_reader'>
     <relation type='join' join='left'>
       <clause type='join'><expression op='='><expression op='[Orders].[CustID]'/><expression op='[Customers].[ID]'/></expression></clause>
       <relation name='Orders' table='[dbo].[Orders]' type='table'/>
       <relation name='Customers' table='[dbo].[Customers]' type='table'/>
     </relation>
   </connection>
   <column caption='Margin' datatype='real' name='[Calculation_1]' role='measure' type='quantitative'>
     <calculation class='tableau' formula='SUM([Profit])/SUM([Sales])'/></column>
  </datasource>
  <datasource caption='Custom SQL' name='sqlserver.def' version='10.5'>
   <connection class='sqlserver' dbname='Sales' server='db01'>
     <relation name='Custom SQL Query' type='text'>SELECT * FROM dbo.Returns</relation>
   </connection>
  </datasource>
 </datasources>
 <worksheets><worksheet name='Sheet 1'><table><view>
   <datasources><datasource caption='Orders+Customers' name='sqlserver.abc'/></datasources>
   <filter class='categorical' column='[sqlserver.abc].[Region]'/></view>
   <panes><pane><mark class='Line'/></pane></panes><rows>[x]</rows><cols>[y]</cols></table></worksheet></worksheets>
 <dashboards><dashboard name='Dash'><zones><zone id='1' type-v2='layout-flow'>
   <zone id='2' name='Sheet 1'/></zone></zones></dashboard></dashboards>
</workbook>"""


def test_generated_workbook_counts():
    m = extract(GENERATED)
    c = m["workbook"]["counts"]
    assert c["data_sources"] == 6 and c["worksheets"] == 2 and c["dashboards"] == 1
    assert c["relationships"] == 14 and c["parameters"] == 1 and c["calculated_fields"] == 3
    sup = next(d for d in m["data_sources"] if d["caption"] == "Supplier Risk Model")
    assert {"fact_supplier_risk", "dim_company", "dim_country"} <= {t["name"].replace(".csv", "") for t in sup["tables"]}
    assert all(t["source_file"].endswith(".csv") for t in sup["tables"])


def test_legacy_join_custom_sql_and_filters(tmp_path):
    p = tmp_path / "legacy.twb"; p.write_text(LEGACY)
    m = extract(p)
    a, b = m["data_sources"]
    assert a["connections"][0]["class"] == "sqlserver" and a["connections"][0]["server"] == "db01"
    assert a["joins"][0]["join_type"] == "left" and a["joins"][0]["columns"] == ["Orders.CustID", "Customers.ID"]
    assert a["calculated_fields"][0]["formula"] == "SUM([Profit])/SUM([Sales])"
    assert b["tables"][0]["type"] == "text" and "dbo.Returns" in b["tables"][0]["custom_sql"]
    ws = m["worksheets"][0]
    assert ws["mark_type"] == "Line" and ws["filters"][0]["column"] == "Region"
    assert m["dashboards"][0]["worksheets"] == ["Sheet 1"]


def test_twbx_package(tmp_path):
    p = tmp_path / "pack.twbx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("inner.twb", LEGACY); z.writestr("Data/extract.hyper", b"x")
    m = extract(p)
    assert m["workbook"]["packaged_files"] == ["Data/extract.hyper"]
    assert m["workbook"]["counts"]["data_sources"] == 2


def test_xxe_is_rejected_not_expanded(tmp_path):
    import pytest
    from lxml import etree
    evil = """<?xml version='1.0'?><!DOCTYPE w [<!ENTITY x SYSTEM 'file:///etc/passwd'>]>
    <workbook version='1'><datasources><datasource caption='&x;' name='a'/></datasources></workbook>"""
    p = tmp_path / "evil.twb"; p.write_text(evil)
    with pytest.raises(etree.XMLSyntaxError):
        extract(p)
