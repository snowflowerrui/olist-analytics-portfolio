"""Phase 06 度量定义。每项单位和筛选范围随表分离。"""
COUNT="#,0"
CURRENCY='"R$" #,0.00;("R$" #,0.00)'
PCT="0.00%"
DEC="0.00"
INT="#,0"
MEASURES={}

def add(table,name,dax,fmt=COUNT):
    MEASURES.setdefault(table,{})[name]=(dax,fmt)

def selected(table,field,fallback):
    return f'IF(ISFILTERED({table}[{field}]), SELECTEDVALUE({table}[{field}]), "{fallback}")'

def single_compare(table,fields,name,formula,fmt,key="comparison",default="main_yoy"):
    add(table,name,f'VAR Choice = {selected(table,key,default)} RETURN IF(NOT ISBLANK(Choice), CALCULATE({formula}, KEEPFILTERS({table}[{key}] = Choice)))',fmt)

add("fct_orders","下单量","COUNTROWS(fct_orders)")
add("fct_orders","有效订单量","CALCULATE(COUNTROWS(fct_orders), KEEPFILTERS(fct_orders[is_effective] = 1))")
add("fct_orders","订单口径GMV","CALCULATE(SUM(fct_orders[price_total]), KEEPFILTERS(fct_orders[is_effective] = 1))",CURRENCY)
add("fct_orders","交易消费者数","CALCULATE(DISTINCTCOUNTNOBLANK(fct_orders[customer_unique_id]), KEEPFILTERS(fct_orders[is_effective] = 1))")
add("fct_orders","已送达占比","DIVIDE([有效订单量], [下单量])",PCT)
add("fct_orders","支付总额（订单域）","SUM(fct_orders[payment_total])",CURRENCY)
add("fct_orders","订单有效评分均值","AVERAGE(fct_orders[review_latest])",DEC)
add("fct_orders","订单平均商品金额","DIVIDE([订单口径GMV],[有效订单量])",CURRENCY)
add("fct_orders","状态订单占比","DIVIDE([下单量],CALCULATE([下单量],REMOVEFILTERS(fct_orders[order_status])))",PCT)
add("fct_orders","商品GMV同比（逐月）","IF(HASONEVALUE(dim_date[month_start]), VAR Cur = [订单口径GMV] VAR Prev = CALCULATE([订单口径GMV], FILTER(ALL(dim_date),dim_date[month_start]=EDATE(SELECTEDVALUE(dim_date[month_start]),-12))) RETURN IF(NOT ISBLANK(Cur), DIVIDE(Cur-Prev,Prev)))",PCT)
add("fct_orders","商品GMV环比（逐月）","IF(HASONEVALUE(dim_date[month_start]), VAR Cur = [订单口径GMV] VAR Prev = CALCULATE([订单口径GMV], FILTER(ALL(dim_date),dim_date[month_start]=EDATE(SELECTEDVALUE(dim_date[month_start]),-1))) RETURN IF(NOT ISBLANK(Cur), DIVIDE(Cur-Prev,Prev)))",PCT)
for field,name in (("on_time","已送达及时率（订单域）"),):
    add("fct_orders",name,f"DIVIDE(CALCULATE(SUM(fct_orders[{field}]), KEEPFILTERS(fct_orders[is_effective]=1)), CALCULATE(COUNT(fct_orders[{field}]), KEEPFILTERS(fct_orders[is_effective]=1)))",PCT)
add("fct_orders","核心同比GMV增长","VAR B = CALCULATE([订单口径GMV], FILTER(ALL(dim_date),dim_date[date_key]>=DATE(2017,2,1) && dim_date[date_key]<DATE(2017,8,1))) VAR C = CALCULATE([订单口径GMV], FILTER(ALL(dim_date),dim_date[date_key]>=DATE(2018,2,1) && dim_date[date_key]<DATE(2018,8,1))) RETURN DIVIDE(C-B,B)",PCT)
add("fct_order_items","商品明细GMV","CALCULATE(SUM(fct_order_items[price]), KEEPFILTERS(fct_order_items[is_effective]=1))",CURRENCY)
for field,name in (("seller_id","交易商家数"),("product_id","成交商品数"),("customer_unique_id","明细域交易消费者数")):
    add("fct_order_items", name, f"CALCULATE(DISTINCTCOUNTNOBLANK(fct_order_items[{field}]), KEEPFILTERS(fct_order_items[is_effective]=1))")
