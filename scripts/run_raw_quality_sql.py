"""运行 Task 05–06 项目库只读 SQL，将每段结果写入本机 JSONL。"""
import argparse
import json
import re
from pathlib import Path

from raw_import_common import (
    ROOT, SCHEMA, CheckError, assert_schema, check_server, connection,
    connection_options, manifest, run_main,
)

QUALITY_SQL = ROOT / "sql" / "phase02" / "05_06_raw_quality.sql"
RELATIONSHIP_SQL = ROOT / "scripts" / "task03_relationship_examples.sql"
OUTPUT = ROOT / ".olist-local" / "task05_06_mysql.jsonl"
CONTROLS = {"price": "13591643.70", "freight_value": "2251909.54", "payment_value": "16008872.12"}


def select_statements(text):
    text = re.sub(r"(?m)^--[^\n]*", "", text)
    statements = [part.strip() for part in text.split(";") if part.strip()]
    if any(not re.match(r"^(SELECT|WITH)\b", stmt, re.I) for stmt in statements):
        raise CheckError("审计脚本包含未批准的非查询语句")
    return statements


def queries():
    quality = QUALITY_SQL.read_text(encoding="utf-8-sig")
    new_queries = select_statements(quality)
    ids = re.findall(r"(?m)^-- (Q\d+) ", quality)
    if len(new_queries) != len(ids) or ids != [f"Q{i:02}" for i in range(1, 15)]:
        raise CheckError("质量脚本查询清单不符")
    old = RELATIONSHIP_SQL.read_text(encoding="utf-8-sig")
    reused = {}
    for match in re.finditer(r"(?ms)^-- ([0-9]+)\..*?(?=^-- [0-9]+\.|\Z)", old):
        if match.group(1) in {"3", "4", "6"}:
            for index, query in enumerate(select_statements(match.group()), 1):
                reused[f"R{match.group(1)}_{index}"] = query
    if set(reused) != {"R3_1", "R3_2", "R4_1", "R6_1", "R6_2", "R6_3"}:
        raise CheckError("既有关联或教学样例查询数量不符")
    return list(zip(ids, new_queries)) + list(reused.items())



