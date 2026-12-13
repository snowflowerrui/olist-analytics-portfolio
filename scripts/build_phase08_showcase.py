"""从已验收 PBIP 创建独立展示副本。只读使用现有导入投影和验收结果。"""

from collections import defaultdict
import csv
from decimal import Decimal
from itertools import combinations
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile

from build_phase06 import heading, js, literal, visual
from phase06_pages import PAGES, PAGE03, PAGE04, PAGE05, projection, card, chart, grid, slicer, col, met
from phase06_data import ROOT, IMPORT, B1
from phase06_dax import MEASURES, CURRENCY, PCT, COUNT


SOURCE = ROOT / "outputs" / "phase06"
TARGET = ROOT / "outputs" / "final" / "PowerBI_Showcase"
MODEL = "Olist.SemanticModel/definition"
PAGES_PATH = "Olist.Report/definition/pages"
MAIN_START = "2017-02-01"
MAIN_END = "2018-07-01"
DEFAULTS = {}
DEFINITIONS = {}
O, I, A, SF, CC = "fct_orders", "fct_order_items", "attribution", "seller_flow", "consumer_cohort"
S, R, E, Z = "strategy_cases", "risk_snapshot", "eligible_snapshot", "trial_capacity"
COMPARE, SCENARIO, CAPACITY = "showcase_compare", "showcase_scenario", "showcase_capacity"
PP = '0.00" 个百分点"'
CHINESE = {
    "dim_date.month_start": "下单月", "fct_orders.order_status": "订单状态",
    "consumer_cohort.window_days": "观察窗口（天）", "risk_snapshot.cutoff": "风险截点",
    "dim_product.product_category_name_english": "商品品类",
    "dim_seller.seller_state": "商家州", "dim_customer.first_observed_effective_date": "首次观察日",
    "showcase_compare.比较窗口": "比较窗口", "showcase_scenario.情景": "演示情景",
    "lift_override.value": "净提升（百分点）", "fee_override.value": "演示费率",
}


def add(table, name, expression, fmt=COUNT):
    DEFINITIONS[table, name] = (expression, fmt)
    MEASURES.setdefault(table, {})[name] = (expression, fmt)


