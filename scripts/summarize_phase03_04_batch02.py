"""第二批统计及交叉核验。只消费本机已保存的聚合 CSV。"""
from array import array
from collections import defaultdict
from fractions import Fraction
from math import erfc, sqrt
from pathlib import Path

from summarize_phase03_04 import display, f, percent, ratio, read, require, shapley, write

FIRST = Path(__file__).resolve().parents[1] / ".olist-local" / "phase03_04" / "20261206_221212_629518"
GROUPS = {
    "on_time": ("on_time", "late"),
    "duration_14d": ("up_to_14d", "over_14d"),
    "rating_1_2": ("other_rated", "low"),
    "first_category": ("health_beauty", "watches_gifts"),
}
SEGMENTS = {"continuous":"持续交易","new_observed":"新增交易",
            "reactivated":"恢复交易","inactive_current":"本期未交易"}


def integer(row, key):
    return int(row[key] or 0)


def wilson(x, n):
    if not n:
        return (None, None)
    z = 1.959963984540054
    p = x/n
    factor = 1 + z*z/n
    middle = (p + z*z/(2*n))/factor
    width = z*sqrt(p*(1-p)/n + z*z/(4*n*n))/factor
    return max(0, middle-width), min(1, middle+width)


def share_fields(prefix, x, n):
    lo, hi = wilson(x,n)
    return {prefix: x/n if n else None, prefix+"_ci_low":lo, prefix+"_ci_high":hi}


def contrast(rows, groups, outcome):
    # 使用两组均有成熟样本的月份，以合并人数作为同一组月度权重。
    months = defaultdict(dict)
    for row in rows:
        if row["exposure_group"] in groups and integer(row,"mature_n"):
            months[row["cohort_month"]][row["exposure_group"]] = row
    pairs = [(by[groups[0]],by[groups[1]]) for by in months.values() if set(by)==set(groups)]
    size = [sum(integer(p[j],"mature_n") for p in pairs) for j in (0,1)]
    events = [sum(integer(p[j],outcome) for p in pairs) for j in (0,1)]
    total = sum(size)
    adjusted = [0.0,0.0]
    score = variance = sampling = 0.0
    for a,b in pairs:
        n0,n1 = (integer(r,"mature_n") for r in (a,b))
        e0,e1 = (integer(r,outcome) for r in (a,b))
        n, e = n0+n1,e0+e1
        w = n/total
        p0,p1 = e0/n0,e1/n1
        adjusted[0] += w*p0
        adjusted[1] += w*p1
        sampling += w*w*(p0*(1-p0)/n0 + p1*(1-p1)/n1)
        score += e0 - n0*e/n
        variance += n0*n1*e*(n-e)/(n*n*(n-1))
    enough = len(pairs)>=2 and min(events)>=10 and min(size[j]-events[j] for j in (0,1))>=10 and variance>0
    difference = adjusted[0]-adjusted[1] if total else None
    out = {"common_months":len(pairs),"group_a":groups[0],"group_b":groups[1],
           "n_a":size[0],"n_b":size[1],"events_a":events[0],"events_b":events[1],
           **share_fields("crude_a",events[0],size[0]),**share_fields("crude_b",events[1],size[1]),
           "standardized_a":adjusted[0] if total else None,
           "standardized_b":adjusted[1] if total else None,"standardized_difference":difference,
           "difference_ci_low":max(-1,difference-1.96*sqrt(sampling)) if enough else None,
           "difference_ci_high":min(1,difference+1.96*sqrt(sampling)) if enough else None,
           "cmh_p":erfc(abs(score)/sqrt(2*variance)) if enough else None,"bh_q":None}
    return out


