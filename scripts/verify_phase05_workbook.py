"""独立复核已保存工作簿。使用工作簿缓存值、标准库公式及 Open XML 结构。"""
import math
import sys
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

NS={"s":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
path=Path(sys.argv[1])
with ZipFile(path) as archive:
    wb=ET.fromstring(archive.read("xl/workbook.xml"))
    names=[s.attrib["name"] for s in wb.findall("s:sheets/s:sheet",NS)]
    parts={name:ET.fromstring(archive.read(f"xl/worksheets/sheet{i}.xml")) for i,name in enumerate(names,1)}
    errors=[(n,c.attrib["r"]) for n,p in parts.items() for c in p.findall(".//s:c[@t='e']",NS)]
    assert not errors, errors
    assert len(parts)==9
    assert any("/charts/chart" in n and n.endswith(".xml") for n in archive.namelist())
    assert len(parts[names[4]].findall(".//s:f[@t='dataTable']",NS))==3
    assert len(parts[names[2]].findall(".//s:dataValidation",NS))>=9
def value(tab, address):
    c=parts[names[tab]].find(f".//s:c[@r='{address}']/s:v",NS)
    assert c is not None,(tab,address)
    return float(c.text)
def check(a,b):
    assert math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-8),(a,b)
n,p0,g,sigma=(value(1,k) for k in ("C10","C11","C12","C14"))
for col in "DEF":
    coverage,lift,fee,margin,fixed,unit,other,sub,mult=(value(2,f"{col}{i}") for i in range(9,18))
    covered=n*coverage
    gross=covered*lift*g*mult*(1-sub)
    revenue=gross*fee
    cost=fixed+covered*unit+other
    net=revenue*margin-cost
    details={22:covered,23:covered*lift,24:gross,25:revenue,26:revenue*(1-margin),
             27:revenue*margin,28:cost,29:net,30:net/cost,31:p0+lift}
    for i,expected in details.items():
        check(value(3,f"{col}{i}"),expected)
    if col=="E":
        unit_contribution=covered*g*mult*(1-sub)*fee*margin
        target=value(2,"C19")
        for i,expected in {13:cost/unit_contribution,14:(1+target)*cost/unit_contribution,
                           15:(1+target)*cost,16:(net+covered*unit)/covered,
                           17:net+fixed}.items():
            check(value(5,f"C{i}"),expected)
        opts=(covered,lift,fee,margin,fixed,unit,other,sub,g*mult)
covered,lift,fee,margin,fixed,unit,other,sub,cond=opts
for start in (11,24,37):
    for i,col in enumerate("DEFGH"):
        x=value(4,col+str(start))
        for j in range(1,6):
            y=value(4,"C"+str(start+j))
            p,f_rate,u,cann,gmv = (y,x,unit,sub,cond) if start==11 else (
                (y,fee,x,sub,cond) if start==24 else (lift,fee,unit,y,x))
            cost=fixed+covered*u+other
            check(value(4,col+str(start+j)),(covered*p*f_rate*(1-cann)*gmv*margin-cost)/cost)
mde=value(7,"C12")
expected=math.ceil(2*(sigma*(1.959963985+0.841621234)/mde)**2)
check(value(7,"C15"),expected)
check(value(7,"C16"),(1.959963985+0.841621234)*sigma*math.sqrt(2/value(7,"C14")))
print("9 sheets, 3 native data tables, 75 sensitivities, 3 scenarios, break-even and power verified.")
