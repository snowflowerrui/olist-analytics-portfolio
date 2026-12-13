"""将实际 MySQL CSV 转为可审计的趋势、归因及五专题报告。"""
import csv
from decimal import Decimal, localcontext
from fractions import Fraction
from itertools import permutations
from math import prod

from raw_import_common import CheckError


def read(folder, name):
    with (folder / f"{name}.csv").open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write(folder, name, rows):
    target = folder / f"{name}.csv"
    temporary = target.with_suffix(".part")
    with temporary.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(target)


def f(row, key):
    return Fraction(row[key])


def ratio(a, b):
    return a / b if b else None


def display(value, places=8):
    if value is None:
        return None
    with localcontext() as ctx:
        ctx.prec = 40
        d = Decimal(value.numerator) / Decimal(value.denominator)
        return format(d, f".{places}f")


def percent(value):
    return "无可比分母" if value is None else display(value * 100, 2) + "%"


def require(condition, label):
    if not condition:
        raise CheckError("经营核验失败 " + label)


def shapley(base, current):
    values = [Fraction(0) for _ in base]
    paths = list(permutations(range(len(base))))
    for path in paths:
        vector = list(base)
        for index in path:
            previous = prod(vector)
            vector[index] = current[index]
            values[index] += prod(vector) - previous
    return [value / len(paths) for value in values]


def attribution(label, base, current):
    g0, g1 = f(base, "gmv"), f(current, "gmv")
    delta = g1 - g0
    rows = []
    for side, definitions in {
        "consumer": [("customers", "trading_customers", None),
                     ("orders_per_customer", "effective_orders", "trading_customers"),
                     ("order_amount", "gmv", "effective_orders")],
        "seller": [("sellers", "trading_sellers", None), ("gmv_per_seller", "gmv", "trading_sellers")],
        "volume_price": [("units", "units_sold", None), ("price_per_unit", "gmv", "units_sold")],
    }.items():
        names = [key for key, _, _ in definitions]
        factors = [[ratio(f(r, num), f(r, den)) if den else f(r, num)
                    for _, num, den in definitions] for r in (base, current)]
        require(not any(x is None for vector in factors for x in vector), f"{label}/{side} 存在零分母")
        require((prod(factors[0]), prod(factors[1])) == (g0, g1), f"{label}/{side} 恒等式")
        effects = shapley(*factors)
        residual = delta - sum(effects)
        require(residual == 0, f"{label}/{side} 归因残差")
        for name, x0, x1, effect in zip(names, *factors, effects):
            rows.append(dict(comparison=label, side=side, factor=name,
                             base_factor=display(x0), current_factor=display(x1),
                             base_gmv=display(g0, 2), current_gmv=display(g1, 2),
                             delta_gmv=display(delta, 2), contribution=display(effect, 2),
                             contribution_share=display(ratio(effect, delta)), exact_residual="0"))
    return rows


def month_shift(month, delta):
    year, number = map(int, month.split("-")[:2])
    year, index = divmod(year * 12 + number - 1 + delta, 12)
    return f"{year:04d}-{index+1:02d}-01"


METRICS = ("placed_orders", "effective_orders", "gmv", "trading_customers",
           "trading_sellers", "sold_products", "units_sold")


def enrich(row):
    result = dict(row)
    for key, num, den in (
        ("orders_per_customer", "effective_orders", "trading_customers"),
        ("average_order_amount", "gmv", "effective_orders"),
        ("gmv_per_seller", "gmv", "trading_sellers"),
        ("average_unit_price", "gmv", "units_sold"),
        ("delivered_share", "effective_orders", "placed_orders"),
        ("canceled_share", "canceled", "placed_orders"),
        ("unavailable_share", "unavailable", "placed_orders"),
    ):
        result[key] = display(ratio(f(row, num), f(row, den))) if row.get(num) and row.get(den) else None
    return result