def define_measures():
    add(O, "状态订单占比", "DIVIDE([下单量], CALCULATE([下单量], REMOVEFILTERS(fct_orders[订单状态], fct_orders[order_status])))", PCT)
    add("service_region", "州级及时率分母", "IF(HASONEVALUE(service_region[scope]), SUM(service_region[timely_denominator]), BLANK())")
    for field, name, fmt in (
        ("n_a","A组人数",COUNT), ("n_b","B组人数",COUNT),
        ("standardized_difference","标准化差异",PCT), ("difference_ci_low","95%下限",PCT),
        ("difference_ci_high","95%上限",PCT), ("bh_q","BH q","0.0000"),
    ):
        add("service_repeat", name, f'VAR Choice = SELECTEDVALUE(service_repeat[复购口径], "下单日起算") RETURN CALCULATE(SELECTEDVALUE(service_repeat[{field}]), KEEPFILTERS(service_repeat[复购口径] = Choice))', fmt)
    for suffix, offset in (("同比", 12), ("环比", 1)):
        add(O, f"商品GMV{suffix}（逐月）", f"""
VAR Month = SELECTEDVALUE(dim_date[month_start])
VAR PriorMonth = IF(NOT ISBLANK(Month), EDATE(Month, -{offset}))
VAR IsComparable = NOT ISBLANK(Month) && Month >= DATE(2017, 2, 1)
    && Month < DATE(2018, 8, 1) && PriorMonth >= DATE(2017, 2, 1)
    && COUNTROWS(VALUES(dim_date[date_key])) = DAY(EOMONTH(Month, 0))
VAR CurrentAmount = [订单口径GMV]
VAR PriorAmount = IF(IsComparable, CALCULATE([订单口径GMV],
    REMOVEFILTERS(dim_date), dim_date[month_start] = PriorMonth))
RETURN IF(IsComparable && NOT ISBLANK(CurrentAmount) && PriorAmount > 0,
    DIVIDE(CurrentAmount - PriorAmount, PriorAmount), BLANK())
""", PCT)
    compare_amounts = """
VAR Boundary = SELECTEDVALUE(showcase_compare[月份偏移], 0)
VAR StartMonth = 2 - Boundary
VAR EndMonth = 8 + Boundary
VAR Base = CALCULATE([订单口径GMV], FILTER(ALL(dim_date), dim_date[date_key] >= DATE(2017, StartMonth, 1)
    && dim_date[date_key] < DATE(2017, EndMonth, 1)))
VAR CurrentAmount = CALCULATE([订单口径GMV], FILTER(ALL(dim_date), dim_date[date_key] >= DATE(2018, StartMonth, 1)
    && dim_date[date_key] < DATE(2018, EndMonth, 1)))
""".strip()
    add(O, "比较窗口GMV增长", compare_amounts + "\nRETURN DIVIDE(CurrentAmount - Base, Base)", PCT)
    add(O, "比较窗口GMV净增量", compare_amounts + "\nRETURN CurrentAmount - Base", CURRENCY)
    comparison = 'IF(SELECTEDVALUE(showcase_compare[月份偏移], 0) = 1, "sensitivity_yoy", "main_yoy")'
    for key, label in (("consumer", "消费者"), ("seller", "商家"), ("volume_price", "量价")):
        base = label + "贡献金额"
        add(A, base, f'VAR Choice = {comparison} RETURN CALCULATE(SUM(attribution[contribution]), attribution[comparison] = Choice, attribution[side] = "{key}")', CURRENCY)
        for sign, op in (("正贡献", ">"), ("负贡献", "<")):
            add(A, label + sign, f"VAR Amount = [{base}] RETURN IF(Amount {op} 0, Amount, BLANK())", CURRENCY)
    for side, factor, label in (("consumer", "交易消费者数", "消费者"), ("seller", "交易商家数", "商家")):
        add(A, label + "规模贡献率", f'VAR Choice = {comparison} RETURN CALCULATE(SELECTEDVALUE(attribution[contribution_share]), attribution[comparison] = Choice, attribution[side] = "{side}", attribution[factor] = "{factor}")', PCT)
    add("seller_pair", "持续商家GMV下降比例", 'DIVIDE(CALCULATE(SUM(seller_pair[sellers]), seller_pair[segment] = "GMV下降"), SUM(seller_pair[sellers]))', PCT)
    add("seller_pair", "持续商家数量", "SUM(seller_pair[sellers])")
    add("seller_pair", "持续商家GMV增量", "SUM(seller_pair[delta_gmv])", CURRENCY)
    window = "SELECTEDVALUE(consumer_cohort[window_days], 90)"
    for measure, field in (("消费者复购率成熟样本", "mature_entities"), ("消费者复购率排除样本", "excluded_entities"), ("固定窗口复购人数", "repeat_entities")):
        expr = f"VAR W = {window} VAR N = CALCULATE(SUM(consumer_cohort[{field}]), KEEPFILTERS(consumer_cohort[window_days] = W)) RETURN N"
        if field == "mature_entities":
            expr = expr.replace("RETURN N", "RETURN IF(N > 0, N, BLANK())")
        if field == "repeat_entities":
            expr = expr.replace("RETURN N", "RETURN IF([消费者复购率成熟样本] > 0, N, BLANK())")
        add(CC, measure, expr)
    add(CC, "消费者复购率", "DIVIDE([固定窗口复购人数], [消费者复购率成熟样本])", PCT)
    add("category_growth", "品类GMV净增量", "SUM(category_growth[delta_gmv])", CURRENCY)
    for n, (expression, fmt) in tuple(MEASURES[S].items()):
        old = 'IF(ISFILTERED(strategy_cases[scenario]), SELECTEDVALUE(strategy_cases[scenario]), "中性")'
        if old in expression:
            new = 'COALESCE(SELECTEDVALUE(strategy_cases[scenario]), SELECTEDVALUE(showcase_scenario[情景]), "中性")'
            add(S, n, expression.replace(old, new), fmt)
    add(S, "情景交易率净提升", "IF(ISFILTERED(lift_override[净提升]), SELECTEDVALUE(lift_override[value]), [情景默认净提升])", PCT)
    for measure, expr in (
        ("净提升（百分点）", "[情景交易率净提升]"),
        ("盈亏平衡（百分点）", "[最低盈亏平衡提升]"),
        ("20%目标ROI门槛（百分点）", "[20%目标ROI所需提升]"),
    ):
        add(S, measure, f"VAR Ratio = {expr} RETURN IF(NOT ISBLANK(Ratio), Ratio * 100, BLANK())", PP)
    add(Z, "交易率MDE（百分点）", "100 * SELECTEDVALUE(trial_capacity[mde_rate])", PP)
    add(Z, "GMV最小可检测差异", "SELECTEDVALUE(trial_capacity[mde_gmv])", CURRENCY)
    add(Z, "每组商家数", 'SWITCH(SELECTEDVALUE(showcase_capacity[容量指标]), "历史容量", SELECTEDVALUE(trial_capacity[max_per_arm]), "GMV所需", SELECTEDVALUE(trial_capacity[need_gmv_per_arm]), "交易率所需", SELECTEDVALUE(trial_capacity[need_rate_per_arm]))')


def date_literal(value):
    return f"datetime'{value}T00:00:00'"


def string_literal(value):
    return "'" + value.replace("'", "''") + "'"


def obj(properties):
    return [{"properties": {name: literal(value) for name, value in properties.items()}}]


