"""Olist Agent 的受限、可追溯分析工具。没有自由 SQL、命令或文件路径参数。"""
import csv
import hashlib
import re
from datetime import date
from decimal import Decimal as D, InvalidOperation
from functools import lru_cache

from raw_import_common import ROOT, SCHEMA, CheckError
from phase06_data import B1, B2, B5, CORE, IMPORT, fields, workbook_values

MIN_DAY=date(2017,2,1)
MAX_DAY=date(2018,8,1)
FALLBACK="已验收离线快照"
DEFINITIONS={
 "gmv":("已送达商品 GMV","有效订单商品价格之和，不含运费，按下单日。","D1、D2；METRIC_DICTIONARY.md"),
 "orders":("全状态下单量","全状态订单事实按下单日计数。","D2；METRIC_DICTIONARY.md"),
 "effective_orders":("有效订单量","已送达订单事实计数。","D2；METRIC_DICTIONARY.md"),
 "consumers":("交易消费者数","有效订单内按 customer_unique_id 重新去重，跨月不能相加。","D2、D10；METRIC_DICTIONARY.md"),
 "sellers":("交易商家数","有效明细中去重 seller_id。","D2；METRIC_DICTIONARY.md"),
 "products":("成交商品数","有效明细中去重 product_id，非在售库存。","D2；METRIC_DICTIONARY.md"),
 "units":("销售件数代理","有效商品明细行数，来源无独立数量字段。","D2；METRIC_DICTIONARY.md"),
 "repeat":("固定窗口复购率","首次观察后第1—N日跨日再次交易人数／完整观察期消费者数，同日多单另计。","D10；METRIC_DICTIONARY.md"),
 "timely":("及时送达率","实际不晚于预计送达自然日／日期齐备的已送达订单。","D6；METRIC_DICTIONARY.md"),
 "roi":("策略情景 ROI","增量净贡献／策略投入。零投入时未定义。","PHASE_05_VALUE_MODEL.md"),
}
LIMITS={
 "revenue":"没有真实费率、结算、退款和会计收入记录。商品GMV或支付都不能作为平台收入。",
 "profit":"缺少实际收入、成本和财务记录。可以模拟贡献，不能给出真实利润。",
 "inventory":"没有库存、可售范围、曝光或缺货记录。可使用成交侧代理。",
 "traffic":"没有访客、曝光或会话分母，无法计算访问转化或DAU/MAU。",
 "cac":"没有广告花费、渠道归因与获客记录，无法计算真实获客成本。",
 "causal":"观察数据没有随机分配、反事实或充分控混杂，不能确认召回或履约因果效果。",
}
SCOPES={
 "gmv":("fct_orders","SUM(price_total)","is_effective=1"),
 "orders":("fct_orders","COUNT(*)","1=1"),
 "effective_orders":("fct_orders","COUNT(*)","is_effective=1"),
 "consumers":("fct_orders","COUNT(DISTINCT customer_unique_id)","is_effective=1"),
 "sellers":("fct_order_items","COUNT(DISTINCT seller_id)","is_effective=1"),
 "products":("fct_order_items","COUNT(DISTINCT product_id)","is_effective=1"),
 "units":("fct_order_items","COUNT(*)","is_effective=1"),
}
ROLES={
 "all":("",None),"customer_state":("customer_state",None),
 "seller_state":("seller_state","dim_seller"),"category":("product_category_name","dim_product"),
}
SOURCE_IDS={B1:"phase03_04/20261206_221212_629518", B2:"phase03_04/batch02/20261206_223054_648764",
            B5:"phase05/20261206_225955_543534",IMPORT:"phase06/import"}

def record(fn):
    return {"file":SRC(fn),"sha256":signature(fn)}

def SRC(path):
    return str(path.relative_to(ROOT)).replace("\\","/")