def marketplace(folder, periods, monthly):
    full = periods["full"]
    check = read(folder, "S02_CHECK")[0]
    for key in ("missing_customer", "missing_day", "unmatched_orders", "orphan_item_orders"):
        require(f(check, key) == 0, f"S02_CHECK/{key}")
    require(f(check, "orders") == f(full, "effective_orders"), "S02_CHECK 全量有效订单")
    require(f(check, "trading_customers") == f(full, "trading_customers"), "S02_CHECK 全量消费者")
    require(f(full, "placed_orders") == 99441, "带日期的全量订单覆盖")
    for key, row in [*periods.items(), *monthly.items()]:
        require(Fraction(row["gmv"] or 0) == Fraction(row["item_gmv"] or 0), f"{key} 双事实金额")
    statuses = read(folder, "S01_STATUS")
    for month, row in monthly.items():
        by_status = [r for r in statuses if r["month_start"] == month]
        require(sum(f(r, "orders") for r in by_status) == f(row, "placed_orders"), f"{month} 状态分母")
    write(folder, "status_structure", [{**r, "share": display(f(r, "orders") / f(r, "placed_orders"))}
                                         for r in statuses])
    write(folder, "period_metrics", [enrich(row) for row in periods.values()])
    write(folder, "month_metrics", [
        {**enrich(row), **{
            f"{metric}_{name}": display(f(row, metric) / f(base, metric) - 1)
            if base and row.get(metric) and base.get(metric) and f(base, metric) > 0 else None
            for name, base in (("mom", monthly.get(month_shift(month, -1))),
                               ("yoy", monthly.get(month_shift(month, -12))))
            for metric in METRICS
        }}
        for month, row in monthly.items()
    ])
    y0, y1 = periods["yoy_base"], periods["yoy_current"]
    comparisons = [("main_yoy", y0, y1),
                   ("sensitivity_yoy", periods["sensitivity_base"], periods["sensitivity_current"])]
    for month, row in monthly.items():
        if row["is_main_period"] == "1":
            for label, shift in (("mom", -1), ("yoy", -12)):
                prev = monthly.get(month_shift(month, shift))
                if prev and prev["is_main_period"] == "1":
                    comparisons.append((f"{label}_{month}", prev, row))
    effects = [record for label, a, b in comparisons for record in attribution(label, a, b)]
    write(folder, "gmv_attribution", effects)
    write(folder, "period_comparison", [
        dict(comparison=label, metric=metric, base_value=a[metric], current_value=b[metric],
             change=display(f(b, metric) - f(a, metric), 2),
             growth=display(ratio(f(b, metric) - f(a, metric), f(a, metric))))
        for label,a,b in comparisons[:2] for metric in METRICS
    ])
    return effects


