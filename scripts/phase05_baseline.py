"""Phase 05 截点基线核验与结构化输出。"""
import csv
import json
from collections import defaultdict
from datetime import date,timedelta
from pathlib import Path
from statistics import stdev

from raw_import_common import ROOT
from summarize_phase03_04 import f, read, require, write
from summarize_phase03_04_batch02 import wilson

CUTS = ("2017-11-01","2017-12-01","2018-01-01","2018-02-01","2018-03-01","2018-04-01")
ADD = ("sellers","trading_sellers","future_orders","future_gmv","excluded_maturity",
       "hist_orders30","hist_orders60","hist_orders90","hist_gmv30","hist_gmv60","hist_gmv90",
       "age_days_sum","gap_days_sum")


def prepare(rows, source):
    by = defaultdict(list)
    for r in rows:
        by[r["cutoff"]].append(r)
    require(tuple(sorted(by))==CUTS, "Phase 05 六个决策截点")
    for cutoff, items in by.items():
        for left,right in (("all","risk"),("eligible","category")):
            expected=[r for r in items if r["profile"]==left]
            observed=[r for r in items if r["profile"]==right]
            require(len(expected)==1 and all(f(expected[0],c)==sum(f(r,c) for r in observed) for c in ADD),
                    f"{cutoff}/{left} 整体与分段对账")
        eligible=next(r for r in items if r["profile"]=="eligible")
        risk=[r for r in items if r["profile"]=="risk" and r["segment"] in ("03_29_71","04_72_plus")]
        require(all(f(eligible,c)==sum(f(r,c) for r in risk) for c in ADD),f"{cutoff} 资格并集对账")
    results=[]
    for r in rows:
        n=int(r["sellers"])
        k=int(r["trading_sellers"])
        require(0<=k<=n and k<=int(r["future_orders"]), "基线分母与后续订单")
        require(all(f(r,"future_p"+a)<=f(r,"future_p"+b) for a,b in zip(("25","50","75","90"),("50","75","90","95"))),
                "含零GMV分位数顺序")
        lo,hi=wilson(k,n)
        results.append({**r,"source":source,"natural_rate":k/n,"wilson_lo":lo,"wilson_hi":hi,
                        "mean_future_orders_if_active":int(r["future_orders"])/k if k else None,
                        "mean_future_gmv_if_active":float(r["future_gmv"])/k if k else None,
                        "mean_future_gmv_all":float(r["future_gmv"])/n})
    return results


def summarize(folder):
    rows=prepare(read(folder,"S05_BASELINE"),"mysql_fact_verified")
    cross=ROOT/".olist-local"/"phase05"/"csv_crosscheck"/"phase05_baseline.csv"
    if cross.exists():
        with cross.open(encoding="utf-8-sig",newline="") as stream:
            expected={(r["cutoff"],r["profile"],r["segment"]):r for r in csv.DictReader(stream)}
        require(len(rows)==len(expected),"SQL/Python 分段数量")
        for r in rows:
            key=(r["cutoff"],r["profile"],r["segment"])
            e=expected[key]
            require(all(f(r,k)==f(e,k) for k in (*ADD,"future_p25","future_p50","future_p75","future_p90","future_p95")),
                    f"{key} SQL/Python 基线对账")
            require(abs(float(r["future_sd"] or 0)-float(e["future_sd"] or 0))<=0.01,f"{key} 标准差")
    write(folder,"phase05_baseline",rows)
    eligible=[r for r in rows if r["profile"]=="eligible"]
    report=["# Phase 05 历史截点核验", "", f"批次 {folder.name}，事实表共 {len(rows)} 个分组。",
            "已与原始 CSV 逐组对账。" if cross.exists() else "等待独立 CSV 对照。",
            "", "| 截点 | 合格商家 | 90日成交商家 | 自然交易率 |", "|---|---:|---:|---:|"]
    report.extend(f"| {r['cutoff']} | {r['sellers']} | {r['trading_sellers']} | {r['natural_rate']:.2%} |"
                  for r in eligible)
    (folder/"REPORT.md").write_text("\n".join(report)+"\n",encoding="utf-8")

    print("Phase 05 历史基线已核验。可用 phase05_baseline.csv 生成工作簿。",flush=True)


