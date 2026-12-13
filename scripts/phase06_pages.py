"""六页视觉绑定。字段检查在生成时执行。"""
from phase06_dax import MEASURES
from phase06_data import CORE,TOPICS,fields

def col(table,field,label=None):
    if field not in fields((CORE|TOPICS)[table]):
        raise KeyError((table,field))
    return projection(table,field,"Column",label)

def met(table,field):
    if field not in MEASURES[table]:
        raise KeyError((table,field))
    return projection(table,field,"Measure",None)

def projection(table,field,kind,label):
    return {"field":{kind:{"Expression":{"SourceRef":{"Entity":table}},"Property":field}},
            "queryRef":f"{table}.{field}","nativeQueryRef":label or field,"active":True}

def table(table_name, *items):
    return [col(table_name,i[0],i[1]) if isinstance(i,tuple) else col(table_name,i) for i in items]

def card(t,m,title=None):
    return ("card",title or m,{"Values":[met(t,m)]})

def slicer(t,c,title):
    return ("slicer",title,{"Values":[col(t,c)]})

def grid(title,values):
    return ("tableEx",title,{"Values":values})

def chart(kind,title,category,values,series=None):
    query={"Category":[category],"Y":values}
    if series:
        query["Series"]=[series]
    return (kind,title,query)

O="fct_orders"
I="fct_order_items"
A="attribution"
SF="seller_flow"
CC="consumer_cohort"
R="risk_snapshot"
E="eligible_snapshot"
S="strategy_cases"
Z="trial_capacity"