def slicer_properties(item, values=(), between=None, single=True):
    body = item["visual"]
    p = body["query"]["queryState"]["Values"]["projections"][0]
    binding = p["field"]["Column"]
    table = binding["Expression"]["SourceRef"]["Entity"]
    column = binding["Property"]
    body["objects"] = {
        "data": obj({"mode": string_literal("Between" if between else "Dropdown")}),
        "header": obj({"show": "false"}),
    }
    body["visualContainerObjects"]["padding"] = obj({k: "8D" for k in ("top", "bottom", "left", "right")})
    if single:
        body["objects"]["selection"] = obj({"singleSelect": "true", "selectAllCheckboxEnabled": "false"})
    # 初始选择由 Desktop 原生保存，手写筛选状态会导致画布加载失败。


def table_ref(table, name, alias=None):
    return projection(table, name, "Column", alias)


def filter_tile(table, column, title, default=None, between=None, single=True):
    request = ("slicer", title, {"Values": [table_ref(table, column)]})
    DEFAULTS[title] = ((), between, single) if default is None else ((default,), between, single)
    return request


def filters_and_visuals():
    pages = []
    pages.append([
        (28, 105, 300, 120, filter_tile("dim_date","month_start","下单月份",between=(MAIN_START,MAIN_END),single=False)),
        (344, 105, 295, 120, card(O,"订单口径GMV","商品GMV｜BRL")),
        (655, 105, 295, 120, card(O,"有效订单量","已送达订单")),
        (966, 105, 295, 120, card(O,"交易消费者数","交易消费者")),
        (1277, 105, 293, 120, card(I,"交易商家数","交易商家")),
        (28, 241, 977, 350, chart("lineChart","月度商品GMV｜BRL",col("dim_date","month_start","下单月"),[met(O,"订单口径GMV")])),
        (1021, 241, 549, 350, chart("clusteredBarChart","下单状态｜全状态分母",col(O,"order_status","订单状态"),[met(O,"状态订单占比")])),
        (28, 607, 731, 404, chart("lineChart","商品GMV增长｜可比月",col("dim_date","month_start","下单月"),[met(O,n) for n in ("商品GMV同比（逐月）","商品GMV环比（逐月）")])),
        (775, 607, 795, 404, grid("逐月经营明细｜同比和环比不可比时留空",
         [col("dim_date","month_start","下单月"),*[met(O,n) for n in ("下单量","有效订单量","商品GMV同比（逐月）","商品GMV环比（逐月）")],met(I,"销售件数代理")])),
    ])
    pages.append([
        (28, 105, 318, 115, filter_tile(COMPARE,"比较窗口","同比窗口",string_literal("核心同比｜两年2–7月"))),
        (362, 105, 290, 115, card(O,"比较窗口GMV增长","商品GMV同比")),
        (668, 105, 296, 115, card(O,"比较窗口GMV净增量","商品GMV净增量｜BRL")),
        (980, 105, 285, 115, card(A,"消费者规模贡献率")),
        (1281, 105, 289, 115, card(A,"商家规模贡献率")),
        *[(28+j*519, 236, 503, 555, chart("barChart",label+"视角｜因素贡献（BRL）",col(A,"factor","因素"),
                [met(A,label+"正贡献"),met(A,label+"负贡献")])) for j,label in enumerate(("消费者","商家","量价"))],
        (28, 807, 1542, 204, grid("分项数值｜独立归因，展示舍入可差 0.01 BRL",
            [col(A,"factor","因素"),*[met(A,k+"贡献金额") for k in ("消费者","商家","量价")]])),
    ])
    pages.append([
        (28, 105, 290, 105, filter_tile(R,"cutoff","风险截点｜单选",date_literal("2018-04-01"))),
        (334, 105, 286, 105, card(E,"主截点候选商家","4 月主截点资格池｜固定")),
        (636, 105, 286, 105, card(E,"主截点自然交易率","4 月主截点自然交易率｜固定")),
        (938, 105, 308, 105, card("seller_pair","持续商家GMV下降比例","同批持续商家GMV下降比例")),
        (1262, 105, 308, 105, card(SF,"恢复交易贡献率","核心窗口恢复类增量贡献")),
        (28, 226, 715, 345, chart("barChart","核心同比｜四类商家GMV净增量（BRL）",col(SF,"segment","流转类别"),[met(SF,"流转净增量")])),
        (759, 226, 811, 345, chart("clusteredBarChart","所选截点｜各交易间隔档自然交易率",col(R,"segment","交易间隔档"),[met(R,"风险档自然交易率")])),
        (28, 587, 715, 226, chart("clusteredBarChart","持续交易553家｜下降、持平与增长",col("seller_pair","segment","经营结果"),[met("seller_pair","持续商家数量")])),
        (759, 587, 811, 226, grid("风险档基线｜档内可观察商家及户均金额（BRL）",
            [col(R,"segment","交易间隔档"),*[met(R,"风险档"+m) for m in ("候选商家","条件户均GMV","含零户均GMV")]])),
        (28, 829, 370, 182, grid("商家集中度｜总体分别计算", [col("seller_concentration","population","总体"),
             col("seller_concentration","top_decile_share","前10%份额"),col("seller_concentration","median_value","GMV中位数")])),
        (414, 829, 329, 182, grid("商家再次交易｜成熟样本", [col("seller_window","window_days","天数"),
             met("seller_window","商家再次交易率"),met("seller_window","商家再次交易率成熟样本")])),
        (759, 829, 811, 182, chart("lineChart","历史截点自然交易率｜不跨截点合计",col(E,"cutoff","历史截点"),[met(E,"截点自然交易率")])),
    ])
    pages.append([
        (28, 105, 240, 106, filter_tile(CC,"window_days","观察窗口（天）", "90L")),
        (284, 105, 230, 106, card(CC,"消费者复购率","跨日复购率")),
        (530, 105, 230, 106, card(CC,"消费者复购率成熟样本","成熟消费者")),
        (776, 105, 230, 106, card(CC,"固定窗口复购人数","复购消费者")),
        (1022, 105, 230, 106, card(CC,"消费者复购率排除样本","观察不足人数")),
        (1268, 105, 302, 106, filter_tile("dim_product","product_category_name_english","品类｜仅影响明细GMV",single=False)),
        (28, 227, 750, 335, chart("lineChart","首次观察同期群｜跨日复购率",col(CC,"cohort_month","首次观察月"),[met(CC,"消费者复购率")])),
        (794, 227, 776, 335, grid("品类增长｜商品GMV净增量（BRL）",
          [col("category_growth","category_english","品类"),met("category_growth","品类GMV净增量"),col("category_growth","contribution_share","净增量贡献率")])),
        (28, 578, 750, 214, grid("复购同期群样本｜成熟和排除分别列示",
           [col(CC,"cohort_month","首次观察月"),met(CC,"消费者复购率成熟样本"),met(CC,"消费者复购率排除样本"),met(CC,"固定窗口复购人数")])),
        (794, 578, 776, 214, grid("重点品类｜成交供需代理",
           [col("category_focus","period_id","期间"),col("category_focus","category_english","品类"),col("category_focus","top5_share","前五商家份额"),col("category_focus","units_per_seller","件数/商家"),col("category_focus","units_per_product","件数/商品")])),
        (28, 808, 750, 203, PAGE04[10][4]),
        (794, 808, 367, 203, card(I,"商品明细GMV","所选品类范围｜商品GMV（BRL）")),
        (1177, 808, 393, 203, card(I,"成交商品数","所选品类范围｜成交商品")),
    ])
    pages.append([
        *PAGE05[:3],
        (886,105,310,115,filter_tile("service_region","州口径","州口径｜单选",string_literal("消费者州"))),
        (1210,105,360,115,filter_tile("service_repeat","复购口径","90日复购口径｜单选",string_literal("下单日起算"))),
        PAGE05[5],
        (778,236,792,300,chart("lineChart","运输长尾｜P50、P90 与 P95（小时）",col("duration_month","month_start","下单月"),
            [met("duration_month","月度P"+str(k)+"小时") for k in (50,90,95)])),
        PAGE05[7],
        (534,552,490,235,grid("按州定位｜只比较所选口径", [col("service_region","dimension_key","州"),
             met("service_region","州级及时率"),met("service_region","州级低分占比"),met("service_region","州级及时率分母")])),
        PAGE05[9],
        (28,803,1542,215,grid("90日跨日复购关联｜同月标准化、95%区间及BH校正",
             [col("service_repeat","exposure","比较项"),
              *[met("service_repeat",n) for n in ("A组人数","B组人数","标准化差异","95%下限","95%上限","BH q")]])),
    ])
    pages.append([
        (28,105,310,112,filter_tile(SCENARIO,"情景","卡片情景｜单选",string_literal("中性"))),
        (354,105,290,112,filter_tile("lift_override","净提升","净提升覆盖｜百分点")),
        (660,105,273,112,filter_tile("fee_override","value","费率覆盖｜单选")),
        (949,105,290,112,card(S,"情景ROI","所选演示情景ROI")),
        (1255,105,315,112,card(S,"盈亏平衡（百分点）","所选情景盈亏平衡")),
        (28,233,497,309,chart("clusteredBarChart","三种情景｜ROI",col(S,"scenario","演示情景"),[met(S,"情景ROI")])),
        (541,233,504,309,chart("clusteredBarChart","经济门槛｜交易概率净提升",col(S,"scenario","演示情景"),[met(S,m) for m in ("盈亏平衡（百分点）","20%目标ROI门槛（百分点）")])),
        (1061,233,509,309,chart("clusteredBarChart","试验样本需求与历史容量｜每组",table_ref(CAPACITY,"容量指标","每组样本"),[met(Z,"每组商家数")])),
        (28,558,1542,206,grid("三种演示情景比较｜金额为 BRL；覆盖参数同时作用于三行",
           [col(S,"scenario","演示情景"),*[met(S,m) for m in ("净提升（百分点）","情景计算费率","情景增量GMV","情景增量收入","情景策略投入","情景净贡献","情景ROI")]])),
        (28,780,370,110,card(E,"主截点候选商家","历史资格池")),
        (414,780,370,110,card(E,"主截点自然交易率","历史自然交易率")),
        (800,780,370,110,card(Z,"交易率MDE（百分点）","交易率MDE｜历史容量")),
        (1186,780,384,110,card(Z,"GMV最小可检测差异","GMV MDE｜BRL/商家")),
        (28,906,1542,105,card(S,"情景状态","模型状态｜正式试验前验证覆盖、成本和方差")),
    ])
    return pages


