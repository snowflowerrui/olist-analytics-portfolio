"""Phase 06 BI 数据合同、专题快照和取数复核。"""
import csv
import json
from collections import defaultdict
from decimal import Decimal as D
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from raw_import_common import ROOT, CheckError

LOCAL = ROOT / ".olist-local"
IMPORT = LOCAL / "phase06" / "import"
B1 = LOCAL / "phase03_04" / "20261206_221212_629518"
B2 = LOCAL / "phase03_04" / "batch02" / "20261206_223054_648764"
B5 = LOCAL / "phase05" / "20261206_225955_543534"
WB = ROOT / "outputs" / "phase05" / "Olist_Phase05_Value_Model.xlsx"

# s 文本、i 整数、n 小数、m 金额、d 日期。显式列序用于 SQL 与 M 导入复用。
CORE = {
    "dim_date": "date_key:d month_start:d year_no:i month_no:i",
    "dim_customer": "customer_unique_id:s first_observed_effective_date:d",
    "dim_product": "product_id:s product_category_name:s product_category_name_english:s category_unknown:i translation_missing:i",
    "dim_seller": "seller_id:s seller_state:s",
    "fct_orders": "order_id:s date_key:d customer_unique_id:s customer_state:s order_status:s is_effective:i price_total:m payment_total:m on_time:i review_latest:i",
    "fct_order_items": "order_id:s order_item_id:i date_key:d customer_unique_id:s product_id:s seller_id:s is_effective:i price:m",
}

TOPICS = {
    "attribution": "comparison:s side:s factor:s contribution:m contribution_share:n",
    "seller_flow": "comparison:s segment:s sellers:i base_gmv:m current_gmv:m delta_gmv:m contribution_share:n",
    "seller_pair": "segment:s sellers:i base_gmv:m current_gmv:m delta_gmv:m quantity_effect:m unit_price_effect:m",
    "seller_concentration": "population:s entities:i hhi:n top_decile_share:n median_value:m",
    "seller_window": "window_days:i mature_entities:i excluded_entities:i repeat_entities:i",
    "risk_snapshot": "cutoff:d segment:s sellers:i trading_sellers:i natural_rate:n mean_future_gmv_if_active:m mean_future_gmv_all:m",
    "eligible_snapshot": "cutoff:d sellers:i trading_sellers:i natural_rate:n mean_future_gmv_if_active:m mean_future_gmv_all:m future_sd:n",
    "consumer_cohort": "cohort_month:d window_days:i mature_entities:i excluded_entities:i repeat_entities:i",
    "consumer_frequency": "frequency:i customers:i gmv:m average_order_amount:m",
    "consumer_value": "metric:s entities:i median_value:n p75:n p90:n p99:n",
    "category_growth": "category_code:s category_english:s base_gmv:m current_gmv:m delta_gmv:m contribution_share:n units_effect:m price_effect:m",
    "category_focus": "period_id:s category_english:s sellers:i seller_hhi:n top5_share:n consumers:i units_per_seller:n units_per_product:n gmv_per_seller:m",
    "service_month": "month_start:d timely_orders:i timely_denominator:i reviewed_orders:i scored_orders:i orders:i score_1_2:i mean_score:n",
    "service_region": "scope:s dimension_key:s timely_orders:i timely_denominator:i reviewed_orders:i scored_orders:i orders:i score_1_2:i",
    "service_category": "category_english:s timely_orders:i timely_denominator:i reviewed_orders:i scored_orders:i orders:i score_1_2:i mean_score:n",
    "duration_overall": "metric:s p50_hours:n p90_hours:n p95_hours:n valid_orders:i eligible_orders:i",
    "duration_month": "month_start:d p50_hours:n p90_hours:n p95_hours:n valid_orders:i eligible_orders:i",
    "service_repeat": "exposure:s outcome:s n_a:i n_b:i standardized_difference:n difference_ci_low:n difference_ci_high:n bh_q:n",
    "strategy_cases": "scenario:s coverage:n lift:n fee:n margin:n fixed:m unit:m other:m substitution:n gmv_multiplier:n",
    "trial_capacity": "eligible:i max_per_arm:i need_gmv_per_arm:i need_rate_per_arm:i mde_gmv:m mde_rate:n",
    "lift_override": "value:n",
    "fee_override": "value:n",
}

