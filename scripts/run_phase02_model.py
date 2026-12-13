"""构建并验证 Phase 02 已批准的分析层。仅操作指定项目数据库。"""
import argparse
import hashlib
import json
import re
from datetime import datetime
from time import perf_counter

from import_raw_data import check_permissions
from raw_import_common import (
    ROOT, SCHEMA, CheckError, assert_schema, check_server, connection,
    connection_options, manifest, preflight_sources, run_main, safe_error,
    column_list, qualified, signature, source_rows,
)
from run_raw_quality_sql import compare_with_python, queries, select_statements

BASE = ROOT / "sql" / "phase02"
LOCAL = ROOT / ".olist-local"
RECEIPT = LOCAL / "phase02_model_initialized.json"
DDL = BASE / "08_model_ddl.sql"
LOAD = BASE / "08_model_load.sql"
VERIFY = BASE / "09_model_validation.sql"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def prerequisite():
    original = [json.loads(s) for s in (LOCAL / "task05_06_mysql.jsonl")
                .read_text(encoding="utf-8").splitlines()]
    recovered = LOCAL / "task05_06_mysql_recovered.jsonl"
    if recovered.exists():
        data = [json.loads(s) for s in recovered.read_text(encoding="utf-8").splitlines()]
        if data[:len(original)] != original:
            raise CheckError("已恢复的 MySQL 证据与原始前缀不一致")
    else:
        data = original
    if [r.get("query") for r in data[:-1]] != [k for k, _ in queries()]:
        raise CheckError("Task 05–06 的 20 条 MySQL 查询证据未齐全")
    baseline = read_json(LOCAL / "task05_06_python.json")
    compared = compare_with_python({r["query"]: r["rows"] for r in data[:-1]}, baseline)
    if data[-1].get("crosschecks") != compared or len(compared) != 112 or not all(
        r["一致"] for r in compared
    ):
        raise CheckError("Task 05–06 的 MySQL/Python 交叉核验未通过")


def read_sql(path):
    return [v.strip() for v in re.sub(r"(?m)^--[^\n]*", "",
            path.read_text(encoding="utf-8-sig")).split(";") if v.strip()]


def load_plan():
    create = read_sql(DDL)
    load = read_sql(LOAD)
    verify = read_sql(VERIFY)
    spec = read_json(BASE / "08_model_contract.json")
    names = list(spec)
    if len(names) != 14 or any(not re.fullmatch(r"(?:stg|dim|fct)_[a-z_]+", name) for name in names):
        raise CheckError("分析层契约异常")
    for statements, prefix in [(create, "CREATE TABLE"), (load, "INSERT INTO")]:
        matches = [re.match(prefix+r" ([a-z_]+) \(", s) for s in statements]
        if not all(matches) or [m.group(1) for m in matches] != names:
            raise CheckError(f"{prefix} 的目标或执行顺序与模型契约不符")
    if len(verify) != 10 or any(not re.match(r"^(SELECT|WITH|EXPLAIN SELECT)\b", x) for x in verify):
        raise CheckError("验收 SQL 只能执行只读诊断")
    return spec, create, load, verify


def model_objects(cursor):
    cursor.execute(
        "SELECT TABLE_NAME, TABLE_TYPE, ENGINE,TABLE_COLLATION "
        "FROM information_schema.TABLES WHERE TABLE_SCHEMA=%s", (SCHEMA,),
    )
    return {r[0]: r[1:] for r in cursor.fetchall() if r[0].startswith(("stg_", "dim_", "fct_"))}