@lru_cache(maxsize=64)
def signature(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

@lru_cache(maxsize=32)
def rows(folder,name):
    path=folder/name
    with path.open(encoding="utf-8-sig",newline="") as stream:
        return tuple(csv.DictReader(stream))

def choose(value, options, label):
    if value not in options:
        raise CheckError(f"{label}超出批准范围")
    return value

def parsed(s):
    try:
        day=date.fromisoformat(s)
        if str(day)==s:
            return day
    except (TypeError,ValueError):
        pass
    raise CheckError("日期使用 YYYY-MM-DD")

def result(q, period, value, definition, limit, *files, source=FALLBACK):
    return {"status":"ok","query_id":q,"period":period,"result":value,"definition":definition,
            "limit":limit,"source_kind":source,"evidence":[record(f) for f in files]}

def metric_definition(name):
    title,definition,where=DEFINITIONS[choose(name,DEFINITIONS,"指标")]
    return result("K_METRIC","不适用",{"name":title,"rule":definition},where,"治理规则优先于自然语言别名。",
                  ROOT/"docs/METRIC_DICTIONARY.md",ROOT/"docs/DECISION_LOG.md")

def schema(table):
    return result("K_SCHEMA","不适用",fields(CORE[choose(table,CORE,"表")]),"批准投影字段，s 文本、d 日期、i 整数、m 金额。",
                  "业务结果仅允许聚合输出。表内记录不会由此工具返回。",ROOT/"scripts/phase06_data.py")

def capability(topic):
    note=LIMITS[choose(topic,LIMITS,"能力类别")]
    return {"status":"unobservable","query_id":"K_CAPABILITY","result":note,
            "evidence":[record(ROOT/"docs/DATA_CAPABILITY_MATRIX.md"),record(ROOT/"docs/LIMITATIONS.md")]}

def validate_scope(metric,dim,value):
    choose(metric,SCOPES,"指标")
    choose(dim,ROLES,"维度")
    if dim=="all":
        if value:
            raise CheckError("整体查询不接受维度值")
    elif dim.endswith("_state"):
        if value not in {"AC","AL","AP","AM","BA","CE","DF","ES","GO","MA","MT","MS","MG","PA","PB","PR","PE","PI","RJ","RN","RS","RO","RR","SC","SP","SE","TO"}:
            raise CheckError("州使用批准的两位代码")
    elif value not in {r["product_category_name"] for r in rows(IMPORT,"dim_product.csv") if r["product_category_name"]}:
        raise CheckError("品类需使用已批准葡语代码")
    if dim in ("category","seller_state") and metric not in ("gmv","units","sellers","products"):
        raise CheckError("商品或商家维度仅支持明细域金额与计数，避免订单重复")
    if dim=="customer_state" and SCOPES[metric][0]=="fct_order_items":
        raise CheckError("客户州暂只提供订单域指标")

def target_table(metric,dim):
    if dim in ("category","seller_state"):
        return "fct_order_items"
    return SCOPES[metric][0]

def snapshot_value(metric,lo,hi,dim,value):
    validate_scope(metric,dim,value)
    table=target_table(metric,dim)
    col,dimtable=ROLES[dim]
    file=table+".csv"
    lookup={}
    deps=[IMPORT/file]
    if dimtable:
        key="seller_id" if dimtable=="dim_seller" else "product_id"
        lookup={r[key]:r[col] for r in rows(IMPORT,dimtable+".csv")}
        deps.append(IMPORT/(dimtable+".csv"))
    n=0
    amount=D(0)
    seen=set()
    for r in rows(IMPORT,file):
        if not lo<=r["date_key"]<hi or (metric!="orders" and r["is_effective"]!="1"):
            continue
        found=lookup.get(r[key]) if dimtable else r.get(col)
        if dim!="all" and found!=value:
            continue
        n+=1
        if metric=="gmv":
            amount+=D(r["price" if table=="fct_order_items" else "price_total"] or 0)
        if metric in ("consumers","sellers","products"):
            seen.add(r[dict(consumers="customer_unique_id",sellers="seller_id",products="product_id")[metric]])
    return (amount if metric=="gmv" else len(seen-{""}) if metric in ("consumers","sellers","products") else n), deps

def month_shift(day,n):
    y,m=divmod(day.year*12+day.month-1+n,12)
    return date(y,m+1,1)

def query(metric,start,end,dimension="all",value="",comparison="none"):
    lo,hi=parsed(start),parsed(end)
    if not MIN_DAY<=lo<hi<=MAX_DAY:
        raise CheckError("仅支持主期间 2017-02-01 至 2018-08-01 的左闭右开区间")
    choose(comparison,("none","yoy","mom"),"对照")
    current,files=snapshot_value(metric,start,end,dimension,value)
    output={"value":current,"unit":"BRL" if metric=="gmv" else "计数","metric":metric,"dimension":dimension,"dimension_value":value}
    if comparison!="none":
        if lo.day!=1 or hi.day!=1 or (comparison=="mom" and month_shift(lo,1)!=hi):
            raise CheckError("同比需整月区间，环比需一个自然月")
        shift=-12 if comparison=="yoy" else -1
        a,b=month_shift(lo,shift),month_shift(hi,shift)
        if a<MIN_DAY:
            raise CheckError("对照落在主期间之前，不能提供同口径增速")
        prior,_=snapshot_value(metric,str(a),str(b),dimension,value)
        output.update(base=prior,base_period=[str(a),str(b)],growth=(current-prior)/prior if prior else None)
    return result("A07_METRIC", [start,end],output,DEFINITIONS[metric][1],
                  "使用经核验的Phase06本机分析层投影。同比与环比只采用主期间内的可比月份。",*files)


def group(folder,file,**criteria):
    return [r for r in rows(folder,file) if all(r.get(k)==str(v) for k,v in criteria.items())]

def drivers(side="consumer",comparison="main_yoy"):
    choose(side,("consumer","seller","volume_price"),"视角")
    choose(comparison,("main_yoy","sensitivity_yoy"),"对照")
    file="gmv_attribution.csv"
    selected=group(B1,file,side=side,comparison=comparison)
    delta=D(selected[0]["delta_gmv"])
    if abs(sum(D(r["contribution"]) for r in selected)-delta)>D(".01"):
        raise CheckError("归因未对账")
    return result("S02_CHECK",comparison,{"delta_gmv":delta,"factors":selected},"消费者采用Shapley，其余对称分解。",
                  "每种视角单独对账。数学分解与因果效应不同。",B1/file)

def seller(view="flow",comparison="core",cutoff="2018-04-01",window=90):
    period=comparison
    if view=="flow":
        choose(comparison,("core","sensitivity","interior"),"对照")
        file,q,folder="seller_window_sensitivity.csv","S07_FLOW",B2
        data=group(folder,file,comparison=comparison)
    elif view=="risk":
        file,q,folder="phase05_baseline.csv","S05_BASELINE",B5
        period=cutoff
        data=[r for r in group(folder,file,cutoff=cutoff,source="mysql_fact_verified") if r["profile"] in ("risk","eligible")]
    elif view=="window":
        file,q,folder="S03_window_totals.csv","S03_WINDOW",B1
        period=f"主期间入组/{window}日"
        data=group(folder,file,window_days=choose(window,(30,60,90),"观察窗"))
    else:
        options={"paired":(B2,"paired_seller_drivers.csv","S07_PAIRED"),
                 "gap":(B2,"reactivated_gap_profile.csv","S07_GAP"),
                 "concentration":(B1,"S03_DIST.csv","S03_DIST")}
        folder,file,q=options[choose(view,options,"商家视图")]
        data=list(rows(folder,file))
    if not data:
        raise CheckError("无已验收的商家分组")
    return result(q,period,data,"商家粒度，按固定比较窗口或截点出样。",
                  "恢复交易为历史分类；截点人群不能跨期相加，自然交易率不代表运营召回。",folder/file)

def customer(window=90,cohort="all",view="repeat"):
    choose(view,("repeat","frequency","value"),"消费者视图")
    if view!="repeat":
        file,q=("S04_FREQUENCY.csv","S04_FREQUENCY") if view=="frequency" else ("S04_VALUE.csv","S04_VALUE")
        return result(q,"2017-02 至 2018-07",list(rows(B1,file)),
                      "消费者按跨订单标识去重，保留历史频次及交易金额。",
                      "历史交易金额不能当成未来 LTV，也无法反推利润。",B1/file)
    file="S04_cohort_rates.csv"
    selected=[r for r in group(B1,file,window_days=choose(window,(30,60,90),"观察窗")) if cohort in ("all",r["cohort_month"])]
    if not selected:
        raise CheckError("无已验收消费者同期群")
    counts={k:sum(int(r[k]) for r in selected) for k in ("repeat_entities","mature_entities","excluded_entities")}
    n=counts["mature_entities"]
    return result("S04_WINDOW",[cohort,window],{**counts,"rate":D(counts["repeat_entities"])/n if n else None},
                  DEFINITIONS["repeat"][1],"仅适用于已观测交易消费者，历史价值不等于未来LTV。",B1/file)

def category(code="all",view="growth"):
    options={"growth":(B1,"category_growth.csv","S05_CATEGORY"),"focus":(B2,"focus_category.csv","S07_CATEGORY"),
             "flow":(B2,"focus_category_flow.csv","S07_CATEGORY")}
    folder,file,q=options[choose(view,options,"品类视图")]
    selected=[r for r in rows(folder,file) if code=="all" or code in (r.get("category_code"),r.get("category_english"))]
    if not selected:
        raise CheckError("无已验收品类")
    selected.sort(key=lambda r:abs(D(r.get("delta_gmv") or r.get("gmv") or 0)),reverse=True)
    return result(q,"两年2—7月",selected[:10],"保留未知品类，使用成交金额和成交主体。",
                  "最多10组。非可加去重实体，成交代理不覆盖库存和潜在需求。",folder/file)

def fulfillment(view="timely",period="main",field="transit"):
    choose(period,("base","current","main"),"期间")
    choose(view,("timely","duration","association"),"视图")
    if view=="timely":
        file,q="service_rates.csv","S06_SERVICE"
        values=group(B2,file,period_id=period,scope="overall")[0]
    elif view=="duration":
        file,q="duration_metrics.csv","S06_DURATION"
        values=group(B2,file,period_id=period,scope="overall",metric=choose(field,
                  ("approval","post_approval","pre_ship","transit","end_to_end"),"阶段"))[0]
    else:
        period="主期间成熟90日"
        file,q="repeat_contrasts.csv","S06_REPEAT"
        values=group(B2,file,window_days=90,exposure="on_time")
    return result(q,period,values,"各阶段独立出样，分位数不跨组平均。",
                  "关联非因果，送达时点不同造成剩余观察时长不同。",B2/file)

def strategy(case="中性",lift_pp=None,fee_pct=None):
    cases,trial=workbook_values()
    choose(case,("悲观","中性","乐观"),"情景")
    x={k:D(v) for k,v in next(r for r in cases if r["scenario"]==case).items() if k!="scenario"}
    for key,val in (("lift",lift_pp),("fee",fee_pct)):
        if val is not None:
            try:
                if not re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,8})?",str(val)):
                    raise CheckError("策略参数使用普通非负十进制数")
                adjusted=D(str(val))/100
            except InvalidOperation:
                raise CheckError("策略参数必须为数值")
            if not adjusted.is_finite() or not 0<=adjusted<=1:
                raise CheckError("百分点或费率越界")
            x[key]=adjusted
    file="phase05_baseline.csv"
    r=group(B5,file,profile="eligible",cutoff="2018-04-01",source="mysql_fact_verified")[0]
    p=D(r["natural_rate"])
    if p+x["lift"]>1:
        raise CheckError("基线概率加净提升超过100%")
    covered=D(r["sellers"])*x["coverage"]
    base=covered*D(r["mean_future_gmv_if_active"])*x["gmv_multiplier"]*(1-x["substitution"])
    inc=base*x["lift"]
    income=inc*x["fee"]
    cost=x["fixed"]+covered*x["unit"]+x["other"]
    net=income*x["margin"]-cost
    divisor=base*x["fee"]*x["margin"]
    be=cost/divisor if cost and divisor else None
    return result("P05_SIM","2018-04-01截点/90日",
                  {"case":case,"assumptions":x,"incremental_gmv":inc,"income":income,"cost":cost,
                   "net":net,"roi":net/cost if cost else None,"break_even":be,
                   "feasible":bool(be is not None and p+be<=1),"trial":trial},
                  "净提升按绝对百分点，条件GMV扣替代，利润率反映相关可变成本。",
                  "真实策略效果和投入待试点。",ROOT/"outputs/phase05/Olist_Phase05_Value_Model.xlsx",B5/file,
                  source="历史基准 + 情景假设")

TOOLS={"get_metric_definition":metric_definition,"get_schema":schema,"check_data_capability":capability,
       "query_business_metric":query,"analyze_gmv_drivers":drivers,"analyze_seller_value":seller,
       "analyze_customer_value":customer,"analyze_category":category,"analyze_fulfillment":fulfillment,
       "simulate_strategy_value":strategy}

def call(tool,args):
    from inspect import signature as parameters
    if not isinstance(tool,str) or tool not in TOOLS or not isinstance(args,dict):
        return {"status":"rejected","reason":"仅接受批准的具名聚合工具。"}
    fn=TOOLS[tool]
    try:
        parameters(fn).bind(**args)
        return fn(**args)
    except (TypeError,CheckError) as error:
        return {"status":"rejected","reason":str(error)}
    except (OSError,KeyError,ValueError,StopIteration,IndexError):
        return {"status":"source_error","reason":"本机证据缺失或未验收。"}