SEGMENTS = {"continuous":"持续交易","inactive_current":"本期未交易","new_observed":"首次观察交易","reactivated":"恢复交易",
            "declining":"GMV下降","flat":"GMV持平","growing":"GMV增长"}
METRICS = {"approval":"订单批准","post_approval":"批准后交运","pre_ship":"交运前总耗时","transit":"运输","end_to_end":"端到端"}
FACTORS = {"customers":"交易消费者数","orders_per_customer":"人均订单数","order_amount":"订单均额","sellers":"交易商家数",
           "gmv_per_seller":"商家平均GMV","units":"成交件数代理","price_per_unit":"件均金额代理"}
RISKS = {"01_1_10":"01  1–10天","02_11_28":"02  11–28天","03_29_71":"03  29–71天","04_72_plus":"04  72天及以上"}

def fields(spec):
    return dict(item.split(":") for item in spec.split())

def load(folder, filename):
    with (folder / filename).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def subset(folder, file, **matches):
    return [r for r in load(folder,file) if all(r[k]==v for k,v in matches.items())]

def store(name, rows):
    columns=fields((CORE|TOPICS)[name])
    if not rows:
        raise CheckError(f"{name} 无导入数据")
    target=IMPORT/f"{name}.csv"
    tmp=target.with_suffix(".part")
    with tmp.open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(columns),extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            if not set(columns)<=set(row):
                raise CheckError(f"{name} 缺少约定字段")
            writer.writerow(row)
    tmp.replace(target)