def repetition(folder):
    rows = read(folder,"S06_REPEAT")
    key_fields = ("cohort_month","window_days")
    original = {tuple(r[k] for k in key_fields):r for r in read(FIRST,"S04_WINDOW")}
    blocks = defaultdict(list)
    for r in rows:
        key = tuple(r[k] for k in key_fields)
        blocks[key,r["exposure"]].append(r)
        require(integer(r,"review_mismatch")==0,"S06 D7评分复核")
        n,x = integer(r,"mature_n"),integer(r,"repeat_n")
        require(0<=integer(r,"after_exposure_n")<=x<=n<=integer(r,"cohort_n"),"S06 复购计数界")
        require(integer(r,"before_or_at_exposure_n")<=x,"S06 事件时间界")
    for (key,exposure), group in blocks.items():
        old = original[key]
        for left,right in (("cohort_n","cohort_entities"),("mature_n","mature_entities"),("repeat_n","repeat_entities")):
            require(sum(integer(r,left) for r in group)==integer(old,right),f"{key} {exposure} D10 对账")
    require(len(blocks)==len(original)*5,"S06 队列齐全")
    output = [{**r, **share_fields("raw_rate",integer(r,"repeat_n"),integer(r,"mature_n")),
                **share_fields("after_rate",integer(r,"after_exposure_n"),integer(r,"mature_n"))} for r in rows]
    write(folder,"repeat_by_cohort",output)
    contrasts=[]
    for n in (30,60,90):
        for exposure, groups in GROUPS.items():
            selected=[r for r in rows if int(r["window_days"])==n and r["exposure"]==exposure]
            outcomes=("repeat_n",) if exposure=="first_category" else ("repeat_n","after_exposure_n")
            for outcome in outcomes:
                contrasts.append(dict(window_days=n,exposure=exposure,outcome=outcome,
                                      **contrast(selected,groups,outcome)))
    tests=sorted((r for r in contrasts if r["cmh_p"] is not None),key=lambda r:r["cmh_p"])
    q=1.0
    for i,row in reversed(list(enumerate(tests,1))):
        q=min(q,row["cmh_p"]*len(tests)/i)
        row["bh_q"]=q
    write(folder,"repeat_contrasts",contrasts)
    return contrasts



DURATION_FIELDS = ("approval", "post_approval", "pre_ship", "transit", "end_to_end")
FOCUS_CATEGORY = {"watches_gifts", "health_beauty", "sports_leisure", "bed_bath_table", "computers_accessories"}


