"""生成本机可导入的 PBIP 源，验证表、列、度量与视觉的绑定。"""
import csv
import hashlib
import json
from pathlib import Path
import re
from itertools import combinations
from uuid import NAMESPACE_URL, uuid5

from phase06_data import CORE, TOPICS, IMPORT, ROOT, fields, prepare_topics
from phase06_dax import MEASURES, PCT, CURRENCY
from phase06_pages import PAGES, col

DEST = ROOT / "outputs" / "phase06"
REPORT = DEST / "Olist.Report"
SEMANTIC = DEST / "Olist.SemanticModel"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/"
PBIR = SCHEMA + "report/definition/"
TMDL = SEMANTIC / "definition"
W,H = 1600,1040
TYPE = {"s":("string","type text"),"d":("dateTime","type date"),
        "i":("int64","Int64.Type"),"m":("decimal","Currency.Type"),"n":("double","type number")}
KEYS = {"dim_customer":"customer_unique_id","dim_date":"date_key",
        "dim_seller":"seller_id","dim_product":"product_id"}
REL = [(f,"date_key","dim_date","date_key") for f in ("fct_orders","fct_order_items")] + [
       (f,"customer_unique_id","dim_customer","customer_unique_id") for f in ("fct_orders","fct_order_items")] + [
       ("fct_order_items","product_id","dim_product","product_id"),
       ("fct_order_items","seller_id","dim_seller","seller_id")]
PERCENT_COLS = {"value","contribution_share","natural_rate","top5_share","top_decile_share","lift","fee","coverage",
                "margin","substitution","standardized_difference","difference_ci_low","difference_ci_high","mde_rate"}
NAMES = (
    ("日期","dim_date"),("消费者","dim_customer"),("商品","dim_product"),("商家","dim_seller"),
    ("订单事实","fct_orders"),("商品明细","fct_order_items"),
)

def save(path, payload):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(payload,encoding="utf-8")

def js(path, data):
    save(path,json.dumps(data,ensure_ascii=False,indent=2)+"\n")

def mtext(s):
    return '"'+s.replace('"','""')+'"'

def sql(table):
    return "SELECT "+", ".join(fields(CORE[table]))+" FROM "+table

def export_sql():
    for topic,key in zip(CORE,("DATES","CUSTOMERS","PRODUCTS","SELLERS","ORDERS","ITEMS")):
        yield f"-- [S06_{key}] 既有分析层最小列集，只读\n{sql(topic)};\n\n"