def workbook_values():
    ns={"s":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with ZipFile(WB) as wb:
        def read_cell(sheet, cell):
            doc=ET.fromstring(wb.read(f"xl/worksheets/sheet{sheet}.xml"))
            element=doc.find(f".//s:c[@r='{cell}']/s:v",ns)
            if element is None:
                raise CheckError(f"工作簿缓存缺少 {sheet}/{cell}")
            return element.text
        cases=[]
        keys=list(fields(TOPICS["strategy_cases"]))[1:]
        for label,col in zip(("悲观","中性","乐观"),"DEF"):
            cases.append({"scenario":label,**{k:read_cell(3,f"{col}{r}") for r,k in enumerate(keys,9)}})
        trials={k:read_cell(8,"C"+str(r)) for k,r in zip(fields(TOPICS["trial_capacity"]),(7,14,15,18,16,21))}
    return cases,trials

def prepare_topics():
    IMPORT.mkdir(parents=True,exist_ok=True)
    base=subset(B5,"phase05_baseline.csv",source="mysql_fact_verified")
    assert len(base)==349
    cases,trial=workbook_values()
    attribution=[{**r,"factor":FACTORS[r["factor"]]} for r in load(B1,"gmv_attribution.csv")]
    for label in ("main_yoy","sensitivity_yoy"):
        for side in ("consumer","seller","volume_price"):
            selected=[r for r in attribution if r["comparison"]==label and r["side"]==side]
            assert abs(sum(D(r["contribution"]) for r in selected)-D(selected[0]["delta_gmv"]))<=D(".01")
    store("attribution",attribution)
    for table,file in (("seller_flow","seller_window_sensitivity.csv"),("seller_pair","paired_seller_drivers.csv")):
        store(table,[{**r,"segment":SEGMENTS[r["segment"]]} for r in load(B2,file)])
    store("seller_concentration",[{**r,"top_decile_share":D(r["top_decile_gmv"])/D(r["gmv"])}
                                   for r in load(B1,"S03_DIST.csv")])
    store("seller_window",load(B1,"S03_window_totals.csv"))
    store("consumer_cohort",load(B1,"S04_cohort_rates.csv"))
    store("consumer_frequency",load(B1,"S04_FREQUENCY.csv"))
    store("consumer_value",load(B1,"S04_VALUE.csv"))
    store("risk_snapshot",[{**r,"segment":RISKS[r["segment"]]} for r in base if r["profile"]=="risk"])
    store("eligible_snapshot",[r for r in base if r["profile"]=="eligible"])
    store("category_growth",[{**r,"category_english":r["category_english"] or r["category_code"] or "未知品类"}
                              for r in load(B1,"category_growth.csv")])
    active={(r["category_english"],r["period_id"]):r for r in load(B1,"S05_CATEGORY.csv")}
    store("category_focus",[{**r,"gmv_per_seller":active[r["category_english"],r["period_id"]]["gmv_per_seller"]}
                            for r in load(B2,"focus_category.csv")])
    svc=subset(B2,"service_rates.csv",period_id="main")
    store("service_month",[{**r,"month_start":r["dimension_key"]} for r in svc if r["scope"]=="month"])
    store("service_region",[r for r in svc if r["scope"] in ("customer_state","seller_state")])
    store("service_category",[r for r in svc if r["scope"]=="category_single"])
    duration=[{**r,**{f"p{k}_hours":D(r[f"p{k}_seconds"])/3600 if r[f"p{k}_seconds"] else "" for k in (50,90,95)}}
              for r in subset(B2,"duration_metrics.csv",period_id="main")]
    store("duration_overall",[{**r,"metric":METRICS[r["metric"]]} for r in duration if r["scope"]=="overall"])
    store("duration_month",[{**r,"month_start":r["dimension_key"]} for r in duration if r["scope"]=="month" and r["metric"]=="transit"])
    store("service_repeat",subset(B2,"repeat_contrasts.csv",window_days="90"))
    store("strategy_cases",cases)
    store("trial_capacity",[trial])
    store("lift_override",[{"value":D(i)/100} for i in range(0,21)])
    store("fee_override",[{"value":D(i)/100} for i in range(0,21)])

    periods={r["period_id"]:r for r in load(B1,"period_metrics.csv")}
    a,b=map(lambda x:D(periods[x]["gmv"]),("yoy_base","yoy_current"))
    main=[r for r in attribution if r["comparison"]=="main_yoy"]
    sflow=subset(B2,"seller_window_sensitivity.csv",comparison="core",segment="reactivated")[0]
    coh=[r for r in load(B1,"S04_cohort_rates.csv") if r["window_days"]=="90"]
    q=next(r for r in base if r["profile"]=="eligible" and r["cutoff"]=="2018-04-01")
    mid=cases[1]
    n=D(q["sellers"])*D(mid["coverage"])
    g=n*D(mid["lift"])*D(q["mean_future_gmv_if_active"])*D(mid["gmv_multiplier"])*(1-D(mid["substitution"]))
    cost=D(mid["fixed"])+n*D(mid["unit"])+D(mid["other"])
    values={
        "gmv_growth":(b-a)/a,
        "consumer_size_contribution":D(next(r["contribution_share"] for r in main if r["factor"]=="交易消费者数")),
        "seller_size_contribution":D(next(r["contribution_share"] for r in main if r["factor"]=="交易商家数")),
        "resumed_seller_contribution":D(sflow["contribution_share"]),
        "consumer_repeat_90":sum(D(r["repeat_entities"]) for r in coh)/sum(D(r["mature_entities"]) for r in coh),
        "eligible_at_reference":D(q["sellers"]),"natural_rate":D(q["natural_rate"]),
        "neutral_roi":(g*D(mid["fee"])*D(mid["margin"])-cost)/cost,
    }
    expected=("134.42","98.56","83.80","53.52","1.31","1321","31.11","25.87")
    for (k,v),want in zip(values.items(),expected):
        assert format(v if k=="eligible_at_reference" else v*100,".0f" if k=="eligible_at_reference" else ".2f")==want, k
    (IMPORT/"benchmark_controls.json").write_text(json.dumps({k:str(v) for k,v in values.items()},indent=2),encoding="utf-8")
    return values