def check_contract(cursor, spec):
    objects = model_objects(cursor)
    expected = {table: ("BASE TABLE", "InnoDB", "utf8mb4_0900_bin") for table in spec}
    if objects != expected:
        raise CheckError("分析层对象、引擎或排序规则与契约不一致")
    for table, rule in spec.items():
        cursor.execute(
            "SELECT COLUMN_NAME,COLUMN_TYPE,IS_NULLABLE,COLLATION_NAME,COLUMN_DEFAULT,EXTRA "
            "FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=%s "
            "AND TABLE_NAME=%s ORDER BY ORDINAL_POSITION", (SCHEMA, table),
        )
        actual_columns = cursor.fetchall()
        if [r[0] for r in actual_columns] != rule["cols"]:
            raise CheckError(f"{table} 的列顺序或列名不符")
        ddl = next(stmt for stmt in read_sql(DDL) if stmt.startswith(f"CREATE TABLE {table} ("))
        expected_columns = []
        text_types = {"CHAR", "VARCHAR", "TINYTEXT", "TEXT", "MEDIUMTEXT", "LONGTEXT"}
        for line in ddl.splitlines()[1:]:
            match = re.fullmatch(r"\s*([a-z_]+) ([A-Z]+(?:\([0-9,]+\))?(?: UNSIGNED)?)( NOT NULL)?,?", line)
            if match:
                name, kind, required = match.groups()
                collation = "utf8mb4_0900_bin" if kind.split("(", 1)[0] in text_types else None
                expected_columns.append((name, kind.lower(), "NO" if required else "YES", collation, None, ""))
        if actual_columns != expected_columns:
            differences = [
                f"{want[0]}.{attribute}（预期 {expected_value}，实际 {actual_value}）"
                for want, got in zip(expected_columns, actual_columns)
                for attribute, expected_value, actual_value in zip(
                    ("COLUMN_NAME", "COLUMN_TYPE", "IS_NULLABLE", "COLLATION_NAME", "COLUMN_DEFAULT", "EXTRA"),
                    want, got
                )
                if expected_value != actual_value
            ]
            detail = "、".join(differences) or "DDL 列定义解析数量不符"
            raise CheckError(f"{table} 结构契约不符：{detail}")
        cursor.execute(
            "SELECT INDEX_NAME,COLUMN_NAME FROM information_schema.STATISTICS "
            "WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s ORDER BY INDEX_NAME,SEQ_IN_INDEX",
            (SCHEMA, table),
        )
        found = {}
        for index, column in cursor.fetchall():
            found.setdefault(index, []).append(column)
        if found != {"PRIMARY": rule["pk"], **{v[0]: v[1:] for v in rule["idx"]}}:
            raise CheckError(f"{table} 的主键或索引不符")



def redact_error(value):
    """保留完整错误结构，屏蔽引号中的数据值和可能的凭据字段。"""
    value = re.sub(r"(?i)(password|passwd|pwd)\s*[=:]\s*\S+", r"\1=[已隐藏]", str(value))
    value = re.sub(r"'(?:''|\\.|[^'])*'", "'[值已隐藏]'", value)
    value = re.sub(r'"(?:\\.|[^"])*"', '"[值已隐藏]"', value)
    return re.sub(r"\b[0-9a-fA-F]{32}\b", "[标识已隐藏]", value)


def event(stream, **values):
    stream.write(json.dumps(values, ensure_ascii=False, default=str) + "\n")
    stream.flush()


def failure(stream, stage, sql_id, err):
    event(stream, status="失败", stage=stage, sql_id=sql_id,
          error_type=type(err).__name__, errno=getattr(err, "errno", None),
          sqlstate=getattr(err, "sqlstate", None), message=redact_error(err))
    print(f"失败阶段={stage}；SQL={sql_id}；{type(err).__name__}；"
          f"编号={getattr(err, 'errno', None)}；SQLSTATE={getattr(err, 'sqlstate', None)}；"
          f"{redact_error(err)}", flush=True)


def explain_checked(session, cursor, statement):
    """只对 EXPLAIN 显式分级诊断；写入及普通 SELECT 保持原严格警告策略。"""
    if not re.match(r"^EXPLAIN SELECT\b", statement):
        raise CheckError("诊断专用入口只接受 EXPLAIN SELECT")
    old_raise, old_get = session.raise_on_warnings, session.get_warnings
    try:
        # 暂停驱动自动升级，以便读取服务器提供的真实 Level、Code、Message。
        session.raise_on_warnings = False
        session.get_warnings = False
        cursor.execute(statement)
        rows = cursor.fetchall()
        cursor.execute("SHOW WARNINGS")
        diagnostics = cursor.fetchall()
        unexpected = [r for r in diagnostics
                      if r.get("Level") != "Note" or r.get("Code") != 1003]
        if unexpected:
            raise CheckError("EXPLAIN 含非白名单诊断：" + redact_error(unexpected))
        return rows, [{**r, "Message": redact_error(r.get("Message", ""))}
                      for r in diagnostics]
    finally:
        session.get_warnings = old_get
        session.raise_on_warnings = old_raise