def save_text(path, content):
    path.write_text(content, encoding="utf-8")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def dax_table(model, name, columns, rows):
    declarations = ", ".join(f'"{label}", {kind}' for label, kind in columns)
    entries = ", ".join("{" + ", ".join(json.dumps(v, ensure_ascii=False) for v in row) + "}" for row in rows)
    content = [f"table {name}"]
    for label, kind in columns:
        content += ["", f"\tcolumn '{label}'", "\t\tdataType: " + ("string" if kind == "STRING" else "int64"),
                    f"\t\tsourceColumn: [{label}]", "\t\tsummarizeBy: none"]
    content += ["", f"\tpartition {name} = calculated", "\t\tmode: import",
                f"\t\tsource = DATATABLE({declarations}, {{{entries}}})", ""]
    save_text(model / "tables" / f"{name}.tmdl", "\n".join(content))


def calculated_column(model, table, name, dax, dtype, fmt=""):
    path = model / "tables" / f"{table}.tmdl"
    text = path.read_text(encoding="utf-8-sig")
    block = f"\tcolumn '{name}' = {dax}\n\t\tdataType: {dtype}\n\t\tsummarizeBy: none\n"
    if fmt:
        block += f"\t\tformatString: {fmt}\n"
    pos = text.index("\tpartition ")
    save_text(path, text[:pos] + block + "\n" + text[pos:])