def summarize_segments(folder, periods):
    groups = read(folder, "S03_FLOW")
    customers = read(folder, "S04_FLOW")
    delta = f(periods["yoy_current"], "gmv") - f(periods["yoy_base"], "gmv")
    for period in ("base", "current"):
        p = periods["yoy_" + period]
        require(sum(f(r, period + "_gmv") for r in groups) == f(p, "gmv"), f"S03_FLOW/{period} 金额")
        require(sum(f(r, period + "_sellers") for r in groups) == f(p, "trading_sellers"), f"S03_FLOW/{period} 人数")
        subset = [r for r in customers if r["period_id"] == period]
        for left, right in (("customers","trading_customers"), ("orders","effective_orders"), ("gmv","gmv")):
            require(sum(f(r,left) for r in subset) == f(p,right), f"S04_FLOW/{period}/{left}")
    write(folder, "seller_flow", [
        {**r, "delta_gmv": display(f(r, "current_gmv") - f(r, "base_gmv"), 2),
         "contribution_share": display(ratio(f(r, "current_gmv") - f(r, "base_gmv"), delta))}
        for r in groups
    ])
    paired = read(folder, "S03_PAIR")[0]
    continuous = next(r for r in groups if r["segment"] == "continuous")
    require(f(paired,"sellers") == f(continuous,"sellers") ==
            sum(f(paired,k) for k in ("growing","unchanged","declining")), "S03_PAIR 商家配对覆盖")
    require(f(paired,"total_delta") == f(continuous,"current_gmv") - f(continuous,"base_gmv"), "S03_PAIR 金额")
    frequencies = read(folder, "S04_FREQUENCY")
    for col, key in (("customers","trading_customers"),("total_orders","effective_orders"),("gmv","gmv")):
        require(sum(f(r,col) for r in frequencies) == f(periods["main"],key), f"S04_FREQUENCY/{col}")
    for topic in ("S03", "S04"):
        cohorts = read(folder, topic + "_WINDOW")
        output = []
        for row in cohorts:
            mature, excl = f(row, "mature_entities"), f(row, "excluded_entities")
            require(mature + excl == f(row, "cohort_entities") and f(row, "repeat_entities") <= mature,
                    f"{topic}_WINDOW 队列对账")
            require(f(row, "mature_same_day_multi_order_entities") <= mature, f"{topic}_WINDOW 同日多单")
            output.append({**row, "repeat_rate": display(ratio(f(row, "repeat_entities"), mature)),
                           "excluded_share": display(excl / (mature + excl)),
                           "mature_gmv_per_entity": display(ratio(f(row, "mature_cumulative_gmv"), mature)) if mature else None})
        totals = []
        for n in (30,60,90):
            subset = [r for r in cohorts if int(r["window_days"]) == n]
            fields = ("cohort_entities", "mature_entities", "excluded_entities", "repeat_entities",
                      "same_day_multi_order_entities", "mature_same_day_multi_order_entities",
                      "mature_cumulative_gmv", "mature_day0_gmv")
            row = {key: sum(Fraction(r[key] or 0) for r in subset) for key in fields}
            totals.append({"window_days": n, **{k: display(v, 2 if "gmv" in k else 0) for k,v in row.items()},
                           "repeat_rate": display(ratio(row["repeat_entities"], row["mature_entities"])),
                           "excluded_share": display(ratio(row["excluded_entities"], row["cohort_entities"])),
                           "mature_gmv_per_entity": display(ratio(row["mature_cumulative_gmv"], row["mature_entities"]))})
        write(folder, topic + "_cohort_rates", output)
        write(folder, topic + "_window_totals", totals)


def categories(folder, periods):
    rows = read(folder, "S05_CATEGORY")
    by_period = {p: {r["category_code"]: r for r in rows if r["period_id"] == p} for p in ("base", "current")}
    overlap = {(r["period_id"], r["entity_type"]): r for r in read(folder, "S05_OVERLAP")}
    for p, by in by_period.items():
        total = periods["yoy_" + p]
        require(len(by) == sum(r["period_id"] == p for r in rows), "品类键重复")
        for column in ("gmv", "units_sold"):
            require(sum(f(r, column) for r in by.values()) == f(total, column), f"S05_CATEGORY/{p}/{column}")
        for col, baseline in (("orders","effective_orders"), ("customers","trading_customers"), ("sellers","trading_sellers")):
            global_count = f(total, baseline)
            independent = overlap[p,col]
            require(f(independent,"distinct_entities") == global_count and
                    f(independent,"category_memberships") == sum(f(r,col) for r in by.values()),
                    f"S05_CATEGORY/{p}/{col} 跨品类覆盖")
    market0, market1 = (f(periods["yoy_" + p], "gmv") for p in ("base","current"))
    changes = []
    for code in sorted(set(by_period["base"]) | set(by_period["current"])):
        a, b = (by_period[p].get(code) for p in ("base","current"))
        g0, g1 = (f(r, "gmv") if r else Fraction(0) for r in (a,b))
        q = [f(r, "units_sold") if r else Fraction(0) for r in (a,b)]
        price = [ratio(g0,q[0]), ratio(g1,q[1])]
        effects = shapley([q[0],price[0]], [q[1],price[1]]) if a and b else [None,None]
        if a and b:
            require(sum(effects) == g1-g0, f"S05_CATEGORY/{code} 量价对账")
        changes.append(dict(
            category_code=code, category_english=(b or a)["category_english"],
            category_unknown=(b or a)["category_unknown"], translation_missing=(b or a)["translation_missing"],
            base_gmv=display(g0,2), current_gmv=display(g1,2), delta_gmv=display(g1-g0,2),
            growth=display(ratio(g1-g0,g0)), base_share=display(ratio(g0,market0)),
            current_share=display(ratio(g1,market1)), share_change=display(ratio(g1,market1)-ratio(g0,market0)),
            contribution_share=display(ratio(g1-g0,market1-market0)),
            base_unit_price=display(price[0]), current_unit_price=display(price[1]),
            units_effect=display(effects[0],2), price_effect=display(effects[1],2),
            appearance_effect=display(g1-g0,2) if not (a and b) else None))
    require(sum(f(r,"delta_gmv") for r in changes) == market1-market0, "品类增量控制")
    write(folder, "category_growth", changes)
    return changes