def compare_with_python(results, baseline):
    """在独立 MySQL 执行结束后对照同一项目的本地证据。"""
    from collections import Counter
    from decimal import Decimal

    checks = []
    def record(label, actual, expected):
        checks.append({"检查": label, "一致": actual == expected,
                       "MySQL": actual if actual != expected else None,
                       "Python": expected if actual != expected else None})

    ref = baseline["phase01_recheck"]
    expected_keys = {}
    for table, profile in ref["profiles"].items():
        for k in profile["keys"]:
            expected_keys[(table, "+".join(k["fields"]))] = (
                profile["rows"], k["missing"], k["distinct"], k["repeated"], k["extra"]
            )
    expected_keys[("orders", "customer_id")] = (99441, 0, 99441, 0, 0)
    for row in results["Q02"]:
        key = (row["table_name"], row["candidate_key"])
        record("业务键 " + ".".join(key),
               tuple(int(row[f]) for f in ("checked_rows", "missing_rows", "distinct_valid_keys",
                                          "repeated_groups", "extra_rows")), expected_keys.get(key))
    record("候选键查询数", len(results["Q02"]), len(expected_keys))
    for row in results["R4_1"]:
        direction = "forward" if row["direction"] == "A→B" else "reverse"
        b = ref["links"][row["relation_id"]-1][direction]
        record(f"关系 {row['relation_id']} {row['direction']}",
               tuple(int(row[f]) for f in ("unmatched_rows","matched_once_rows","matched_multiple_rows",
                                          "max_target_rows","unmatched_nonempty_keys","missing_key_rows","inner_join_rows")),
               (*b["bins"], b["max"], b["keys"], b["missing"], b["join"]))
    record("关系方向数", len(results["R4_1"]), 18)
    for direction, name in [("customer_to_unique","forward"),("unique_to_customer","reverse")]:
        actual = {str(r["target_count"]): r["source_key_count"]
                  for r in results["R3_1"] if r["direction"]==direction}
        record(direction, actual, ref["identity"][name])
    record("映射缺失行", results["R3_2"][0]["missing_mapping_rows"], ref["identity"]["missing"])
    record("教学直接连接行数", results["R6_1"][0]["joined_rows"], ref["example"]["actual"])
    for f, k in [("repeated_item_amount","item_after"),("repeated_payment_amount","payment_after")]:
        record(f, str(results["R6_1"][0][f]), ref["example"][k])
    for f, k in [("item_amount","item_before"),("payment_amount","payment_before")]:
        record(f, str(results["R6_2"][0][f]), ref["example"][k])
    for r in results["Q03"]:
        group = baseline["status"][r["order_status"]]
        record("状态缺失 " + r["order_status"],
               [r["order_count"],int(r["missing_items"]),int(r["missing_payments"]),int(r["missing_reviews"])],
               [group.get(k,0) for k in ("全状态分母","无商品明细","无支付","无评价")])
    for name, group in baseline["breakdown"].items():
        rows = [r for r in results["Q04"] if r["reconciliation_class"]==name]
        record(name+" 订单数", sum(r["order_count"] for r in rows),group["订单"])
        for f,k in [("observed_price","可观测商品"),("observed_freight","可观测运费"),
                    ("observed_payment","可观测支付"),("both_present_delta","双方存在差额")]:
            a = sum((Decimal(r[f]) for r in rows if r[f] is not None), Decimal(0))
            record(name+" "+f, a,Decimal(group.get(k,0)))
    actual_daily = {}
    for r in results["Q08"]:
        if r["orders"]:
            actual_daily.setdefault(str(r["d"]), {})[r["order_status"]] = int(r["orders"])
    record("日度日期数", len(actual_daily), len(baseline["daily"]))
    record("日度分布差异日期",
           sorted(k for k in set(actual_daily)|set(baseline["daily"])
                  if actual_daily.get(k)!=baseline["daily"].get(k)), [])
    actual_dates = Counter()
    for r in results["Q06"]:
        for name in ("missing_count", "invalid_count"):
            actual_dates[r["field_name"],name] += int(r[name])
    for field, values in baseline["dates"].items():
        record(field+" 缺失",actual_dates[field,"missing_count"],values.get("缺失",0))
        record(field+" 非法",actual_dates[field,"invalid_count"],values.get("格式或历法异常",0))
    for label, group in baseline["time_intervals"].items():
        rows = [r for r in results["Q07"] if r["interval_name"]==label]
        record(label+" 时序", [sum(int(r[k]) for r in rows) for k in
                                ("comparable_orders","negative_orders","long_orders")],
               [group["可比较"],group.get("负间隔",0),
                sum(v for k,v in group.items() if k.startswith("超过"))])
    shipping = results["Q10"][0]
    record("截止日期超出下单上界", int(shipping["after_last_order_day"]),
           baseline["shipping"]["晚于最后下单日"])
    for r in results["Q11"]:
        grp = baseline["category"][r["category_type"]]
        record(r["category_type"]+" 明细", r["item_count"],grp["明细"])
        record(r["category_type"]+" 受影响明细金额",str(r["observed_price"]),grp["涉事明细商品金额"])
    geo = results["Q12"][0]
    record("地理重复",int(geo["duplicate_excess"]),ref["profiles"]["geolocation"]["duplicates"])
    record("多城市、多州邮编", [int(geo["multi_city_zip_codes"]),int(geo["multi_state_zip_codes"])],
           [ref["geography"]["multiple_cities"],ref["geography"]["multiple_states"]])
    unique_missing = {r["masked_order"] for r in results["Q13"]}
    record("脱敏未匹配订单定位无重复", len(unique_missing), len(results["Q13"]))
    record("评价作答超30日", int(results["Q14"][0]["long_answers"]), baseline["review_dates"]["作答间隔"].get("超过30日",0))
    return checks



def compact_relationships(cursor):
    """逐组核验关系，限制物化键宽度，保持字节级相等规则。"""
    dictionary = json.loads((ROOT / "docs" / "data_dictionary.json").read_text(encoding="utf-8-sig"))
    names = {t.name: t for t in manifest()}
    result = []
    for relation in dictionary["relationships"]:
        sides = []
        for endpoint in (relation["a"], relation["b"]):
            table = "raw_" + endpoint["table"]
            field = endpoint["field"]
            if table not in names or field not in names[table].columns:
                raise CheckError("关系定义超出已核验的表字段清单")
            cursor.execute(f"SELECT MAX(OCTET_LENGTH({field})) AS max_bytes FROM {table}")
            width = cursor.fetchone()["max_bytes"]
            if width is not None and width > 128:
                raise CheckError(f"{table}.{field} 超过窄键编码范围，停止核验")
            # 长度前缀区分尾部空格与补齐字节；实际键宽已由前置查询核验。
            key = (
                f"CASE WHEN {field} IS NULL OR REGEXP_LIKE({field},'^[[:space:]]*$') THEN NULL "
                f"ELSE CAST(CONCAT(LPAD(OCTET_LENGTH({field}),3,'0'),CAST({field} AS BINARY)) "
                f"AS BINARY(131)) END"
            )
            sides.append(f"SELECT {key} AS key_value,COUNT(*) AS n FROM {table} GROUP BY {key}")
        cursor.execute(f"""WITH a AS ({sides[0]}), b AS ({sides[1]}), matched AS (
            SELECT 'A→B' AS direction,a.key_value,a.n,COALESCE(b.n,0) AS targets
            FROM a LEFT JOIN b ON a.key_value=b.key_value
            UNION ALL
            SELECT 'B→A',b.key_value,b.n,COALESCE(a.n,0)
            FROM b LEFT JOIN a ON b.key_value=a.key_value
        )
        SELECT direction,SUM(n) AS total_rows,
               SUM(CASE WHEN targets=0 THEN n ELSE 0 END) AS unmatched_rows,
               SUM(CASE WHEN targets=1 THEN n ELSE 0 END) AS matched_once_rows,
               SUM(CASE WHEN targets>1 THEN n ELSE 0 END) AS matched_multiple_rows,
               COUNT(CASE WHEN targets=0 AND key_value IS NOT NULL THEN 1 END)
                   AS unmatched_nonempty_keys,
               SUM(CASE WHEN key_value IS NULL THEN n ELSE 0 END) AS missing_key_rows,
               MAX(targets) AS max_target_rows,
               ROUND(100.0*SUM(CASE WHEN targets>0 THEN n ELSE 0 END)/NULLIF(SUM(n),0),3)
                   AS coverage_pct,
               SUM(n*targets) AS inner_join_rows
        FROM matched GROUP BY direction ORDER BY direction""")
        result.extend(dict(row, relation_id=relation["id"]) for row in cursor.fetchall())
        print(f"R4_1：关系 {relation['id']} 已返回", flush=True)
    return result