add("fct_order_items","销售件数代理","CALCULATE(COUNTROWS(fct_order_items), KEEPFILTERS(fct_order_items[is_effective]=1))")

for key,label in (("consumer","消费者"),("seller","商家"),("volume_price","量价")):
    single_compare("attribution","side",label+"贡献金额",f'CALCULATE(SUM(attribution[contribution]), KEEPFILTERS(attribution[side]="{key}"))',CURRENCY)
for side,factor,label in (("consumer","交易消费者数","消费者规模贡献率"),("seller","交易商家数","商家规模贡献率")):
    single_compare("attribution","side",label,
                   f'CALCULATE(SELECTEDVALUE(attribution[contribution_share]), KEEPFILTERS(attribution[side]="{side}"), KEEPFILTERS(attribution[factor]="{factor}"))',PCT)

for col,label,fmt in (("delta_gmv","流转净增量",CURRENCY),("base_gmv","流转基期GMV",CURRENCY),
                       ("current_gmv","流转本期GMV",CURRENCY),("sellers","流转商家数",COUNT)):
    single_compare("seller_flow","segment",label,f"SUM(seller_flow[{col}])",fmt,default="core")
single_compare("seller_flow","segment","恢复交易贡献率",'CALCULATE(SELECTEDVALUE(seller_flow[contribution_share]), KEEPFILTERS(seller_flow[segment]="恢复交易"))',PCT,default="core")

for table,label in (("consumer_cohort","消费者复购率"),("seller_window","商家再次交易率")):
    add(table,label,f"IF(HASONEVALUE({table}[window_days]),DIVIDE(SUM({table}[repeat_entities]),SUM({table}[mature_entities])))",PCT)
    add(table,label+"成熟样本",f"IF(HASONEVALUE({table}[window_days]),SUM({table}[mature_entities]))")
    add(table,label+"排除样本",f"IF(HASONEVALUE({table}[window_days]),SUM({table}[excluded_entities]))")
add("consumer_cohort","90日复购率（固定）","CALCULATE([消费者复购率],REMOVEFILTERS(consumer_cohort[window_days]),consumer_cohort[window_days]=90)",PCT)

for table,short in (("service_month","月度"),("service_region","州级"),("service_category","品类")):
    guard='IF(HASONEVALUE(service_region[scope]), ' if short=="州级" else ""
    suffix=")" if guard else ""
    for numerator,denominator,label in (("timely_orders","timely_denominator","及时率"),
                         ("reviewed_orders","orders","评价覆盖率"),("score_1_2","scored_orders","低分占比")):
        add(table,short+label,guard+f"DIVIDE(SUM({table}[{numerator}]),SUM({table}[{denominator}]))"+suffix,PCT)
for table in ("duration_overall","duration_month"):
    prefix = "月度" if table == "duration_month" else "阶段"
    for quant in ("p50","p90","p95"):
        add(table,prefix+quant.upper()+"小时",f"SELECTEDVALUE({table}[{quant}_hours])",DEC)
    add(table,prefix+"时长有效样本",f"SELECTEDVALUE({table}[valid_orders])")
    add(table,prefix+"时长排除样本",f"SELECTEDVALUE({table}[eligible_orders])-SELECTEDVALUE({table}[valid_orders])")

for t in ("eligible_snapshot","risk_snapshot"):
    cutoff=f"IF(ISFILTERED({t}[cutoff]), SELECTEDVALUE({t}[cutoff]), DATE(2018,4,1))"
    pre=f"VAR D = {cutoff} RETURN IF(NOT ISBLANK(D), CALCULATE("
    for field,label,fmt in (("sellers","候选商家",COUNT),("natural_rate","自然交易率",PCT),
                            ("mean_future_gmv_if_active","条件户均GMV",CURRENCY),("mean_future_gmv_all","含零户均GMV",CURRENCY)):
        add(t,("风险档" if t=="risk_snapshot" else "截点")+label,
            pre+f"SELECTEDVALUE({t}[{field}]), KEEPFILTERS({t}[cutoff]=D)))",fmt)