def build_model(dest):
    model = dest / MODEL
    expressions = model / "expressions.tmdl"
    text = expressions.read_text(encoding="utf-8-sig")
    changed, count = re.subn(r'^expression DataFolder = "[^"]*"', 'expression DataFolder = "C:/Olist/local-import"', text, flags=re.M)
    assert count == 1
    save_text(expressions, changed)
    dax_table(model, COMPARE, (("比较窗口","STRING"),("月份偏移","INTEGER")),
              [("核心同比｜两年2–7月",0),("敏感性｜两年1–8月",1)])
    dax_table(model, SCENARIO, (("情景","STRING"),), [("悲观",),("中性",),("乐观",)])
    dax_table(model, CAPACITY, (("容量指标","STRING"),), [("历史容量",),("GMV所需",),("交易率所需",)])
    path = model / "model.tmdl"
    save_text(path, path.read_text(encoding="utf-8-sig").rstrip() + "\n" +
              "".join(f"ref table {name}\n" for name in (COMPARE,SCENARIO,CAPACITY)))
    calculated_column(model, "service_region", "州口径",
                      'SWITCH(service_region[scope], "customer_state", "消费者州", "seller_state", "单商家订单州")', "string")
    calculated_column(model, "service_repeat", "复购口径",
                      'SWITCH(service_repeat[outcome], "repeat_n", "下单日起算", "after_exposure_n", "仅体验后发生")', "string")
    calculated_column(model, "lift_override", "净提升", "lift_override[value] * 100", "double", PP)
    calculated_column(model, O, "订单状态",
                      'SWITCH(fct_orders[order_status], "delivered", "已送达", "canceled", "已取消", "unavailable", "不可供货", "approved", "已批准", "created", "已创建", "invoiced", "已开票", "processing", "处理中", "shipped", "已交运", fct_orders[order_status])', "string")
    for (table, name), (dax, fmt) in DEFINITIONS.items():
        path = model / "tables" / f"{table}.tmdl"
        raw = path.read_text(encoding="utf-8-sig")
        expression = " ".join(line.strip() for line in dax.strip().splitlines())
        quoted = re.escape(name)
        pattern = rf"^\tmeasure (?:'{quoted}'|{quoted}) =[^\n]*\n(?:^[\t]{{2,}}[^\n]*\n|^\n(?=\t\t))*"
        existing = re.search(pattern, raw, re.M)
        result = f"\tmeasure '{name}' = {expression}\n" + (f"\t\tformatString: {fmt}\n" if fmt else "")
        if existing:
            tags = re.findall(r"^\t\tlineageTag: .+$", existing.group(), re.M)
            result += "".join(tag+"\n" for tag in tags)
            raw = raw[:existing.start()] + result + raw[existing.end():]
        else:
            pos = raw.index("\tpartition ")
            raw = raw[:pos] + result + "\n" + raw[pos:]
        save_text(path, raw)
    date_table = model / "tables/dim_date.tmdl"
    s = date_table.read_text(encoding="utf-8")
    s = re.sub(r"(\tcolumn month_start\n\t\tdataType: dateTime\n\t\tformatString: )yyyy-MM-dd", r"\g<1>yyyy-MM", s)
    save_text(date_table, s)