def summarize(folder):
    periods = {r["period_id"]: r for r in read(folder, "S01_PERIOD")}
    monthly = {r["month_start"]: r for r in read(folder, "S01_MONTH")}
    effects = marketplace(folder, periods, monthly)
    summarize_segments(folder, periods)
    changes = categories(folder, periods)
    report(folder, periods, monthly, effects, changes)

def report(folder, periods, monthly, effects, changes):
    a, b = periods["yoy_base"], periods["yoy_current"]
    g0, g1 = f(a, "gmv"), f(b, "gmv")
    def money(x):
        return f"{Decimal(display(x, 2)):,}"
    lines = [
        "# Olist Phase 03—04 第一批经营分析", "",
        "实际数据来自本次 MySQL 只读查询。金额单位为巴西雷亚尔。"
        "主期间为 2017-02 至 2018-07，核心同比比较两年 02—07 月。", "",
        "## 01 整体诊断", "",
        "| 指标 | 2017 年 02—07 月 | 2018 年 02—07 月 | 同比 |",
        "|---|---:|---:|---:|",
    ]
    labels = ("全状态下单量","有效订单量","GMV","交易消费者","交易商家","成交商品","明细行数代理")
    for key, label in zip(METRICS, labels):
        x, y = f(a,key), f(b,key)
        lines.append(f"| {label} | {a[key]} | {b[key]} | {percent(ratio(y-x,x))} |")
    monthly_main = [r for r in monthly.values() if r["is_main_period"] == "1"]
    peak = max(monthly_main,key=lambda r:f(r,"gmv"))
    swings = []
    for row in monthly_main[1:]:
        previous = monthly.get(month_shift(row["month_start"], -1))
        if previous and previous["gmv"] and row["gmv"] and f(previous, "gmv") > 0:
            swings.append((f(row, "gmv") / f(previous, "gmv") - 1, row["month_start"]))
    if swings:
        low, high = min(swings), max(swings)
        lines += ["",f"主期间 GMV 最高月为 {peak['month_start'][:7]}，金额 {money(f(peak,'gmv'))}。"
                  f"主期间内部月度环比最高为 {high[1][:7]} 的 {percent(high[0])}，最低为 {low[1][:7]} 的 {percent(low[0])}。"]
    s0,s1 = [f(periods["sensitivity_"+p],"gmv") for p in ("base","current")]
    lines += [f"核心同比 GMV 增量为 {money(g1-g0)}，两年 01—08 月敏感性同比为 {percent(ratio(s1-s0,s0))}。"
              "全量趋势保留采集边界月，两年 01—08 月对照只用于观察结论对边界的敏感性。"
              "应结合状态结构、观察日和同期基数判断拐点，促销、季节性和渠道扩张均需额外证据。证据为 S01_MONTH、S01_STATUS、S01_PERIOD。", "",
              "## 02 GMV 增长归因", "",
              "| 归因视角 | 因素 | 同比贡献金额 | 占净增量 |",
              "|---|---|---:|---:|"]
    factor_labels = dict(customers="交易消费者数",orders_per_customer="人均订单数",order_amount="订单均额",
                         sellers="交易商家数",gmv_per_seller="商家平均 GMV",units="销售件数代理",price_per_unit="平均成交单价代理")
    side_labels = dict(consumer="消费者",seller="商家",volume_price="量价")
    for r in effects:
        if r["comparison"] == "main_yoy":
            share = Fraction(r["contribution_share"]) if r["contribution_share"] else None
            lines.append(f"| {side_labels[r['side']]} | {factor_labels[r['factor']]} | {r['contribution']} | {percent(share)} |")
    lines += ["", "三套分解各自对账至同一增量，精确残差为零。展示金额以分舍入。贡献属于数学分解，三套结果独立解释。"
              "不同群体和商品组合的变化可能同时影响多个因素。证据为 S02_CHECK、gmv_attribution.csv。", "",
              "## 03 商家经营价值", "",
              "| 流转组 | 商家数 | 基期 GMV | 本期 GMV | 增量 |", "|---|---:|---:|---:|---:|"]
    names = dict(new_observed="新增交易",continuous="持续交易",reactivated="恢复交易",inactive_current="本期未交易")
    for r in read(folder,"seller_flow"):
        lines.append(f"| {names[r['segment']]} | {r['sellers']} | {r['base_gmv']} | {r['current_gmv']} | {r['delta_gmv']} |")
    dist = {r["population"]:r for r in read(folder,"S03_DIST")}
    bdist,cdist = dist["base_all"],dist["current_all"]
    pb,pc = dist["base_continuous"],dist["current_continuous"]
    lines += ["",f"全体成交商家的平均 GMV 从 {money(f(bdist,'mean_value'))} 到 {money(f(cdist,'mean_value'))}，"
              f"中位数从 {money(f(bdist,'median_value'))} 到 {money(f(cdist,'median_value'))}。"
              f"同一批持续商家合计 GMV 变化 {percent(ratio(f(pc,'gmv')-f(pb,'gmv'),f(pb,'gmv')))}。"
              f"头部 10% 商家 GMV 占比从 {percent(ratio(f(bdist,'top_decile_gmv'),f(bdist,'gmv')))} 到 "
              f"{percent(ratio(f(cdist,'top_decile_gmv'),f(cdist,'gmv')))}，HHI 从 {bdist['hhi']} 到 {cdist['hhi']}。"
              "平均数与同批变化同时阅读，区分交易商家构成变化和持续商家自身产出变化。首次观察交易和交易空窗仅有交易记录含义。"
              "分层以交易频次与实际 GMV 分位为主，交易年龄及同批变化作为复核，比较中位与上四分位门槛的组别迁移。"
              "证据为 S03_FLOW、S03_DIST、S03_AGE、S03_SEGMENT。"]
    pairs = read(folder,"S03_PAIR")[0]
    lines.append(f"持续商家中 {pairs['growing']} 家增长、{pairs['declining']} 家下降、{pairs['unchanged']} 家持平，"
                 f"逐商家 GMV 增量的中位数为 {pairs['median_delta']}。证据为 S03_PAIR。")
    migration = read(folder,"S03_SEGMENT")
    lines.append(f"金额阈值从 {migration[0]['p50_threshold']} 改为 {migration[0]['p75_threshold']} 时，"
                 f"{sum(int(r['sellers']) for r in migration if r['label_p50']!=r['label_p75'])} 家商家换组。")
    lines += ["", "## 04 消费者价值", "",
              "| 期间 | 类型 | 消费者 | 订单 | GMV |", "|---|---|---:|---:|---:|"]
    for r in read(folder,"S04_FLOW"):
        lines.append(f"| {'2017 年' if r['period_id']=='base' else '2018 年'} | "
                     f"{'首次观察' if r['segment']=='new_observed' else '已有交易历史'} | {r['customers']} | {r['orders']} | {r['gmv']} |")
    frequency = read(folder,"S04_FREQUENCY")
    single = next(r for r in frequency if r["frequency"]=="1")
    lines += ["",f"主期间只有一笔有效订单的消费者占 {percent(ratio(f(single,'customers'),sum(f(r,'customers') for r in frequency)))}。"
              "该期间频次分布会受观察期影响，复购判断使用以下固定窗口。"
              "RFM 候选分层用 2018-07-31 截点向前 180 日，60/90 日对照检验新近度敏感性，金额门槛取样本上四分位。"
              "历史金额用于历史价值描述，触达响应、利润价值、CAC 与转化需要外部证据。"
              "证据为 S04_FLOW、S04_VALUE、S04_FREQUENCY、S04_RFM。", "",
              "| 对象 | 窗口 | 成熟样本 | 排除样本 | 排除占比 | 跨日再次交易率 |",
              "|---|---:|---:|---:|---:|---:|"]
    for label, key in (("商家","S03"),("消费者","S04")):
        for r in read(folder,key+"_window_totals"):
            lines.append(f"| {label} | {r['window_days']} 日 | {r['mature_entities']} | {r['excluded_entities']} | "
                         f"{percent(f(r,'excluded_share'))} | {percent(f(r,'repeat_rate'))} |")
    lines += ["", "固定窗口按首次观察后的自然日第 1—N 日计算，观察截止 2018-07-31。同日多单独立记录，"
              "同期群 CSV 保存首日与累计交易金额。历史左截断可能把更早交易者归入首次观察队列。证据为 S03_WINDOW、S04_WINDOW。", "",
              "## 05 品类经营", "", "| 品类 | 基期 GMV | 本期 GMV | 增量 | 增量贡献 |",
              "|---|---:|---:|---:|---:|"]
    gain = sorted(changes, key=lambda r:f(r,"delta_gmv"), reverse=True)
    loss = list(reversed(gain[-3:]))
    for r in gain[:5] + [r for r in loss if r not in gain[:5] and f(r,"delta_gmv")<0]:
        label = r["category_english"] or r["category_code"] or "未知品类"
        share = Fraction(r["contribution_share"]) if r["contribution_share"] else None
        lines.append(f"| {label} | {r['base_gmv']} | {r['current_gmv']} | {r['delta_gmv']} | {percent(share)} |")
    lines += ["", "按规模、净贡献和成交侧效率差异筛选候选品类。量价分解覆盖两期均交易的品类，单期出现或消失的品类单列贡献。"
              "件数/商家、件数/商品及消费者/商家是成交样本的代理指标。库存、在售供给和缺货需要补充数据。"
              "证据为 S05_CATEGORY、category_growth.csv。", "",
              "## 下一批验证问题", "",
              "- 用 S01_STATUS 与月度比较拆分状态变化、月份基数和覆盖差异，选择可比月份观察履约样本变化。",
              "- 优先比较持续商家与新交易商家的分布、首个固定窗口再交易及产出，核对流转贡献后再考虑商家扶持候选对象。",
              "- 用成熟队列排查消费者跨日再次交易差异，控制入组月份、品类组合和订单履约，后续以真实触达试验验证。",
              "- 对贡献和结构变化靠前的品类，分别检查成交规模、商家集中度和平均产出，取得库存和渠道数据后再测试供需解释。",
              "- 商业价值测算可为商家激活和消费者复购建立情景输入。增量率、成本、费率及可服务对象依赖后续证据与确认。",
              "", "本报告引用的查询、对账 CSV 和进度记录均位于同一运行批次。"]
    target = folder / "REPORT.md"
    temporary = target.with_suffix(".part")
    temporary.write_text("\n".join(lines)+"\n",encoding="utf-8")
    temporary.replace(target)