def inspect_state(session, cursor, spec, create, verification, info, tables, stream):
    """一次性只读检查恢复条件；不建表、不写入、不清空。"""
    objects = model_objects(cursor)
    event(stream, stage="对象清单", existing=sorted(objects),
          missing=sorted(set(spec) - set(objects)))
    contract_ok = False
    try:
        check_contract(cursor, spec)
        contract_ok = True
        event(stream, stage="结构契约", passed=True)
    except CheckError as err:
        failure(stream, "结构契约", "information_schema", err)
    session.rollback()
    session.start_transaction(isolation_level="REPEATABLE READ", readonly=True,
                              consistent_snapshot=True)
    counts = {}
    for table in spec:
        if table in objects and objects[table][0] == "BASE TABLE":
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            counts[table] = cursor.fetchone()[0]
            cursor.execute(f"SHOW CREATE TABLE {table}")
            event(stream, stage="实际表结构", table=table, ddl=cursor.fetchone()[1])
    event(stream, stage="分析层实际行数", counts=counts)
    raw_ok = True
    for table in tables:
        csv_count, csv_hash = signature(source_rows(table))
        cursor.execute(f"SELECT {column_list(table)} FROM {qualified(table)} ORDER BY source_record_no")
        db_count, db_hash = signature(cursor)
        passed = (csv_count, csv_hash) == (db_count, db_hash)
        raw_ok = raw_ok and passed
        event(stream, stage="RAW全量保真", table=table.name, passed=passed,
              csv_count=csv_count, db_count=db_count, csv_sha256=csv_hash, db_sha256=db_hash)
        print(f"RAW 只读核验 {table.name}：{'一致' if passed else '差异'}", flush=True)
    # 空表也能复现 EXPLAIN 诊断，不必重跑数据填充。
    if contract_ok:
        with session.cursor(dictionary=True) as diagnostic_cursor:
            for i, statement in enumerate(verification[8:], 9):
                try:
                    rows, notes = explain_checked(session, diagnostic_cursor, statement)
                    event(stream, stage="EXPLAIN诊断", block=i, rows=rows, diagnostics=notes)
                except Exception as err:
                    failure(stream, "EXPLAIN诊断", f"09_model_validation.sql#{i}", err)
                    raise
    session.rollback()
    fingerprint = {"server_uuid": info[3], "schema": SCHEMA,
                   "ddl": hashlib.sha256(DDL.read_bytes()).hexdigest(),
                   "load": hashlib.sha256(LOAD.read_bytes()).hexdigest()}
    receipt_ok = RECEIPT.exists() and read_json(RECEIPT) == fingerprint
    safe = contract_ok and raw_ok and receipt_ok and len(counts) == 14 and not any(counts.values())
    event(stream, status="只读检查完成", safe_to_build=safe, receipt_matches=receipt_ok,
          raw_unchanged=raw_ok)
    print("可安全复用空表运行 --build" if safe else
          "禁止直接重写：请依据状态证据评审；所有表均已保留", flush=True)
    if not safe:
        raise CheckError("只读检查未满足安全重建条件，不得自动进入 --build")


def report_checks(session, verification, stream):
    failed = []
    with session.cursor(dictionary=True) as cursor:
        for i, statement in enumerate(verification, 1):
            clock = perf_counter()
            notes = []
            try:
                if statement.startswith("EXPLAIN SELECT"):
                    rows, notes = explain_checked(session, cursor, statement)
                else:
                    cursor.execute(statement)
                    rows = cursor.fetchall()
            except (Exception, KeyboardInterrupt) as err:
                failure(stream, "模型核验", f"09_model_validation.sql#{i}", err)
                raise
            seconds = round(perf_counter() - clock, 3)
            if i <= 7:
                if not rows:
                    failed.append(f"检查 {i} 无证据")
                failed.extend(r["name"] for r in rows if r.get("passed") != 1)
            elif i == 8 and (len(rows) != 5 or any(r["valid_count"] <= 0 for r in rows)):
                failed.append("五个履约分位输出不全")
            stream.write(json.dumps({"block": i, "seconds": seconds, "rows": rows, "diagnostics": notes},
                                    ensure_ascii=False, default=str) + "\n")
            stream.flush()
            print(f"核验组 {i}：{len(rows)} 行，{seconds}s", flush=True)
    if failed:
        raise CheckError("核验差异：" + "、".join(failed))


