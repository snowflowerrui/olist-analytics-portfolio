"""单次登录导出 6 张已验收分析表。仅用于本机 Power BI Import。"""
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from raw_import_common import ROOT, run_main, CheckError
from run_phase03_04 import main
from phase06_data import CORE, IMPORT, fields, load, store

PLAN=("01_import_projection.sql",)
KEYS=("DATES","CUSTOMERS","PRODUCTS","SELLERS","ORDERS","ITEMS")
EXPECTED=(774,96096,32951,3095,99441,112650)

def check_and_stage(folder):
    tables={n:load(folder,"S06_"+key+".csv") for n,key in zip(CORE,KEYS)}
    if tuple(map(len,tables.values()))!=EXPECTED:
        raise CheckError("六表行数与验收控制不符")
    for table,rows in tables.items():
        if list(rows[0])!=list(fields(CORE[table])):
            raise CheckError(f"{table} 字段合同有差异")
    keys={
        "dim_date":("date_key",),"dim_customer":("customer_unique_id",),"dim_product":("product_id",),
        "dim_seller":("seller_id",),"fct_orders":("order_id",),"fct_order_items":("order_id","order_item_id"),
    }
    for table,cols in keys.items():
        ids={tuple(row[col] for col in cols) for row in tables[table]}
        if len(ids)!=len(tables[table]) or any(not all(key) for key in ids):
            raise CheckError(f"{table} 键非唯一或为空")
    for dim,col,facts in (
        ("dim_date","date_key",("fct_orders","fct_order_items")),
        ("dim_customer","customer_unique_id",("fct_orders","fct_order_items")),
        ("dim_seller","seller_id",("fct_order_items",)),
        ("dim_product","product_id",("fct_order_items",))
    ):
        valid={r[col] for r in tables[dim]}
        for fact in facts:
            if {r[col] for r in tables[fact]}-valid:
                raise CheckError(f"{fact}.{col} 出现未匹配维度值")
    amount=[]
    for table,col in (("fct_orders","price_total"),("fct_order_items","price")):
        value=defaultdict(Decimal)
        for r in tables[table]:
            if r["is_effective"]=="1":
                value[r["date_key"][:7]]+=Decimal(r[col])
        amount.append(value)
    if amount[0]!=amount[1] or sum(amount[0].values())!=Decimal("13221498.11"):
        raise CheckError("已送达 GMV 月度金额未对账")
    for table,rows in tables.items():
        store(table,rows)
    (folder/"REPORT.md").write_text("已验证六表记录数、键和关系，双事实逐月 GMV 一致。Import 目录："+str(IMPORT)+"\n",
                                    encoding="utf-8")

if __name__=="__main__":
    run_main(lambda: main(files=PLAN, output_root=ROOT/".olist-local"/"phase06"/"facts",
                          summarize_batch=check_and_stage, sql_dir=ROOT/"sql"/"phase06"))
