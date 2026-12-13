"""使用一次本机登录运行经营分析，逐条原子保存聚合结果。"""
import argparse
import csv
import hashlib
import json
import re
from datetime import datetime
from time import perf_counter

from mysql.connector import Error
from raw_import_common import ROOT, SCHEMA, CheckError, check_server, connection, connection_options, run_main, safe_error
from run_phase02_model import check_contract, load_plan, redact_error
from summarize_phase03_04 import summarize

SQL = ROOT / "sql" / "phase03_04"
OUT = ROOT / ".olist-local" / "phase03_04"
FILES = (
    "01_overview.sql", "02_gmv_attribution.sql", "03_seller_value.sql",
    "04_customer_value.sql", "05_category.sql",
)


def queries(files=FILES, sql_dir=SQL):
    statements = {}
    for name in files:
        source = (sql_dir / name).read_text(encoding="utf-8-sig")
        parts = re.split(r"(?m)^-- \[(S\d{2}_[A-Z]+)\][^\n]*\n", source)
        if parts[0].strip() or len(parts) < 3:
            raise CheckError(f"{name} 缺少查询编号")
        for key, body in zip(parts[1::2], parts[2::2]):
            sql = re.sub(r"(?m)^--[^\n]*", "", body).strip()
            if key in statements or not sql.endswith(";") or ";" in sql[:-1] or not re.match(r"^(SELECT|WITH)\b", sql):
                raise CheckError(f"{key} 须为唯一编号的单条只读查询")
            statements[key] = sql[:-1]
    return statements


def model_evidence():
    local = ROOT / ".olist-local"
    for path in sorted(local.glob("phase02_model_verify_*.jsonl"), reverse=True):
        records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        if ([r.get("block") for r in records] == [*range(1, 11), None]
            and records[-1].get("status") == "独立验收通过"
            and all(r.get("rows") and all(row.get("passed") == 1 for row in r["rows"]) for r in records[:7])):
            return hashlib.sha256(path.read_bytes()).hexdigest()
    raise CheckError("未找到完整的 Phase 02 独立验收证据")


def export(cursor, target):
    temporary = target.with_suffix(".part")
    with temporary.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(cursor.column_names)
        count = 0
        for row in cursor:
            writer.writerow(row)
            count += 1
    if count == 0:
        raise CheckError(f"{target.stem} 无结果")
    temporary.replace(target)
    return count


def execute(args, plan, evidence, folder):
    with connection(args, "Phase 03—04 经营分析", read_timeout=(args.timeout_ms + 999)//1000 + 15) as session, session.cursor() as cursor:
        info = check_server(cursor)
        session.database = SCHEMA
        spec, *_ = load_plan()
        check_contract(cursor, spec)
        signature = {
            "server_uuid": info[3], "schema": SCHEMA, "model_evidence": evidence,
            "queries": {k: hashlib.sha256(v.encode()).hexdigest() for k, v in plan.items()},
        }
        folder.mkdir(parents=True, exist_ok=bool(args.resume))
        manifest = folder / "run.json"
        if manifest.exists():
            if json.loads(manifest.read_text(encoding="utf-8")) != signature:
                raise CheckError("续跑的服务器、模型证据或查询版本不同，请新开一批运行")
        else:
            manifest.write_text(json.dumps(signature, indent=2), encoding="utf-8")
        # 使用会话级限制覆盖带 CTE 的 SELECT。超时后维持同一个只读一致性快照。
        cursor.execute("SET SESSION max_execution_time=%s", (args.timeout_ms,))
        session.rollback()
        session.start_transaction(isolation_level="REPEATABLE READ", readonly=True, consistent_snapshot=True)
        errors = []
        for idx, (key, sql) in enumerate(plan.items(), 1):
            target = folder / f"{key}.csv"
            if target.exists():
                print(f"[{idx}/{len(plan)}] {key} 已保存，跳过", flush=True)
                continue
            print(f"[{idx}/{len(plan)}] {key} 查询中", flush=True)
            start = perf_counter()
            try:
                cursor.execute(sql)
                count = export(cursor, target)
                message = f"{key} 已保存 {count} 行，{perf_counter()-start:.2f}s"
            except (Error, CheckError) as err:
                message = f"{key} 失败 {safe_error(err)} | {redact_error(err)}"
                errors.append(key)
            print(message, flush=True)
            with (folder / "progress.log").open("a", encoding="utf-8") as stream:
                stream.write(message + "\n")
            if errors and not session.is_connected():
                break
        if session.is_connected():
            session.rollback()
        if errors:
            raise CheckError("未完成查询 " + "、".join(errors) + "。请用相同批次 --resume 续跑")


def main(files=FILES, output_root=OUT, summarize_batch=summarize, sql_dir=SQL):
    parser = argparse.ArgumentParser(description=__doc__)
    connection_options(parser)
    parser.add_argument("--local-check", action="store_true")
    parser.add_argument("--resume", metavar="批次名称")
    parser.add_argument("--timeout-ms", type=int, default=90000)
    args = parser.parse_args()
    if args.timeout_ms <= 0:
        raise CheckError("超时毫秒数须大于零")
    plan = queries(files, sql_dir)
    evidence = model_evidence()
    if args.local_check:
        print(f"前置通过，{len(files)} 个专题，{len(plan)} 条只读语句")
        return
    stamp = args.resume or datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    if not re.fullmatch(r"\d{8}_\d{6}_\d{6}", stamp):
        raise CheckError("请输入原运行输出的批次名称")
    folder = output_root / stamp
    print(f"运行批次 {stamp}，结果目录 {folder}", flush=True)
    if args.resume and not (folder / "run.json").is_file():
        raise CheckError("续跑批次不存在或尚未完成首次认证")
    if args.resume:
        previous = json.loads((folder / "run.json").read_text(encoding="utf-8"))
        fingerprints = {k: hashlib.sha256(v.encode()).hexdigest() for k, v in plan.items()}
        if previous.get("queries") != fingerprints or previous.get("model_evidence") != evidence:
            raise CheckError("查询版本或模型验收证据已变更，请新开一批运行")
    if not args.resume or not all((folder / f"{key}.csv").is_file() for key in plan):
        execute(args, plan, evidence, folder)
    summarize_batch(folder)
    print(f"已完成全部查询和对账，集中报告见 {folder / 'REPORT.md'}", flush=True)


if __name__ == "__main__":
    run_main(main)