def design_objects(item, config, page_no):
    kind, title, _ = config
    body = item["visual"]
    query = body.get("query", {}).get("queryState", {})
    for role in query.values():
        for proj in role["projections"]:
            ref = proj["queryRef"]
            if ref == "fct_orders.order_status":
                new = projection(O,"订单状态","Column","订单状态")
                proj.update(new)
                ref = new["queryRef"]
            if ref in CHINESE:
                proj["nativeQueryRef"] = CHINESE[ref]
            if kind == "tableEx":
                # 桌面保存的表格投影不依赖 active 标记。
                proj.pop("active",None)
    if kind == "slicer":
        slicer_properties(item, *DEFAULTS[title])
    elif kind == "tableEx":
        body["objects"] = {
            "total": obj({"totals":"false"}),
            "columnHeaders": obj({"wordWrap":"true","autoSizeColumnWidth":"true","columnAdjustment":string_literal("growToFit"),"fontFace":string_literal("Microsoft YaHei"),"textSize":"11D"}),
            "values": obj({"wordWrap":"true","fontFamily":string_literal("Microsoft YaHei"),"textSize":"11D"}),
        }
        if title.startswith("品类增长"):
            field = query["Values"]["projections"][1]["field"]
            body["query"]["sortDefinition"] = {"sort":[{"field":field,"direction":"Descending"}]}
    elif kind == "card":
        body["objects"] = {"labels":obj({"labelDisplayUnits":"1D"})}
    elif kind in ("barChart","clusteredBarChart"):
        if page_no in (2,3,6):
            body["objects"] = {"labels":obj({"show":"true","labelDisplayUnits":"1D","fontSize":"11D"})}
        if page_no == 2:
            color_by_series = []
            for proj,color,alias in zip(query["Y"]["projections"],("#24638C","#C34B58"),("正贡献","负贡献")):
                proj["nativeQueryRef"] = alias
                color_by_series.append({"properties":{"fill":{"solid":{"color":literal(string_literal(color))}}},
                                        "selector":{"metadata":proj["queryRef"]}})
            body["objects"]["dataPoint"] = color_by_series
            body["objects"]["legend"] = obj({"show":"true"})


def build_report(dest):
    report_dir = dest / PAGES_PATH
    metadata_path = report_dir / "pages.json"
    metadata = load_json(metadata_path)
    metadata["activePageName"] = metadata["pageOrder"][0]
    js(metadata_path,metadata)
    tiles = filters_and_visuals()
    subtitles = [
        "历史实绩｜默认主分析期 2017-02 至 2018-07。两个月均完整且同属主分析期，才显示同比或环比。",
        "数学归因｜三个视角各自对账，正负贡献独立呈现。分项显示到分，合计可有 0.01 BRL 舍入差。",
        "历史实绩｜239/553 家持续商家GMV下降。风险档以单个历史截点观察，历史快照人数不能相加。",
        "历史实绩｜默认90日。2018-05同期群仅部分成熟；6、7月无90日成熟样本。成交侧指标只描述已成交。",
        "历史实绩｜看中位数及运输长尾。复购差异为统计关联；仅体验后发生的口径仍受剩余观察时间影响。",
        "演示测算｜上半页为参数化策略结果。历史资格池和自然交易率来自真实历史；试验样本数为规划估算。",
    ]
    for i, (page_id, configs, subtitle) in enumerate(zip(metadata["pageOrder"], tiles, subtitles),1):
        page_dir = report_dir/page_id
        page = load_json(page_dir/"page.json")
        for existing in (page_dir/"visuals").glob("*/visual.json"):
            existing.unlink()
            existing.parent.rmdir()
        rendered = [heading(page_id, PAGES[i-1][0], subtitle)]
        for j, row in enumerate(configs,1):
            item = visual(page_id,j,row[:4],row[4])
            design_objects(item,row[4],i)
            rendered.append(item)
        if i == 6:
            # 三情景图表和表格保持并列。情景下拉只选择卡片，费率和净提升仍全页联动。
            scenario_slicer, *rest = rendered[1:]
            page["visualInteractions"] = [
                {"source": scenario_slicer["name"], "target": rendered[j]["name"], "type":"NoFilter"}
                for j in (6,7,9)
            ]
        page["$schema"] = load_json(SOURCE/PAGES_PATH/page_id/"page.json")["$schema"]
        js(page_dir/"page.json",page)
        positions = [item["position"] for item in rendered]
        for a,b in combinations(positions,2):
            assert (a["x"]+a["width"]<=b["x"] or b["x"]+b["width"]<=a["x"]
                    or a["y"]+a["height"]<=b["y"] or b["y"]+b["height"]<=a["y"]), i
        for item in rendered:
            item["$schema"] = re.sub(r'/visualContainer/[^/]+/', '/visualContainer/2.15.0/', item["$schema"])
            pos = item["position"]
            assert 0<=pos["x"] and pos["x"]+pos["width"]<=page["width"] and 0<=pos["y"] and pos["y"]+pos["height"]<=page["height"]
            js(page_dir/"visuals"/item["name"]/"visual.json",item)