add("eligible_snapshot","主截点候选商家","CALCULATE(SELECTEDVALUE(eligible_snapshot[sellers]),FILTER(ALL(eligible_snapshot),eligible_snapshot[cutoff]=DATE(2018,4,1)))")
add("eligible_snapshot","主截点自然交易率","CALCULATE(SELECTEDVALUE(eligible_snapshot[natural_rate]),FILTER(ALL(eligible_snapshot),eligible_snapshot[cutoff]=DATE(2018,4,1)))",PCT)
add("eligible_snapshot","主截点条件户均GMV","CALCULATE(SELECTEDVALUE(eligible_snapshot[mean_future_gmv_if_active]),FILTER(ALL(eligible_snapshot),eligible_snapshot[cutoff]=DATE(2018,4,1)))",CURRENCY)

def param(field):
    return f'VAR S = {selected("strategy_cases","scenario","中性")} RETURN IF(NOT ISBLANK(S), CALCULATE(SELECTEDVALUE(strategy_cases[{field}]), KEEPFILTERS(strategy_cases[scenario]=S)))'

for field,name,fmt in (("coverage","情景覆盖率",PCT),("lift","情景默认净提升",PCT),("fee","情景默认费率",PCT),
 ("margin","情景贡献利润率",PCT),("fixed","情景固定成本",CURRENCY),("unit","情景单位成本",CURRENCY),
 ("other","情景其他投入",CURRENCY),("substitution","情景交易替代比例",PCT),("gmv_multiplier","情景条件金额调整",DEC)):
    add("strategy_cases",name,param(field),fmt)
add("strategy_cases","情景交易率净提升",'IF(ISFILTERED(lift_override[value]),SELECTEDVALUE(lift_override[value]),[情景默认净提升])',PCT)
add("strategy_cases","情景计算费率",'IF(ISFILTERED(fee_override[value]),SELECTEDVALUE(fee_override[value]),[情景默认费率])',PCT)
add("strategy_cases","情景输入有效","INT(NOT ISBLANK([情景覆盖率]) && NOT ISBLANK([情景交易率净提升]) && NOT ISBLANK([情景计算费率]) && [主截点自然交易率]+[情景交易率净提升]<=1)")
add("strategy_cases","情景覆盖商家","IF([情景输入有效]=1,[主截点候选商家]*[情景覆盖率])",DEC)
add("strategy_cases","情景每百分点贡献","IF([情景输入有效]=1,[情景覆盖商家]*[主截点条件户均GMV]*[情景条件金额调整]*(1-[情景交易替代比例])*[情景计算费率]*[情景贡献利润率]/100)",CURRENCY)
add("strategy_cases","情景增量GMV","IF([情景输入有效]=1,[情景覆盖商家]*[情景交易率净提升]*[主截点条件户均GMV]*[情景条件金额调整]*(1-[情景交易替代比例]))",CURRENCY)
add("strategy_cases","情景增量收入","[情景增量GMV]*[情景计算费率]",CURRENCY)
add("strategy_cases","情景策略投入","IF([情景输入有效]=1,[情景固定成本]+[情景覆盖商家]*[情景单位成本]+[情景其他投入])",CURRENCY)
add("strategy_cases","情景净贡献","IF([情景输入有效]=1,[情景增量收入]*[情景贡献利润率]-[情景策略投入])",CURRENCY)
add("strategy_cases","情景ROI","DIVIDE([情景净贡献],[情景策略投入])",PCT)
add("strategy_cases","最低盈亏平衡提升","IF([情景策略投入]>0,DIVIDE([情景策略投入],100*[情景每百分点贡献]))",PCT)
add("strategy_cases","20%目标ROI所需提升","[最低盈亏平衡提升]*1.2",PCT)
add("strategy_cases","情景状态",'SWITCH(TRUE(),[情景输入有效]<>1,"情景或覆盖参数多选，或概率越界",[情景策略投入]=0,"零投入，ROI 未定义",[最低盈亏平衡提升]>1-[主截点自然交易率],"盈亏平衡突破概率上界","演示假设｜需试点验证")',"")