def recover_prefix(plan):
    """只接受恰好在 R4_1 之前停止的日志，不覆盖原始运行证据。"""
    if not OUTPUT.is_file():
        raise CheckError("缺少原始运行结果")
    entries = [json.loads(line) for line in OUTPUT.read_text(encoding="utf-8").splitlines()]
    split = next(i for i, (label, _) in enumerate(plan) if label == "R4_1")
    if [row.get("query") for row in entries] != [label for label, _ in plan[:split]]:
        raise CheckError("现有日志不是预期的 R4 前缀，停止续跑")
    return entries, plan[split:]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    connection_options(parser)
    parser.add_argument("--local-check", action="store_true", help="仅核对查询清单，无数据库连接")
    parser.add_argument("--recover-r4", action="store_true", help="原进程已退出且日志停在 R3_2 时，独立续跑")
    args = parser.parse_args()
    plan = queries()
    if args.local_check:
        print(f"查询入口通过静态核验：{len(plan)} 条")
        return

    baseline_path = OUTPUT.with_name("task05_06_python.json")
    if not baseline_path.is_file():
        raise CheckError("请先准备本地 Python 对照证据")
    baseline = json.loads(baseline_path.read_text(encoding="utf-8-sig"))
    prefix, pending = recover_prefix(plan) if args.recover_r4 else ([], plan)
    target = OUTPUT.with_name("task05_06_mysql_recovered.jsonl") if prefix else OUTPUT
    results = {entry["query"]: entry["rows"] for entry in prefix}
    with connection(args, "Task 05–06 只读核验") as session, session.cursor(dictionary=True) as rows:
        # 通用结构检查依赖元组元数据，审计结果用字典写日志。
        with session.cursor() as metadata:
            check_server(metadata)
            assert_schema(metadata, manifest())
        session.database = SCHEMA
        session.rollback()
        session.start_transaction(isolation_level="REPEATABLE READ", readonly=True, consistent_snapshot=True)
        OUTPUT.parent.mkdir(exist_ok=True)
        with target.open("x", encoding="utf-8") as stream:
            for entry in prefix:
                stream.write(json.dumps(entry, ensure_ascii=False) + chr(10))
            stream.flush()
            for label, statement in pending:
                if prefix and label == "R4_1":
                    result = compact_relationships(rows)
                else:
                    rows.execute(statement)
                    result = rows.fetchall()
                results[label] = result
                stream.write(json.dumps({"query": label, "rows": result},
                                        ensure_ascii=False, default=str) + "\n")
                stream.flush()
                print(f"{label}：{len(result)} 行", flush=True)
                if label == "Q01":
                    observed = {r["field_name"]: str(r["amount_total"]) for r in result
                                if r["invalid_rows"] == 0}
                    if observed != CONTROLS:
                        raise CheckError("MySQL 金额合法性或控制总额与基准不符，后续查询已停止")
        session.rollback()
    checks = compare_with_python(results, baseline)
    with target.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({"crosschecks": checks}, ensure_ascii=False, default=str) + chr(10))
    differences = [c["检查"] for c in checks if not c["一致"]]
    print(f"已保存：{target.relative_to(ROOT)}，交叉核验 {len(checks)} 项，差异 {len(differences)} 项")
    if differences:
        raise CheckError("MySQL 与 Python 存在差异：" + "、".join(differences))


if __name__ == "__main__":
    run_main(main)