def create_model():
    js(SEMANTIC/"definition.pbism",{"$schema":SCHEMA+"semanticModel/definitionProperties/1.0.0/schema.json",
                                  "version":"4.0","settings":{"qnaEnabled":False}})
    save(TMDL/"database.tmdl","database\n\tcompatibilityLevel: 1600\n")
    model=["model Model","\tculture: zh-CN","\tdefaultPowerBIDataSourceVersion: powerBI_V3",
           "\tsourceQueryCulture: en-US","\tannotation PBI_TimeIntelligenceEnabled = 0",""]
    model.extend("ref table "+table for table in (CORE|TOPICS))
    save(TMDL/"model.tmdl","\n".join(model)+"\n")
    save(TMDL/"expressions.tmdl",
         "expression DataFolder = "+mtext(str(IMPORT))+" meta [IsParameterQuery=true, Type=\"Text\", IsParameterQueryRequired=true]\n\n"
         "expression FactSource = \"CSV\" meta [IsParameterQuery=true, List={\"CSV\",\"MySQL\"}, DefaultValue=\"CSV\", Type=\"Text\", IsParameterQueryRequired=true]\n")
    rel=[]
    for from_t, from_c, to_t, to_c in REL:
        rel.append(f"relationship {uuid5(NAMESPACE_URL,from_t+from_c+to_t+to_c)}\n"
                   f"\tcrossFilteringBehavior: oneDirection\n\tfromColumn: {from_t}.{from_c}\n"
                   f"\ttoColumn: {to_t}.{to_c}\n")
    save(TMDL/"relationships.tmdl","\n".join(rel))
    measures=[]
    for name,spec in (CORE|TOPICS).items():
        columns=fields(spec)
        content=[f"table {name}"]
        if name=="dim_date":
            content.append("\tdataCategory: Time")
        for col,k in columns.items():
            content.extend(("",f"\tcolumn {col}",f"\t\tdataType: {TYPE[k][0]}",
                            "\t\tsummarizeBy: none",f"\t\tsourceColumn: {col}"))
            if col==KEYS.get(name):
                content.append("\t\tisKey")
            fmt = "yyyy-MM-dd" if k=="d" else CURRENCY if k=="m" else PCT if col in PERCENT_COLS else "#,0" if k=="i" else "0.00" if k=="n" else None
            if col in ("hhi","seller_hhi","bh_q"):
                fmt="0.0000"
            if fmt:
                content.append("\t\tformatString: "+fmt)
        for label,(dax,fmt) in MEASURES.get(name,{}).items():
            content.extend(("",f"\tmeasure '{label}' = {dax}"))
            if fmt:
                content.append("\t\tformatString: "+fmt)
            measures.append((name,label,fmt,dax))
        local = f'Table.PromoteHeaders(Csv.Document(File.Contents(DataFolder & "/{name}.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]), [PromoteAllScalars=true])'
        src=local
        if name in CORE:
            src=f'if FactSource = "MySQL" then MySQL.Database("127.0.0.1:3306", "olist_business_analytics", [Query={mtext(sql(name))}]) else {local}'
        pairs=", ".join("{"+mtext(c)+", "+TYPE[k][1]+"}" for c,k in columns.items())
        filecols="{"+", ".join(mtext(c) for c in columns)+"}"
        nullable="{"+", ".join(mtext(c) for c,k in columns.items() if k!="s")+"}"
        content.extend(("",f"\tpartition {name} = m","\t\tmode: import","\t\tsource =",
                        "\t\t\tlet",f"\t\t\t    Src = {src},",
                        f"\t\t\t    Selected = Table.SelectColumns(Src,{filecols}),",
                        f'\t\t\t    Clean = Table.ReplaceValue(Selected,"",null,Replacer.ReplaceValue,{nullable}),',
                        f'\t\t\t    Typed = Table.TransformColumnTypes(Clean,{{{pairs}}},"en-US")',
                        "\t\t\tin Typed"))
        save(TMDL/"tables"/(name+".tmdl"),"\n".join(content)+"\n")
    assert len({label for _,label,_,_ in measures})==len(measures), "度量有重名"
    with (DEST/"DAX_Measures.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(("table","measure","format","dax"))
        writer.writerows(measures)
    return len(measures)

def literal(value):
    return {"expr":{"Literal":{"Value":value}}}

def title_props(title):
    return {"title":[{"properties":{"show":literal("true"),"text":literal("'"+title.replace("'","''")+"'"),
            "fontFamily":literal("'Microsoft YaHei'"),"fontSize":literal("12D")}}]}

def visual(key,i,pos,configuration):
    x,y,w,h=pos
    vtype,label,state=configuration
    n=hashlib.sha256(f"{key}:{i}".encode()).hexdigest()[:20]
    query={"queryState":{role:{"projections":items} for role,items in state.items()}}
    if vtype=="lineChart":
        query["sortDefinition"]={"sort":[{"field":state["Category"][0]["field"],"direction":"Ascending"}]}
    return {"$schema":PBIR+"visualContainer/2.9.0/schema.json","name":n,
            "position":{"x":x,"y":y,"z":i*10,"width":w,"height":h,"tabOrder":i},
            "visual":{"visualType":vtype,"query":query,
                "visualContainerObjects":title_props(label),"drillFilterOtherVisuals":False}}

def heading(key,title,subtitle):
    n=hashlib.sha256((key+"title").encode()).hexdigest()[:20]
    texts=[{"textRuns":[{"value":t,"textStyle":{"fontFamily":"Microsoft YaHei","fontSize":px,"color":c,"fontWeight":weight}}],
            "horizontalTextAlignment":"left"} for t,px,c,weight in (
                (title,"28px","#172F48","bold"),(subtitle,"15px","#46627B","normal"))]
    return {"$schema":PBIR+"visualContainer/2.9.0/schema.json","name":n,
            "position":{"x":28,"y":18,"z":0,"width":1542,"height":72,"tabOrder":0},
            "visual":{"visualType":"textbox","objects":{"general":[{"properties":{"paragraphs":texts}}]}}}

def create_report():
    js(DEST/"Olist.pbip",{"version":"1.0","artifacts":[{"report":{"path":"Olist.Report"}}],
                         "settings":{"enableAutoRecovery":True}})
    js(REPORT/"definition.pbir",{"$schema":SCHEMA+"report/definitionProperties/2.0.0/schema.json","version":"4.0",
                                 "datasetReference":{"byPath":{"path":"../Olist.SemanticModel"}}})
    ver={"visual":"2.9.0","page":"2.0.0","report":"3.1.0"}
    theme={"name":"Olist 经营驾驶舱","dataColors":["#24638C","#15847B","#D88739","#C34B58","#737DB4","#819697"],
           "background":"#F2F6FA","foreground":"#172F48","tableAccent":"#24638C",
           "textClasses":{"label":{"fontFace":"Microsoft YaHei","fontSize":11},
                          "title":{"fontFace":"Microsoft YaHei","fontSize":13}},
           "visualStyles":{"page":{"*":{"background":[{"color":{"solid":{"color":"#F2F6FA"}},"transparency":0}]}}}}
    themefile="OlistTheme.json"
    theme["name"]=themefile
    js(REPORT/"StaticResources"/"RegisteredResources"/themefile,theme)
    js(DEST/themefile,theme)
    definition=REPORT/"definition"
    js(definition/"version.json",{"$schema":PBIR+"versionMetadata/1.0.0/schema.json","version":"2.0.0"})
    js(definition/"report.json",{"$schema":PBIR+"report/3.1.0/schema.json","themeCollection":{
        "baseTheme":{"name":"CY25SU12","reportVersionAtImport":ver,"type":"SharedResources"},
        "customTheme":{"name":themefile,"reportVersionAtImport":ver,"type":"RegisteredResources"}},
        "resourcePackages":[{"name":"RegisteredResources","type":"RegisteredResources",
                             "items":[{"name":themefile,"path":themefile,"type":"CustomTheme"}]}]})
    order=[]
    all_visuals=0
    for j,(name,sub,tiles) in enumerate(PAGES,1):
        key=hashlib.sha256(f"page{j}".encode()).hexdigest()[:20]
        order.append(key)
        p=definition/"pages"/key
        js(p/"page.json",{"$schema":PBIR+"page/2.0.0/schema.json",
                          "name":key,"displayName":name,"displayOption":"FitToPage","width":W,"height":H})
        objects=[heading(key,name,sub)]+[visual(key,i,row[:4],row[4]) for i,row in enumerate(tiles,1)]
        for a,b in combinations((v["position"] for v in objects),2):
            assert (a["x"]+a["width"]<=b["x"] or b["x"]+b["width"]<=a["x"] or
                    a["y"]+a["height"]<=b["y"] or b["y"]+b["height"]<=a["y"]),name
        for v in objects:
            x=v["position"]
            assert 0<=x["x"] and x["x"]+x["width"]<=W and 0<=x["y"] and x["y"]+x["height"]<=H
            js(p/"visuals"/v["name"]/"visual.json",v)
        all_visuals+=len(objects)
    js(definition/"pages"/"pages.json",{"$schema":PBIR+"pagesMetadata/1.0.0/schema.json","pageOrder":order,"activePageName":order[0]})
    return all_visuals

def setup():
    values=prepare_topics()
    n=create_model()
    v=create_report()
    save(ROOT/"sql"/"phase06"/"01_import_projection.sql","".join(export_sql()))
    js(DEST/"validation.json",{
        "source_controls":{k:str(val) for k,val in values.items()},
        "relationship_count":len(REL),"measure_count":n,"page_count":len(PAGES),"visual_count":v,
        "verified":"本地文件结构、布局边界、模型字段绑定与 CSV 核验",
        "pending":"Power BI Desktop 打开、刷新、度量与交互实测"
    })
    print(f"Generated: {len(PAGES)} pages, {v} visual containers, {n} measures, {len(REL)} one-way relationships")

if __name__=="__main__":
    setup()
