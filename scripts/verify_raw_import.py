"""以独立只读会话核对原始表，逐行验证全部字段并输出对账报告。"""
import argparse
import hashlib
import json
import re
from datetime import datetime
from decimal import Decimal
from itertools import zip_longest

from raw_import_common import (
    SOURCE_NO, CheckError, assert_schema, check_hash, check_server, column_list,
    connection, connection_options, manifest, preflight_sources, qualified,
    row_payload, run_main, source_rows,
)

AMOUNTS = {
    "raw_order_items": {"price": Decimal("13591643.70"), "freight_value": Decimal("2251909.54")},
    "raw_order_payments": {"payment_value": Decimal("16008872.12")},
}
NUMBER = re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?")
MONEY = re.compile(r"[+-]?[0-9]{1,10}(?:\.[0-9]{1,2})?")
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def add_amounts(row, positions, totals):
    for column, pos in positions.items():
        value = row[pos]
        if not isinstance(value, str) or not MONEY.fullmatch(value):
            raise CheckError(f"{column} 出现不符合金额文本契约的值")
        totals[column] += Decimal(value)


def amount_controls(table):
    expected = AMOUNTS.get(table.name, {})
    totals = dict.fromkeys(expected, Decimal(0))
    positions = {column: table.columns.index(column) + 1 for column in totals}
    return expected, totals, positions


def bounds_check(field, distinct):
    expected = field["observed_range"]
    if not expected:
        return None
    low, high = expected.split(" 至 ", 1)
    try:
        if field["raw_text_format"] == "日期时间样式文本":
            def convert(value):
                parsed = datetime.strptime(value, TIME_FORMAT)
                if parsed.strftime(TIME_FORMAT) != value:
                    raise ValueError
                return parsed
            values = [convert(value) for value in distinct]
        else:
            if not all(NUMBER.fullmatch(value) for value in distinct):
                return False
            convert = Decimal
            values = [convert(value) for value in distinct]
        return bool(values) and min(values) == convert(low) and max(values) == convert(high)
    except (ValueError, ArithmeticError):
        return False


def audit_table(table, rows):
    expected_amounts, totals, positions = amount_controls(table)
    blank = [0] * len(table.columns)
    space_only = [0] * len(table.columns)
    nulls = [0] * len(table.columns)
    literal_null = [0] * len(table.columns)
    distinct = [set() for _ in table.columns]
    source_digest = hashlib.sha256()
    db_digest = hashlib.sha256()
    source_count = db_count = mismatches = 0
    mismatch_first = None
    first_sample = None
    amount_issue = None

    for ordinal, (original, loaded) in enumerate(zip_longest(source_rows(table), rows), 1):
        if original != loaded:
            mismatches += 1
            if mismatch_first is None:
                mismatch_first = ordinal
        if original is not None:
            source_count += 1
            source_digest.update(row_payload(original) + b"\n")
        if loaded is None:
            continue
        db_count += 1
        db_digest.update(row_payload(loaded) + b"\n")
        if first_sample is None:
            first_sample = hashlib.sha256(row_payload(loaded[1:])).hexdigest()
        for i, value in enumerate(loaded[1:]):
            if value is None:
                nulls[i] += 1
            elif value == "":
                blank[i] += 1
            elif not value.strip():
                space_only[i] += 1
            else:
                literal_null[i] += value == "NULL"
                distinct[i].add(value)
        if amount_issue is None:
            try:
                add_amounts(loaded, positions, totals)
            except CheckError as error:
                amount_issue = f"记录 {loaded[0]}：{error}"

    check_hash(table)
    fields = []
    for i, field in enumerate(table.profiles):
        missing = blank[i] + space_only[i] + nulls[i]
        rate = 100 * missing / db_count if db_count else 0
        expected_rate = float(field["missing_rate_pct"].rstrip("%"))
        bounds_ok = bounds_check(field, distinct[i])
        fields.append({
            "字段": field["name"], "SQL空值": nulls[i], "空字符串": blank[i],
            "纯空白": space_only[i], "字面NULL": literal_null[i],
            "非空不同值": len(distinct[i]), "缺失率": round(rate, 3), "范围通过": bounds_ok,
            "通过": (nulls[i] == 0 and abs(rate - expected_rate) <= 0.0005001
                   and len(distinct[i]) == field["distinct_nonempty_values"]
                   and bounds_ok is not False)
        })
    if not amount_issue and totals != expected_amounts:
        amount_issue = "金额控制总额与本地基准不符"
    passed = (source_count == db_count == table.count and mismatches == 0
              and source_digest.digest() == db_digest.digest()
              and all(field["通过"] for field in fields) and not amount_issue)
    return {
        "表": table.name, "CSV记录数": source_count, "MySQL记录数": db_count,
        "基准记录数": table.count, "差异行": mismatches, "首个差异逻辑位置": mismatch_first,
        "CSV全量签名": source_digest.hexdigest(), "MySQL全量签名": db_digest.hexdigest(),
        "首条数据库记录签名": first_sample, "字段": fields,
        "金额控制": {k: str(v) for k, v in totals.items()} if not amount_issue else {},
        "金额问题": amount_issue, "通过": passed,
    }


def report(results):
    print("| 数据表 | CSV记录数 | MySQL记录数 | 行数差异 | 字段核验 | 金额核验 | 其他质量核验 | 验收状态 |")
    print("|---|---:|---:|---:|---|---|---|---|")
    for r in results:
        field_status = "通过" if all(f["通过"] for f in r["字段"]) else "差异"
        amount_status = "差异" if r["金额问题"] else ("通过" if r["金额控制"] else "不适用")
        print(f"| {r['表']} | {r['CSV记录数']} | {r['MySQL记录数']} | "
              f"{r['MySQL记录数'] - r['CSV记录数']} | {field_status} | {amount_status} | "
              f"有内容或定位差异的行：{r['差异行']} | {'通过' if r['通过'] else '待处理'} |")
    print("\n详细证据（脱敏 JSON）：")
    print(json.dumps(results, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    connection_options(parser)
    parser.add_argument("--local-check", action="store_true", help="仅复算本地三项金额控制")
    args = parser.parse_args()
    tables = manifest()
    preflight_sources(tables)
    if args.local_check:
        for table in tables:
            expected, totals, positions = amount_controls(table)
            if expected:
                for row in source_rows(table):
                    add_amounts(row, positions, totals)
                if totals != expected:
                    raise CheckError(f"{table.name}：本地金额控制总额不符")
                print(table.name, {field: str(value) for field, value in totals.items()})
        return

    results = []
    with connection(args, "独立只读对账") as session, session.cursor() as cursor:
        check_server(cursor)
        assert_schema(cursor, tables)
        session.rollback()
        session.start_transaction(isolation_level="REPEATABLE READ", consistent_snapshot=True, readonly=True)
        for table in tables:
            cursor.execute(f"SELECT {column_list(table)} FROM {qualified(table)} ORDER BY {SOURCE_NO}")
            results.append(audit_table(table, cursor))
        session.rollback()
    report(results)
    if not all(r["通过"] for r in results):
        raise CheckError("存在导入差异，请按报告定位并复核，不应判定通过")


if __name__ == "__main__":
    run_main(main)