def build(session, cursor, spec, create, load, verification, info, stream):
    cursor.execute("SELECT GET_LOCK(%s,0)", (SCHEMA + ":phase02_model",))
    if cursor.fetchone() != (1,):
        raise CheckError("已有模型执行会话")
    existing = model_objects(cursor)
    fingerprint = {
        "server_uuid": info[3], "schema": SCHEMA,
        "ddl": hashlib.sha256(DDL.read_bytes()).hexdigest(),
        "load": hashlib.sha256(LOAD.read_bytes()).hexdigest(),
    }
    if not existing:
        if RECEIPT.exists():
            raise CheckError("存在旧初始化记录，请先核实环境")
        check_permissions(cursor, ("SELECT", "CREATE", "INSERT"))
        for n, (statement, table) in enumerate(zip(create, spec), 1):
            try:
                cursor.execute(statement)
            except Exception as err:
                failure(stream, "创建分析表（DDL不可普通回滚）", f"08_model_ddl.sql#{n}:{table}", err)
                raise
            print(f"创建 {table} 完成", flush=True)
        check_contract(cursor, spec)
        with RECEIPT.open("x", encoding="utf-8") as receipt:
            json.dump(fingerprint, receipt, ensure_ascii=False)
    else:
        if not RECEIPT.exists() or read_json(RECEIPT) != fingerprint:
            raise CheckError("已有分析层对象且无匹配初始化记录，保留现场")
        check_contract(cursor, spec)
    check_permissions(cursor, ("SELECT", "INSERT"))
    empty = []
    for table in spec:
        cursor.execute(f"SELECT EXISTS(SELECT 1 FROM {table} LIMIT 1)")
        empty.append(cursor.fetchone() == (0,))
    if not all(empty):
        raise CheckError("存在非空分析表，停止重写。若前次提交已完成，改用 --verify")
    session.rollback()
    session.start_transaction(isolation_level="REPEATABLE READ")
    commit_started = False
    try:
        for n, (statement, table) in enumerate(zip(load, spec), 1):
            start = perf_counter()
            try:
                cursor.execute(statement)
            except (Exception, KeyboardInterrupt) as err:
                failure(stream, "模型填充", f"08_model_load.sql#{n}:{table}", err)
                raise
            event = {"table": table, "uncommitted_rows": cursor.rowcount,
                     "seconds": round(perf_counter() - start, 3)}
            stream.write(json.dumps(event, ensure_ascii=False) + "\n")
            stream.flush()
            print(f"{table} 待提交行数 {cursor.rowcount}，{event['seconds']}s", flush=True)
        report_checks(session, verification, stream)
        commit_started = True
        session.commit()
    except (Exception, KeyboardInterrupt) as err:
        failure(stream, "事务提交" if commit_started else "模型事务", "commit" if commit_started else "load/verify", err)
        try:
            session.rollback()
        except Exception:
            commit_started = True
        status = "提交或回滚状态待独立核实" if commit_started else "本次模型写入已回滚"
        event(stream, status=status)
        raise CheckError(status + "；" + safe_error(err)) from None
    stream.write(json.dumps({"status": "已提交，待独立验收"}, ensure_ascii=False) + "\n")
    print("模型已提交，请从独立连接运行 --verify。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    connection_options(parser)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--local-check", action="store_true", help="仅核实前置证据与 SQL 清单")
    modes.add_argument("--inspect", action="store_true", help="一次性只读检查14表结构行数、RAW全量签名和EXPLAIN诊断")
    modes.add_argument("--build", action="store_true", help="创建并构建分析层")
    modes.add_argument("--verify", action="store_true", help="独立只读验收")
    args = parser.parse_args()
    prerequisite()
    tables = manifest()
    preflight_sources(tables)
    spec, create, load, verification = load_plan()
    if args.local_check:
        print("前置通过：20 条已运行查询、112 项零差异；14 个模型对象、10 组验收 SQL")
        return
    with connection(args, "Phase 02 分析层") as session, session.cursor() as cursor:
        info = check_server(cursor)
        assert_schema(cursor, tables, allowed_extra=spec)
        session.database = SCHEMA
        session.rollback()
        LOCAL.mkdir(exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        mode = "inspect" if args.inspect else ("build" if args.build else "verify")
        output = LOCAL / f"phase02_model_{mode}_{stamp}.jsonl"
        print(f"本次证据：{output.relative_to(ROOT)}", flush=True)
        with output.open("x", encoding="utf-8") as stream:
            try:
                if args.inspect:
                    inspect_state(session, cursor, spec, create, verification, info, tables, stream)
                elif args.build:
                    build(session, cursor, spec, create, load, verification, info, stream)
                else:
                    check_contract(cursor, spec)
                    session.rollback()
                    session.start_transaction(isolation_level="REPEATABLE READ", readonly=True, consistent_snapshot=True)
                    report_checks(session, verification, stream)
                    session.rollback()
                    event(stream, status="独立验收通过")
            except (Exception, KeyboardInterrupt) as err:
                failure(stream, mode, "流程入口或已记录的内部SQL", err)
                raise
        print(f"证据：{output.relative_to(ROOT)}")


if __name__ == "__main__":
    run_main(main)