PAGE01=[
 (28,105,285,122,slicer("dim_date","month_start","自然月｜适用本页经营指标")),
 (326,105,285,122,card(O,"订单口径GMV","商品GMV｜BRL")),
 (624,105,285,122,card(O,"有效订单量")),
 (922,105,285,122,card(O,"交易消费者数")),
 (1220,105,350,122,card(I,"交易商家数")),
 (28,244,918,355,chart("lineChart","下单月商品 GMV｜BRL",col("dim_date","month_start"),[met(O,"订单口径GMV")])),
 (962,244,608,355,chart("clusteredBarChart","下单状态结构｜全状态分母",col(O,"order_status"),[met(O,"状态订单占比")])),
 (28,616,1542,400,grid("逐月经营明细｜跨月去重由事实表重新计算",
  [col("dim_date","month_start","下单月")]+[met(O,m) for m in ("下单量","有效订单量","交易消费者数","订单平均商品金额","商品GMV同比（逐月）","商品GMV环比（逐月）")]
  +[met(I,m) for m in ("交易商家数","成交商品数","销售件数代理")]))
]
PAGE02=[
 (28,105,350,108,slicer(A,"comparison","比较窗口｜默认核心同比 main_yoy")),
 (394,105,350,108,card(O,"核心同比GMV增长")),
 (760,105,390,108,card(A,"消费者规模贡献率")),
 (1166,105,404,108,card(A,"商家规模贡献率")),
 *[(28+j*519,234,503,466,chart("clusteredBarChart",name+"因素贡献金额｜BRL",col(A,"factor","因素"),[met(A,name+"贡献金额")]))
   for j,name in enumerate(("消费者","商家","量价"))],
 (28,718,1542,284,grid("并列核对各视角｜同一净增量，不跨视角求和",
  [col(A,"factor","因素"),*[met(A,n+"贡献金额") for n in ("消费者","商家","量价")]])),
]
PAGE03=[
 (28,105,275,105,slicer(SF,"comparison","商家流转窗口｜默认 core")),
 (317,105,250,105,card(SF,"恢复交易贡献率")),
 (581,105,250,105,card(E,"主截点候选商家")),
 (845,105,250,105,card(E,"主截点自然交易率")),
 (1109,105,461,105,slicer(R,"cutoff","风险档截点｜默认 2018-04-01，选择 1 项")),
 (28,226,570,310,chart("clusteredBarChart","四类商家 GMV 净增量（BRL）",col(SF,"segment","商家类别"),[met(SF,"流转净增量")])),
 (614,226,956,310,grid("四档间隔基线｜候选规模、自然交易和含零金额",
  [col(R,"segment","间隔档"),*[met(R,"风险档"+m) for m in ("候选商家","自然交易率","条件户均GMV","含零户均GMV")]])),
 (28,552,570,216,grid("持续商家内部结果｜按实际 GMV 方向",table("seller_pair",("segment","结果分组"),("sellers","商家数"),("delta_gmv","净增量"),("quantity_effect","件数贡献"),("unit_price_effect","件均金额贡献")))),
 (614,552,470,216,grid("流转规模与对账",[col(SF,"segment","流转类别")]+[met(SF,m) for m in ("流转商家数","流转基期GMV","流转本期GMV")])),
 (1100,552,470,216,grid("商家再次交易｜完整观察",
  [col("seller_window","window_days","天数"),met("seller_window","商家再次交易率"),met("seller_window","商家再次交易率成熟样本")])),
 (28,784,720,230,grid("商家集中度｜每个总体单列",
  table("seller_concentration",("population","总体"),("entities","商家数"),("hhi","HHI"),("top_decile_share","头部10%份额"),("median_value","GMV中位数")))),
 (764,784,806,230,chart("lineChart","历史截点自然交易率｜人数不可跨截点相加",col(E,"cutoff","截点"),[met(E,"截点自然交易率")])),
]
PAGE04=[
 (28,105,225,103,slicer(CC,"window_days","固定观察窗口｜选择一个天数")),
 (267,105,155,103,card(CC,"90日复购率（固定）")),
 (436,105,160,103,card(CC,"消费者复购率成熟样本")),
 (610,105,210,103,slicer("dim_product","product_category_name_english","商品品类｜仅明细卡")),
 (834,105,175,103,slicer("dim_seller","seller_state","商家州｜仅明细卡")),
 (1023,105,210,103,slicer("dim_customer","first_observed_effective_date","消费者首观测日｜仅明细卡")),
 (1247,105,155,103,card(I,"商品明细GMV")),
 (1416,105,154,103,card(I,"成交商品数")),
 (28,224,716,308,chart("lineChart","同期群复购｜固定天数与成熟分母",col(CC,"cohort_month","首次观察月"),[met(CC,"消费者复购率")],col(CC,"window_days","天数"))),
 (760,224,810,308,grid("品类同比｜保留未知分类，金额为 BRL",table("category_growth",("category_english","品类"),("base_gmv","基期GMV"),("current_gmv","本期GMV"),("delta_gmv","净增量"),("contribution_share","增量贡献"),("units_effect","件数贡献"),("price_effect","价格贡献")))),
 (28,548,716,218,grid("购买频次分布｜主期间",table("consumer_frequency",("frequency","笔数"),("customers","消费者"),("gmv","GMV"),("average_order_amount","订单均额")))),
 (760,548,810,218,grid("重点品类｜供需代理使用已成交对象",
   table("category_focus",("period_id","期间"),("category_english","品类"),("sellers","商家数"),("top5_share","头部5店份额"),("units_per_seller","件数/商家"),("units_per_product","件数/商品"),("gmv_per_seller","GMV/商家")))),
 (28,783,716,222,grid("消费者历史价值分布｜非 LTV",table("consumer_value",("metric","样本指标"),("entities","消费者数"),("median_value","中位数"),"p75","p90","p99"))),
 (760,783,810,222,grid("复购分母｜按窗口单列",
  [col(CC,"window_days","天数"),met(CC,"消费者复购率"),met(CC,"消费者复购率成熟样本"),met(CC,"消费者复购率排除样本")])),
]
PAGE05=[
 (28,105,272,115,card("service_month","月度及时率","主期间送达及时率")),
 (314,105,272,115,card("service_month","月度评价覆盖率")),
 (600,105,272,115,card("service_month","月度低分占比")),
 (886,105,310,115,slicer("service_region","scope","州级样本｜选客户州或单商家州")),
 (1210,105,360,115,slicer("service_repeat","outcome","复购比较｜原窗口或仅体验之后")),
 (28,236,734,300,chart("lineChart","逐月及时率及低分占比",col("service_month","month_start","下单月"),
  [met("service_month","月度及时率"),met("service_month","月度低分占比")])),
 (778,236,792,300,chart("lineChart","逐月运输时长分位数（小时）",col("duration_month","month_start","下单月"),
  [met("duration_month","月度P"+str(k)+"小时") for k in (50,90,95)])),
 (28,552,490,235,grid("时长阶段｜主期间，各自有效分母",
  [col("duration_overall","metric","接触点")]+[met("duration_overall","阶段P"+str(k)+"小时") for k in (50,90,95)]
  +[met("duration_overall","阶段时长有效样本"),met("duration_overall","阶段时长排除样本")])),
 (534,552,490,235,grid("按州定位｜选定一个口径后有效",
  [col("service_region","dimension_key","州"),met("service_region","州级及时率"),met("service_region","州级低分占比"),col("service_region","timely_denominator","及时率分母")])),
 (1040,552,530,235,grid("适用品类｜单商家且单品类",
  [col("service_category","category_english","品类"),met("service_category","品类及时率"),
   col("service_category","mean_score","评分均值"),met("service_category","品类低分占比")])),
 (28,803,1542,215,grid("90日跨日复购关联｜同月标准化，95%区间与 BH q；非因果",
  table("service_repeat",("exposure","暴露分组"),("outcome","结果时间顺序"),("n_a","人数A"),("n_b","人数B"),("standardized_difference","标准化差值"),("difference_ci_low","95%下限"),("difference_ci_high","95%上限"),("bh_q","BH q")))),
]
PAGE06=[
 (28,105,280,116,slicer(S,"scenario","演示情景｜默认中性")),
 (322,105,285,116,slicer("lift_override","value","可选净提升（百分点）｜单选")),
 (621,105,285,116,slicer("fee_override","value","可选商业化费率｜单选")),
 (920,105,270,116,card(S,"情景ROI")),
 (1204,105,366,116,card(S,"最低盈亏平衡提升")),
 (28,238,1542,289,grid("三种演示情景比较｜同一 Excel 参数，金额为 BRL",
 [col(S,"scenario","情景")]+[met(S,m) for m in ("情景覆盖商家","情景增量GMV","情景增量收入","情景策略投入","情景净贡献","情景ROI","最低盈亏平衡提升","20%目标ROI所需提升")])),
 (28,543,758,245,grid("动态输入与业务假设｜费率及净提升可独立覆写",
  [col(S,"scenario","情景")]+[met(S,m) for m in ("情景覆盖率","情景交易率净提升","情景计算费率","情景贡献利润率","情景交易替代比例","情景条件金额调整")])),
 (802,543,768,245,grid("试验样本量与容量｜历史规划值",
  table(Z,("eligible","资格池"),("max_per_arm","每组容量"),("need_gmv_per_arm","GMV所需/组"),("need_rate_per_arm","交易率所需/组"),("mde_gmv","BRL最小效果"),("mde_rate","交易率最小效果")))),
 (28,805,758,132,card(S,"情景状态")),
 (802,805,370,132,card(E,"主截点候选商家")),
 (1188,805,382,132,card(E,"主截点自然交易率")),
]
PAGES=[
 ("01 整体经营总览","真实历史｜商品金额不含运费；已送达作为有效交易。日期仅筛选当页事实。",PAGE01),
 ("02 GMV 增长归因","真实历史｜默认：2017 与 2018 年 2—7 月。三套贡献分别对账，数学归因不代表因果。",PAGE02),
 ("03 商家经营价值","真实历史｜恢复交易是比较窗口分类。风险快照逐截点显示，跨截点人数不可累加。",PAGE03),
 ("04 消费者与品类","真实历史｜复购仅含成熟样本，品类代理仅覆盖成交，不代表库存或缺货。",PAGE04),
 ("05 履约与服务体验","真实历史｜主期间 2017-02 至 2018-07。分位数单组展示；较晚体验发生导致更短剩余观察期。",PAGE05),
 ("06 策略商业价值","情景测算｜费率、提升、成本为演示假设。历史资格池与试验规划另列；优先低成本可行性试点。",PAGE06),
]