def durations_from_orders(rows):
    """逐订单投影在本机分组，保留精确最近秩分位数。"""
    buckets = {}
    for row in rows:
        day = row["date_key"]
        scopes = [("overall", "all"), ("customer_state", row["customer_state"] or "unknown")]
        if integer(row, "seller_n") == 1:
            scopes.append(("seller_state", row["seller_state"] or "unknown"))
            if integer(row, "category_n") == 1 and row["category_english"] in FOCUS_CATEGORY:
                scopes.append(("category_single", row["category_code"]))
        group_keys = [("main", scope, key) for scope, key in scopes]
        group_keys.append(("main", "month", day[:7] + "-01"))
        side = ("base" if "2017-02-01" <= day < "2017-08-01" else
                "current" if "2018-02-01" <= day < "2018-08-01" else None)
        if side:
            group_keys.extend((side, scope, key) for scope, key in scopes)
        for key in group_keys:
            if key not in buckets:
                category = row["category_english"] if key[1] == "category_single" else None
                buckets[key] = (category, {metric: [array("q"), 0, 0] for metric in DURATION_FIELDS})
            for metric, entry in buckets[key][1].items():
                seconds = row[metric + "_seconds"]
                if seconds != "":
                    entry[0].append(int(seconds))
                entry[1] += integer(row, metric + "_negative")
                entry[2] += integer(row, metric + "_missing")
    output = []
    for (period_id, scope, key), (category, metrics) in sorted(buckets.items()):
        for metric, (values, negative, missing) in metrics.items():
            ordered = sorted(values)
            n = len(ordered)
            output.append(dict(period_id=period_id, scope=scope, dimension_key=key,
                               category_english=category, metric=metric,
                               eligible_orders=n+negative+missing, valid_orders=n,
                               negative_orders=negative, missing_orders=missing,
                               excluded_orders=negative+missing,
                               mean_seconds=display(Fraction(sum(values), n)) if n else None,
                               **{f"p{c}_seconds":ordered[(n*c+99)//100-1] if n else None
                                  for c in (50,90,95)}))
    return output


def fulfillment(folder):
    duration=durations_from_orders(read(folder,"S06_DURATION"))
    service=read(folder,"S06_SERVICE")
    periods={r["period_id"]:r for r in read(FIRST,"S01_PERIOD")}
    by={(r["period_id"],r["scope"],r["dimension_key"]):r for r in service}
    for pid,old in (("main","main"),("base","yoy_base"),("current","yoy_current")):
        r=by[pid,"overall","all"]
        require(integer(r,"orders")==integer(periods[old],"placed_orders"),f"{pid} 履约总体覆盖")
        require(integer(r,"delivered_orders")==integer(periods[old],"effective_orders"),f"{pid} 送达数")
    out=[]
    for r in service:
        require(sum(integer(r,f"score_{i}") for i in range(1,6))==integer(r,"scored_orders"),"评分分布")
        require(integer(r,"score_1")+integer(r,"score_2")==integer(r,"score_1_2"),"低分对账")
        timely,delivered=integer(r,"timely_denominator"),integer(r,"delivered_orders")
        require(integer(r,"timely_orders")<=timely<=delivered,"及时率有效分母")
        n=integer(r,"orders")
        require(integer(r,"scored_orders")<=integer(r,"reviewed_orders")<=n,"评价覆盖分母")
        out.append({**r,"timeliness_excluded":delivered-timely,
                    **share_fields("on_time_rate",integer(r,"timely_orders"),timely),
                    **share_fields("review_coverage",integer(r,"reviewed_orders"),n),
                    **share_fields("score_coverage",integer(r,"scored_orders"),n),
                    **share_fields("low_score_rate",integer(r,"score_1_2"),integer(r,"scored_orders"))})
    write(folder,"service_rates",out)
    for r in duration:
        n, v, x=(integer(r,k) for k in ("eligible_orders","valid_orders","excluded_orders"))
        require(v+x==n and integer(r,"negative_orders")+integer(r,"missing_orders")==x,"时长排除核验")
        require(n==integer(by[r["period_id"],r["scope"],r["dimension_key"]],"orders"),"时长总体分母")
        if v:
            require(0<=integer(r,"p50_seconds")<=integer(r,"p90_seconds")<=integer(r,"p95_seconds"),"时长分位")
    require(len(duration)==5*len(service), "D6 number of dimension groups")
    write(folder,"duration_metrics",duration)
    return duration,out


def partition_sum(rows, fields):
    return {key: sum(f(r,key) if r[key] else Fraction(0) for r in rows) for key in fields}


def seller_analysis(folder):
    flow=read(folder,"S07_FLOW")
    first={r["segment"]:r for r in read(FIRST,"seller_flow")}
    periods={r["period_id"]:r for r in read(FIRST,"S01_PERIOD")}
    fields=("sellers","base_sellers","current_sellers","base_gmv","current_gmv")
    flow_out=[]
    for comp in ("core","sensitivity","interior"):
        included=[r for r in flow if r["comparison"]==comp]
        require({r["segment"] for r in included}==set(SEGMENTS),f"{comp} 四类覆盖")
        total=partition_sum(included,fields)
        delta=total["current_gmv"]-total["base_gmv"]
        for r in included:
            if comp=="core":
                require(all(f(r,k)==f(first[r["segment"]],k) for k in fields),"原四类核验")
            gain = f(r,"current_gmv")-f(r,"base_gmv")
            flow_out.append({**r,"delta_gmv":display(gain,2),"contribution_share":display(ratio(gain,delta))})
        if comp!="interior":
            for p in ("base","current"):
                row=periods[("yoy_" if comp=="core" else "sensitivity_")+p]
                require(total[p+"_gmv"]==f(row,"gmv") and total[p+"_sellers"]==f(row,"trading_sellers"),
                        f"{comp} 期间核验")
    write(folder,"seller_window_sensitivity",flow_out)
    gaps=read(folder,"S07_GAP")
    streaks=read(folder,"S07_STREAK")
    target=first["reactivated"]
    for data in (gaps,streaks):
        require(sum(f(r,"sellers") for r in data)==f(target,"sellers") and
                sum(f(r,"gmv") for r in data)==f(target,"current_gmv"),"恢复商家覆盖")
    weighted=sorted(integer(r,"gap_days") for r in gaps for _ in range(integer(r,"sellers")))
    cuts=[weighted[(len(weighted)*j+3)//4-1] for j in (1,2,3)]
    bins=defaultdict(list)
    for r in gaps:
        day=integer(r,"gap_days")
        interval=sum(day>c for c in cuts)
        bins[interval,int(integer(r,"bridge_months")>0)].append(r)
    gaps_out=[]
    for (interval,active), bucket in sorted(bins.items()):
        total=partition_sum(bucket,("sellers","gmv","current_orders","current_item_rows","mature_90","repeat_90"))
        require(total["repeat_90"]<=total["mature_90"]<=total["sellers"],"恢复商家90日核验")
        gaps_out.append({"gap_band_index":interval,"bridge_active":active,
                         "q25_days":cuts[0],"q50_days":cuts[1],"q75_days":cuts[2],
                         **{k:display(v,2 if k=="gmv" else 0) for k,v in total.items()},
                         "delta_gmv":display(total["gmv"],2),
                         "avg_orders_per_seller":display(ratio(total["current_orders"],total["sellers"])),
                         "avg_gmv_per_seller":display(ratio(total["gmv"],total["sellers"])),
                         "mean_seller_order_amount":display(ratio(total["gmv"],total["current_orders"])),
                         **share_fields("repeat_90_rate",int(total["repeat_90"]),int(total["mature_90"]))})
    write(folder,"reactivated_gap_profile",gaps_out)
    paired=read(folder,"S07_PAIRED")
    require(sum(f(r,"sellers") for r in paired)==f(first["continuous"],"sellers"),"持续商家覆盖")
    mix=read(folder,"S07_MIX")
    paired_out=[]
    for r in paired:
        base,current=(f(r,k) for k in ("base_gmv","current_gmv"))
        q0,q1=(f(r,k) for k in ("base_units","current_units"))
        pieces=shapley([q0,base/q0],[q1,current/q1])
        require(sum(pieces)==current-base,"持续商家量价对账")
        for side,amount in (("base",base),("current",current)):
            require(sum(f(m,"gmv") for m in mix if m["period_id"]==side and m["segment"]==r["segment"])==amount,
                    f"{side} 持续商家品类对账")
        paired_out.append({**r,"delta_gmv":display(current-base,2),
                          "quantity_effect":display(pieces[0],2),"unit_price_effect":display(pieces[1],2),
                          "base_unit_price":display(base/q0),"current_unit_price":display(current/q1),
                          "base_seller_order_amount":display(base/f(r,"base_orders")),
                          "current_seller_order_amount":display(current/f(r,"current_orders"))})
    require(integer(next(r for r in paired if r["segment"]=="declining"),"sellers")==239,"下降组覆盖")
    write(folder,"paired_seller_drivers",paired_out)
    return flow_out,gaps_out,paired_out


def category_analysis(folder):
    baseline={(r["period_id"],r["category_english"]):r for r in read(FIRST,"S05_CATEGORY")}
    raw=read(folder,"S07_CATEGORY")
    output=[]
    for r in raw:
        key=r["period_id"],r["category_english"]
        reference=baseline[key]
        require(f(r,"gmv")==f(reference,"gmv") and f(r,"item_rows")==f(reference,"units_sold")
                and f(r,"sellers")==f(reference,"sellers"),f"{key} 品类基准")
        require(sum(f(r,k+"_gmv") for k in SEGMENTS)==f(r,"gmv") and
                sum(f(r,k+"_sellers") for k in SEGMENTS)==f(r,"sellers"),"品类商家流转对账")
        output.append({**r,"consumers":reference["customers"],"sold_products":reference["products"],
                       "units_per_seller":reference["units_per_seller"],
                       "units_per_product":reference["units_per_product"],
                       "consumers_per_seller":reference["customers_per_seller"],
                       "unit_price":display(f(r,"gmv")/f(r,"item_rows")),
                       "top1_share":display(f(r,"top1_gmv")/f(r,"gmv")),
                       "top5_share":display(f(r,"top5_gmv")/f(r,"gmv")),
                       "top_decile_share":display(f(r,"top_decile_gmv")/f(r,"gmv"))})
    write(folder,"focus_category",output)
    changes=[]
    for category in sorted({r["category_english"] for r in output}):
        base,current=(next(r for r in output if r["category_english"]==category and r["period_id"]==p)
                      for p in ("base","current"))
        for group in SEGMENTS:
            g0,g1=(f(r,group+"_gmv") for r in (base,current))
            changes.append(dict(category_english=category,segment=group,base_gmv=display(g0,2),
                                current_gmv=display(g1,2),delta_gmv=display(g1-g0,2)))
    write(folder,"focus_category_flow",changes)
    return output


def pct(x, n=1):
    return "—" if x is None or x == "" else percent(Fraction(str(x))/Fraction(str(n))) if n else "—"


def money(x):
    return f"{float(x):,.2f}"


def report(folder,durations,service,contrasts,flow,gaps,paired,categories):
    lines=["# Phase 03—04 第二批经营分析与阶段验收","",
           f"本机批次 {folder.name}。金额单位为 BRL。首批实测见 项目文档 PHASE_03_04_BATCH01_REPORT.md。"
           "核心同比为两年 02—07 月，主分析期为 2017-02 至 2018-07。","",
           "## 经营主线和窗口稳健性","",
           "第一批查得 GMV 同比增长 134.42%，消费者侧主要来自成交消费者规模，商家侧主要来自成交商家数。"
           "第二批用同一基准检查恢复交易、持续商家内部变化、履约差异及复购证据。","",
           "| 窗口 | 商家组 | 商家数 | 基期 GMV | 本期 GMV | 净增量 | 占当期增量 |",
           "|---|---|---:|---:|---:|---:|---:|"]
    labels={"core":"02—07","sensitivity":"01—08","interior":"03—07"}
    for r in flow:
        lines.append(f"| {labels[r['comparison']]} | {SEGMENTS[r['segment']]} | {r['sellers']} | {r['base_gmv']} | "
                     f"{r['current_gmv']} | {r['delta_gmv']} | {pct(r['contribution_share'])} |")
    lines += ["","证据为 S07_FLOW 与 seller_window_sensitivity.csv。01—08 对照包含可能受采集边界影响的月份。"
              "03—07 是样本窗口敏感性。分类对窗口变化敏感，未交易仅表示该窗口无有效交易。","",
              "### 恢复交易商家的间隔与持续性",""]
    active=sum(integer(r,"sellers") for r in gaps if r["bridge_active"])
    recovered = sum(integer(r,"sellers") for r in gaps)
    lines.append(f"{recovered} 家中有 {active} 家在 2017-08 至 2018-01 已交易，"
                 f"{recovered-active} 家在间隔期无观测交易。"
                 "间隔期活跃表明同比类别与选窗有关，是否存在较长观测间断应进一步看末笔至首笔的天数。"
                 f"首笔本期交易距前一笔的 Q25、Q50、Q75 分别为 {gaps[0]['q25_days']}、{gaps[0]['q50_days']}、{gaps[0]['q75_days']} 天。"
                 "用这些分位数形成候选分段，间隔恰等于阈值归入较低档。")
    lines += ["","| 间隔档 | 间隔期成交 | 商家 | GMV/净增量 | 成熟商家 | 90 日跨日再次交易 |",
              "|---|---|---:|---:|---:|---:|"]
    for r in gaps:
        lines.append(f"| {r['gap_band_index']+1} | {'有' if r['bridge_active'] else '无'} | {r['sellers']} | {r['gmv']} | "
                     f"{r['mature_90']} | {pct(r['repeat_90_rate'])} |")
    lines += ["","90 日以本期首次交易为起点，成熟截止 2018-07-31，用于恢复组持续性描述。可观测的历史中断迹象不等同于流失。"
              "起始交易月、最后交易月、间隔期活跃月数与连续交易月份分别见 S07_GAP、S07_STREAK。","",
              "### 持续交易商家内部差异","",
              "| 本期变化 | 商家 | 基期产出中位 | 基期平均年龄（日） | 基期→本期订单 | 件数贡献 | 件均金额贡献 |",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for r in paired:
        lines.append(f"| {r['segment']} | {r['sellers']} | {r['median_base_gmv']} | {r['avg_base_age_days']} | "
                     f"{r['base_orders']}→{r['current_orders']} | {r['quantity_effect']} | {r['unit_price_effect']} |")
    declines=next(r for r in paired if r["segment"]=="declining")
    mix=read(folder,"S07_MIX")
    for kind in ("declining","growing"):
        top=sorted((r for r in mix if r["segment"]==kind and r["period_id"]=="base"),
                   key=lambda r:f(r,"gmv"),reverse=True)[:3]
        lines.append(f"基期 {kind} 组 GMV 前三品类为 "+ "、".join(r["category_english"] or r["category_code"] or "未知" for r in top)+"。")
    lines += ["","用基期特征描述本期已发生的分组差异。下降标签依赖本期实绩，部署时应重新设置历史观察期和后续验证期。"
              "数量与件均价格分解解释数学变化，证据为 S07_PAIRED、S07_MIX、paired_seller_drivers.csv。","",
              "## 履约与评价","",
              "| 期间 | 时长 | 有效/总体 | 缺端点 | 负间隔 | 均值（小时） | P50 | P90 | P95 |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in durations:
        if r["scope"]=="overall":
            hours=[f"{float(r[key])/3600:.2f}" for key in ("mean_seconds","p50_seconds","p90_seconds","p95_seconds")]
            lines.append(f"| {r['period_id']} | {r['metric']} | {r['valid_orders']}/{r['eligible_orders']} | {r['missing_orders']} | "
                         f"{r['negative_orders']} | "+" | ".join(hours)+" |")
    lines += ["","| 期间 | 及时送达 | 有记录评价覆盖 | 有效评分覆盖 | 平均分 | 1—2 分占有效评分 |",
              "|---|---:|---:|---:|---:|---:|"]
    for r in service:
        if r["scope"]=="overall":
            lines.append(f"| {r['period_id']} | {pct(r['on_time_rate'])} ({r['timely_orders']}/{r['timely_denominator']}) | "
                         f"{pct(r['review_coverage'])} | {pct(r['score_coverage'])} | {r['mean_score']} | {pct(r['low_score_rate'])} |")
    for dim in ("month","customer_state","seller_state"):
        eligible=[r for r in service if r["scope"]==dim and r["period_id"]=="main" and integer(r,"timely_denominator")>=200]
        if eligible:
            lo,hi=min(eligible,key=lambda r:r["on_time_rate"]),max(eligible,key=lambda r:r["on_time_rate"])
            lines.append(f"主期间 {dim} 中，及时率有效分母至少 200 的分组范围为 "
                         f"{lo['dimension_key']} {pct(lo['on_time_rate'])}（{lo['timely_denominator']}）至 "
                         f"{hi['dimension_key']} {pct(hi['on_time_rate'])}（{hi['timely_denominator']}）。")
    lines += ["","时长按 D6 独立出样。消费者州使用订单地址，商家州仅单商家订单，品类要求单商家且单品类。"
              "这些为定位线索，缺少包裹和责任主体信息。评分使用 D7 最近有效作答，1—2 分为本批探索性低分定义。"
              "证据为 S06_DURATION、S06_SERVICE、service_rates.csv。","",
              "### 体验与成交后的跨日再购买","",
              "| 比较 | 结果 | 同月数 | A 事件/人数 | B 事件/人数 | 月份标准化差异 A−B | BH q |",
              "|---|---|---:|---:|---:|---:|---:|"]
    for r in contrasts:
        if r["window_days"]==90:
            effect=pct(r["standardized_difference"])
            interval=f"（{pct(r['difference_ci_low'])} 至 {pct(r['difference_ci_high'])}）" if r["difference_ci_low"] is not None else ""
            q="—" if r["bh_q"] is None else f"{r['bh_q']:.3g}"
            lines.append(f"| {r['group_a']} / {r['group_b']} | {r['outcome']} | {r['common_months']} | {r['events_a']}/{r['n_a']} | "
                         f"{r['events_b']}/{r['n_b']} | {effect}{interval} | {q} |")
    lines += ["","表内为 90 日结果。30/60/90 日指标在 repeat_by_cohort.csv 和 repeat_contrasts.csv，"
              "含组内 Wilson 95% 区间、月份标准化差异的近似区间和样本充分时的分层 CMH 检验及 BH 调整。"
              "复购以同一成熟订单自然日窗口衡量。送达或作答晚于窗口、缺失或时序非法归入未观测。"
              "after_exposure_n 只纳入实际事件时间之后的购买，仍沿用原下单日窗口终点，越晚暴露的对象剩余可观察时间越短。"
              "普通重复购买组差异不作为体验影响证据，事件后结果也仅描述历史关联。评价自选择及商品组合会影响比较。"
              "14 天是描述性时长分界，未建立新的送达后窗口或因果模型。","",
              "## 钟表礼品与健康美容","",
              "| 品类/期间 | GMV | 商家 | 平均/中位商家 GMV | Top 5 占比 | HHI | 及时率（单商家单品类） | 低分占比 |",
              "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in categories:
        hit=next((a for a in service if a["scope"]=="category_single" and a["period_id"]==r["period_id"]
                 and a["category_english"]==r["category_english"]),None)
        lines.append(f"| {r['category_english']} / {r['period_id']} | {r['gmv']} | {r['sellers']} | "
                     f"{money(r['average_seller_gmv'])} / {money(r['median_seller_gmv'])} | {pct(r['top5_share'])} | {r['seller_hhi']} | "
                     f"{pct(hit['on_time_rate']) if hit else '—'} | {pct(hit['low_score_rate']) if hit else '—'} |")
    lines += ["","两类的件数、件均金额、成交商品及消费者、成交侧供需代理和全平台流转类别贡献见 focus_category.csv。"
              "可比的首单跨日复购比较见上表 first_category。成交侧指标受商品组合、价格与样本限制。","",
              "## 策略筛选与 Phase 05 交接","",
              "| 方向 | 数据依据与目标对象 | 干预及验证 | 评估 |","|---|---|---|---|",
              f"| A 商家持续性 | 556 家历史恢复组，按间隔及成熟持续性分层 | 试验分层触达、运营提醒或工具支持。需商家触达权限及历史时点可识别名单。按商家随机或分层留组，核对 90 日有效交易与增量 GMV。触达、运营和补贴为候选成本。 | 优先。规模和交易基线可观测，实际覆盖与响应待试验。 |",
              f"| B 持续商家改善 | {declines['sellers']} 家历史下降，基期/本期 GMV {declines['base_gmv']}/{declines['current_gmv']} | 依据已知历史识别低产出或产出走弱商家，试验诊断和选品建议。需诊断资源与商家配合，控制自然回弹、品类和季节性。 | 次优候选。交易量价有量化依据，须先建立可部署名单。 |",
              "| C 品类结构 | 钟表礼品和健康美容，见品类供给代理分布 | 优先补充在售、库存和流量证据，再验证供给干预。拓商与商品运营需要负责团队及成本数据。 | 先调研，成交集中度无法直接给出增供效果。 |",
              "| D 履约体验 | 订单阶段差异与复购关联，见 S06 | 定位异常环节后需包裹级与责任方数据，再用分组试验考察时效、低分及复购。涉及履约系统、商家或物流方权限。 | 优先诊断，暂缓归因收益。 |","",
              "Phase 05 先测算 A，B 在名单可前置验证后列为备选。baseline_inputs.csv 保存历史覆盖基数、金额、交易频次和持续率。"
              "当前 556 家历史组只用于回看。实际可触达资格需在干预前依据已知的交易间隔定义。候选增量 GMV＝可触达商家量×相对对照的增量交易概率×条件平均有效订单数×订单商品金额，"
              "也可用实验组与对照组的平均商家 GMV 差乘覆盖量。需检查替代交易和自然回流。策略响应、佣金、真实收入、利润率和成本待外部数据或情景设定。","",
              "## 验收","",
              "商家四类、品类汇总、双事实已验收指标、评分分布、每项时长排除及第一批 D10 同期群均完成对照。"
              "全部结果并列保存口径和结构化证据。第一批编号 S01—S05，第二批编号 S06_DURATION、S06_SERVICE、S06_REPEAT、S07_FLOW、S07_GAP、S07_STREAK、S07_PAIRED、S07_MIX、S07_CATEGORY。"]
    path=folder/"REPORT.md"
    tmp=path.with_suffix(".part")
    tmp.write_text("\n".join(lines)+"\n",encoding="utf-8")
    tmp.replace(path)


def summarize(folder):
    durations, service=fulfillment(folder)
    contrasts=repetition(folder)
    flow,gaps,paired=seller_analysis(folder)
    categories=category_analysis(folder)
    totals=partition_sum(gaps,("sellers","gmv","current_orders","mature_90","repeat_90"))
    decline=next(r for r in paired if r["segment"]=="declining")
    input_data=[]
    for segment,n,gmv,orders,mature,repeated in (
        ("historical_reactivated",totals["sellers"],totals["gmv"],totals["current_orders"],totals["mature_90"],totals["repeat_90"]),
        ("historical_declining_continuous",f(decline,"sellers"),f(decline,"base_gmv"),f(decline,"base_orders"),None,None),
    ):
        input_data.append(dict(segment=segment,historical_sellers=display(n,0),historical_gmv=display(gmv,2),
                               seller_order_records=display(orders,0),orders_per_seller=display(orders/n),
                               gmv_per_seller=display(gmv/n),gmv_per_seller_order=display(gmv/orders),
                               mature_90=display(mature,0),repeat_90=display(repeated,0),
                               repeat_90_rate=display(ratio(repeated,mature)) if mature else None,
                               evidence="S07_GAP" if mature else "S07_PAIRED"))
    write(folder,"baseline_inputs",input_data)
    report(folder,durations,service,contrasts,flow,gaps,paired,categories)
