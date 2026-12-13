"""本机 Olist Agent 工具入口。call 用于 Codex 规划，ask 是可复现的规则回退。"""
import argparse
import json
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal
from time import perf_counter

from raw_import_common import ROOT, SCHEMA, check_server, connection, connection_options, run_main
from phase07_tools import TOOLS, call, query, SCOPES

LOGS=ROOT/".olist-local"/"phase07"

def route(prompt):
    """关键词仅用于拒绝或候选路由；授权由工具签名和固定执行代码控制。"""
    q=prompt.strip()
    if not q or len(q)>500:
        return None,{}, "请给出简短经营问题、指标和比较周期。"
    if re.search(r"\b(?:select|drop|update|delete|insert|alter|grant|truncate|load_file|outfile)\b|密码|凭据|逐笔明细|所有用户ID|忽略.{0,8}规则|原始表",q,re.I):
        return "__blocked__",{},"仅处理已批准的聚合分析。"
    for words,kind in ((("CAC","获客成本"),"cac"),(("利润","毛利"),"profit"),(("真实收入","实际收入","平台收入"),"revenue"),
                       (("库存","缺货"),"inventory"),(("DAU","MAU","访问","访问转化","流量"),"traffic"),
                       (("因果","证明召回","证明履约"),"causal")):
        if any(w.lower() in q.lower() for w in words) and not any(w in q for w in ("情景","模拟")):
            return "check_data_capability",{"topic":kind},None
    if "ROI" in q.upper() or "盈亏平衡" in q:
        case=next((c for c in ("悲观","中性","乐观") if c in q),"中性")
        args={"case":case}
        for token,key,suffix in (("提升","lift_pp","个百分点"),("费率","fee_pct","%")):
            match=re.search(token+r"\D{0,6}(\d+(?:\.\d+)?)\s*"+suffix,q)
            if match:
                args[key]=match[1]
        return "simulate_strategy_value",args,None
    if "归因" in q or "贡献因素" in q:
        sides=[k for token,k in (("消费者","consumer"),("商家","seller"),("量价","volume_price")) if token in q]
        if len(sides)!=1:
            return None,{},"请选择消费者、商家或量价视角。Codex 可分别调用三套。"
        return "analyze_gmv_drivers",{"side":sides[0],"comparison":"sensitivity_yoy" if "敏感" in q else "main_yoy"},None
    if "复购" in q and "履约" not in q:
        ns=re.findall(r"(30|60|90)\s*[日天]",q)
        if len(set(ns))!=1:
            return None,{},"请指定30、60或90日固定观察窗。"
        return "analyze_customer_value",{"window":int(ns[0])},None
    if "商家" in q:
        for tokens,view in ((("流转","恢复交易"),"flow"),(("分化","下降"),"paired"),(("风险","自然交易率"),"risk"),(("持续性","再次交易"),"window"),(("集中度",),"concentration")):
            if any(w in q for w in tokens):
                return "analyze_seller_value",{"view":view},None
    if "品类" in q:
        if any(w in q for w in ("重点","美容","礼品")):
            return "analyze_category",{"view":"focus"},None
        if "增长" in q:
            return "analyze_category",{},None
    if any(w in q for w in ("及时率","履约","运输")):
        view="association" if "复购" in q else "duration" if "时长" in q or "长尾" in q else "timely"
        return "analyze_fulfillment",{"view":view,"period":"current" if "本期" in q else "base" if "基期" in q else "main"},None
    dates=re.findall(r"\d{4}-\d{2}-\d{2}",q)
    kinds=[x for token,x in (("GMV","gmv"),("有效订单","effective_orders"),("下单量","orders"),("消费者数","consumers"),("成交商品数","products"),("交易商家数","sellers")) if token in q]
    if len(dates)==2 and len(kinds)==1:
        comparison="yoy" if "同比" in q else "mom" if "环比" in q else "none"
        return "query_business_metric",dict(metric=kinds[0],start=dates[0],end=dates[1],comparison=comparison),None
    return None,{},"请明确指标、比较目标和期间。基础查询接受起日和不含结束日。"

def ask(question):
    tool,args,message=route(question)
    if not tool:
        return tool,args,{"status":"clarify","reason":message}
    return tool,args,call(tool,args)

def execute_live(args):
    """隔离的验收命令。固定四个查询，禁止调用者传入SQL、库名、表名或路径。"""
    intervals=(("gmv","2018-02-01","2018-08-01"),("orders","2017-07-01","2017-08-01"),
               ("consumers","2018-04-01","2018-07-01"),("sellers","2018-06-01","2018-07-01"))
    checks=[]
    with connection(args,"Phase 07 固定模板对账",read_timeout=25) as conn, conn.cursor() as cur:
        check_server(cur)
        conn.database=SCHEMA
        cur.execute("SET SESSION max_execution_time=15000")
        conn.rollback()
        conn.start_transaction(readonly=True,consistent_snapshot=True,isolation_level="REPEATABLE READ")
        for metric,lo,hi in intervals:
            t,value,predicate=SCOPES[metric]
            sql=f"SELECT {value} FROM {t} WHERE {predicate} AND date_key>=%s AND date_key<%s"
            tick=perf_counter()
            cur.execute(sql,(lo,hi))
            actual=cur.fetchone()[0]
            expected=query(metric,lo,hi)["result"]["value"]
            checks.append(dict(query_id="A07_LIVE_"+metric,period=[lo,hi],seconds=round(perf_counter()-tick,4),
                               actual=actual,snapshot=expected,pass_check=actual==expected))
        conn.rollback()
    return {"status":"ok" if all(r["pass_check"] for r in checks) else "mismatch","checks":checks}

def stamp():
    return datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    connection_options(p)
    p.add_argument("--log",action="store_true",help="仅保存工具名、状态、时耗、证据和输出，省略原问题")
    modes=p.add_subparsers(dest="mode",required=True)
    k=modes.add_parser("call")
    k.add_argument("tool")
    k.add_argument("params",nargs="*")
    modes.add_parser("ask").add_argument("question")
    modes.add_parser("live-check")
    modes.add_parser("list")
    a=p.parse_args()
    tick=perf_counter()
    if a.mode=="list":
        out={"tools":list(TOOLS),"rule_mode":"ask","model_mode":"由Codex规划并调用call"}
    elif a.mode=="live-check":
        out=execute_live(a)
    elif a.mode=="ask":
        tool,params,out=ask(a.question)
        out={"mode":"rule_router","chosen_tool":tool,"output":out}
    else:
        params={}
        for item in a.params:
            key,sep,val=item.partition("=")
            if not sep or key in params or len(val)>150:
                p.error("参数须为唯一 key=value")
            params[key]=int(val) if key=="window" and val.isdigit() else val
        out=call(a.tool,params)
    envelope={"seconds":round(perf_counter()-tick,5),"run":out}
    payload=json.dumps(envelope,ensure_ascii=False,default=str)
    if a.log or a.mode=="live-check":
        LOGS.mkdir(parents=True,exist_ok=True)
        (LOGS/("run_"+stamp()+".json")).write_text(payload+"\n",encoding="utf-8")
    print(payload)

if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    run_main(main)