def source_files(folder):
    for path in folder.rglob("*"):
        if path.is_file() and ".pbi" not in path.relative_to(folder).parts:
            yield path


def hash_snapshot(folder):
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in source_files(folder)}


def csv_rows(folder,name):
    with (folder/f"{name}.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def check_saved_assets(dest):
    for path in dest.rglob("*.json"):
        load_json(path)
    model = dest / MODEL
    tmdl = {p.stem:p.read_text(encoding="utf-8-sig") for p in (model/"tables").glob("*.tmdl")}
    def classes(text):
        return { (k.strip("'"),v.strip("'")) for k,v in re.findall(r"^\t(column|measure) ('[^']+'|[^\n=]+?)(?: =[^\n]*)?$",text,re.M)}
    properties = {name:classes(text) for name,text in tmdl.items()}
    visuals = list((dest/PAGES_PATH).glob("*/visuals/*/visual.json"))
    for p in visuals:
        body = load_json(p)["visual"]
        for state in body.get("query",{}).get("queryState",{}).values():
            for current in state["projections"]:
                kind,field = next(iter(current["field"].items()))
                table = field["Expression"]["SourceRef"]["Entity"]
                assert (kind.lower(),field["Property"]) in properties[table], (p.name,table,field["Property"])
    slicer_titles = set()
    for p in visuals:
        body = load_json(p)["visual"]
        if body["visualType"] != "slicer":
            continue
        title = body["visualContainerObjects"]["title"][0]["properties"]["text"]["expr"]["Literal"]["Value"][1:-1]
        values, between, single = DEFAULTS[title]
        slicer_titles.add(title)
        props = body["objects"]
        assert ("selection" in props) == single
        assert "general" not in props, title
    assert slicer_titles == set(DEFAULTS)
    for key in DEFINITIONS:
        table,name = key
        assert ("measure",name) in properties[table]
        assert len(re.findall(r"^\tmeasure (?:'"+re.escape(name)+r"'|"+re.escape(name)+r") = ", tmdl[table], re.M)) == 1, key
    assert (SOURCE/MODEL/"relationships.tmdl").read_bytes() == (model/"relationships.tmdl").read_bytes()
    return len(visuals)


def check_metrics():
    # 独立从原 Import 投影复算，金额始终使用精确十进制。
    main_orders = [r for r in csv_rows(IMPORT,"fct_orders") if MAIN_START <= r["date_key"] < "2018-08-01"]
    effective = [r for r in main_orders if r["is_effective"] == "1"]
    items = [r for r in csv_rows(IMPORT,"fct_order_items") if MAIN_START <= r["date_key"] < "2018-08-01" and r["is_effective"] == "1"]
    amounts = sum(Decimal(r["price_total"]) for r in effective)
    observed = (len(main_orders),len(effective),amounts,len({r["customer_unique_id"] for r in effective}),
                len({r["seller_id"] for r in items}),len(items))
    baseline = next(r for r in csv_rows(B1,"period_metrics") if r["period_id"] == "cumulative_2018-07-01")
    assert observed == tuple(Decimal(baseline[k]) for k in ("placed_orders","effective_orders","gmv","trading_customers","trading_sellers","units_sold"))
    assert amounts == sum(Decimal(r["price"]) for r in items)
    status_counts = defaultdict(int)
    for row in main_orders:
        status_counts[row["order_status"]] += 1
    assert sum(status_counts.values()) == 91780 and status_counts["delivered"] == 89110
    windows = [("main_yoy",2,8),("sensitivity_yoy",1,9)]
    all_orders = csv_rows(IMPORT,"fct_orders")
    attribution = csv_rows(IMPORT,"attribution")
    windows_checked = {}
    for window,start,end in windows:
        values = [sum(Decimal(r["price_total"]) for r in all_orders if r["is_effective"] == "1"
                  and f"{year}-{start:02}-01" <= r["date_key"] < f"{year}-{end:02}-01") for year in (2017,2018)]
        delta = values[1]-values[0]
        shares = defaultdict(Decimal)
        for row in attribution:
            if row["comparison"] == window:
                shares[row["side"]] += Decimal(row["contribution"])
        assert len(shares) == 3 and all(abs(n-delta) <= Decimal(".01") for n in shares.values())
        windows_checked[window] = {"净增量": str(delta), "同比": str(delta/values[0])}
    month_values=defaultdict(Decimal)
    for r in all_orders:
        if r["is_effective"] == "1":
            month_values[r["date_key"][:7]] += Decimal(r["price_total"])
    def rate(month, offset):
        year,number=map(int,month.split("-"))
        py,pm=divmod(year*12+number-1-offset,12)
        previous=f"{py}-{pm+1:02}"
        if not ("2017-02"<=previous<=month<="2018-07" and month_values[previous]>0):
            return None
        return str((month_values[month]-month_values[previous])/month_values[previous])
    edges={m:[rate(m,12),rate(m,1)] for m in ("2016-10","2017-02","2017-03","2018-02","2018-08")}
    assert [list(map(bool,v)) for v in edges.values()] == [[False,False],[False,False],[False,True],[True,True],[False,False]]
    cohorts = [r for r in csv_rows(IMPORT,"consumer_cohort") if r["window_days"] == "90"]
    assert tuple(sum(int(r[k]) for r in cohorts) for k in ("mature_entities","repeat_entities","excluded_entities")) == (68425,897,17808)
    assert [(int(r["mature_entities"]),int(r["excluded_entities"])) for r in cohorts[-3:]] == [(525,5981),(0,5878),(0,5949)]
    pair = {r["segment"]:int(r["sellers"]) for r in csv_rows(IMPORT,"seller_pair")}
    assert pair["GMV下降"] == 239 and sum(pair.values()) == 553
    risks = [r for r in csv_rows(IMPORT,"risk_snapshot") if r["cutoff"] == "2018-04-01"]
    assert len(risks) == 4
    assert {r["scope"] for r in csv_rows(IMPORT,"service_region")} == {"customer_state","seller_state"}
    assert {r["outcome"] for r in csv_rows(IMPORT,"service_repeat")} == {"repeat_n","after_exposure_n"}
    eligible = next(r for r in csv_rows(IMPORT,"eligible_snapshot") if r["cutoff"] == "2018-04-01")
    neutral = next(r for r in csv_rows(IMPORT,"strategy_cases") if r["scenario"] == "中性")
    neutral = {k:Decimal(v) for k,v in neutral.items() if k != "scenario"}
    covered = Decimal(eligible["sellers"]) * neutral["coverage"]
    cost = neutral["fixed"] + covered*neutral["unit"] + neutral["other"]
    potential = covered*Decimal(eligible["mean_future_gmv_if_active"])*neutral["gmv_multiplier"]*(1-neutral["substitution"])*neutral["fee"]*neutral["margin"]
    roi = (potential*neutral["lift"]-cost)/cost
    break_even = 100*cost/potential
    assert (roi*100).quantize(Decimal(".01")) == Decimal("25.87")
    assert break_even.quantize(Decimal(".01")) == Decimal("5.56")
    assert (potential*Decimal(".05")-cost)/cost < 0
    trial = csv_rows(IMPORT,"trial_capacity")[0]
    assert [int(trial[t]) for t in ("max_per_arm","need_gmv_per_arm","need_rate_per_arm")] == [660,1297,1400]
    assert (Decimal(trial["mde_rate"])*100).quantize(Decimal(".01")) == Decimal("7.14")
    return {"主期间":dict(zip(("下单量","有效订单","GMV","消费者","商家","件数代理"),map(str,observed))),
            "主期间订单状态":dict(status_counts),"核心及敏感性对照":windows_checked,"环比同比边界（月顺序为同比、环比）":edges,
            "90日":{"成熟":68425,"复购":897,"观察不足":17808},
            "风险与财务":{"历史资格池":1321,"中性ROI":str(roi),"中性盈亏平衡百分点":str(break_even),
                     "持续商家下降":"239/553"}}


def main():
    if TARGET.exists():
        raise SystemExit("展示副本已存在。如需重新生成，请在独立复现副本中运行。")
    define_measures()
    before = hash_snapshot(SOURCE)
    control = check_metrics()
    with tempfile.TemporaryDirectory(prefix="showcase-",dir=TARGET.parent) as scratch:
        copy = Path(scratch)/"PowerBI_Showcase"
        for name in ("Olist.Report","Olist.SemanticModel"):
            shutil.copytree(SOURCE/name,copy/name,ignore=shutil.ignore_patterns(".pbi"))
        shutil.copy2(SOURCE/"Olist.pbip",copy/"Olist.pbip")
        build_model(copy)
        build_report(copy)
        count = check_saved_assets(copy)
        assert hash_snapshot(SOURCE) == before, "已验收原件的定义文件发生变化"
        assert not any(".pbi" in p.parts for p in copy.rglob("*"))
        js(copy/"validation.json", {"状态":"源结构、绑定和数据复算通过，Desktop待验收",
             "页面数":6,"视觉数":count,"原件定义SHA-256":before,"控制值":control})
        copy.rename(TARGET)
    print(f"展示副本已生成：六页、{count} 个视觉。原件哈希一致，业务复算通过。Desktop待验收。")


if __name__ == "__main__":
    main()