def independent_csv():
    """已知原始数据本地交叉复算。标签明确，等待事实表SQL核验。"""
    def source(name):
        with (ROOT/"data"/"raw"/f"olist_{name}_dataset.csv").open(encoding="utf-8-sig",newline="") as stream:
            yield from csv.DictReader(stream)
    orders={}
    for r in source("orders"):
        p=r["order_purchase_timestamp"]
        t=r["order_delivered_customer_date"]
        if p and p[:10]<"2018-07-01":
            orders[r["order_id"]]=(p,t,r["order_status"])
    product={r["product_id"]:r["product_category_name"] for r in source("products")}
    seller_orders=defaultdict(lambda:defaultdict(list))
    for r in source("order_items"):
        if r["order_id"] in orders:
            from decimal import Decimal
            cents=int(Decimal(r["price"])*100)
            seller_orders[r["seller_id"]][r["order_id"]].append((product[r["product_id"]],cents))
    timelines={seller:[(*orders[oid],sum(v for _,v in values),values) for oid,values in grouped.items()]
               for seller,grouped in seller_orders.items()}
    observed=[]
    for cutoff in CUTS:
        day=date.fromisoformat(cutoff)
        ends={n:(day+timedelta(days=n)).isoformat() for n in (-120,-90,-60,-30,90,120)}
        partitions=defaultdict(list)
        for timeline in timelines.values():
            h=[(p,gmv,items) for p,d,status,gmv,items in timeline if p[:10]<cutoff and p<=d<cutoff]
            if not h:
                continue
            gap=(day-date.fromisoformat(max(p[:10] for p,_,_ in h))).days
            age=(day-date.fromisoformat(min(p[:10] for p,_,_ in h))).days
            recent={n:[(p,g,items) for p,g,items in h if p[:10]>=ends[-n]] for n in (30,60,90)}
            prev=sum(ends[-120]<=p[:10]<ends[-60] for p,_,_ in h)
            category=defaultdict(int)
            for _,_,items in recent[90]:
                for key, cents in items:
                    category[key]+=cents
            top=min(category,key=lambda key:(-category[key],key)) if category else ""
            future=[(p,d,g) for p,d,status,g,_ in timeline if cutoff<=p[:10]<ends[90] and status=="delivered"]
            matured=[g for p,d,g in future if p<=d<ends[120]]
            core={"sellers":1,"trading_sellers":int(bool(matured)),"future_orders":len(matured),
                  "future_gmv":sum(matured),"excluded_maturity":len(future)-len(matured),
                  "age_days_sum":age,"gap_days_sum":gap}
            for n in recent:
                core[f"hist_orders{n}"]=len(recent[n])
                core[f"hist_gmv{n}"]=sum(g for _,g,_ in recent[n])
            risk=("01_1_10" if gap<=10 else "02_11_28" if gap<=28 else "03_29_71" if gap<=71 else "04_72_plus")
            labels=[("all","all"),("risk",risk)]
            if gap>=29:
                labels.extend((("eligible","gap_29_plus"),("category",top or "unknown")))
            if prev>=3 and len(recent[60])<prev and age>=120:
                labels.append(("backup","prior60_ge3_recent60_lower"))
            for name in labels:
                partitions[name].append(core)
        for (profile,segment),subset in sorted(partitions.items()):
            n=len(subset)
            values=sorted(r["future_gmv"] for r in subset)
            out={k:sum(r[k] for r in subset) for k in ADD}
            for k in ("future_gmv","hist_gmv30","hist_gmv60","hist_gmv90"):
                out[k]=f"{out[k]//100}.{out[k]%100:02d}"
            percentiles={f"future_p{c}":f"{values[(n*c+99)//100-1]/100:.2f}" for c in (25,50,75,90,95)}
            observed.append(dict(cutoff=cutoff,profile=profile,segment=segment,**out,
                                 future_sd=stdev(values)/100 if n>1 else None,**percentiles))
    folder=ROOT/".olist-local"/"phase05"/"csv_crosscheck"
    folder.mkdir(parents=True,exist_ok=True)
    prepared=prepare(observed,"csv_crosscheck_sql_pending")
    write(folder,"phase05_baseline",prepared)
    print(folder/"phase05_baseline.csv",flush=True)


if __name__ == "__main__":
    independent_csv()
