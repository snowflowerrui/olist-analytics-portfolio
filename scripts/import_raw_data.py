"""初始化或按表导入原始层。数据库操作需要本机隐藏口令输入。"""
import argparse
import json

from raw_import_common import (
    COLLATION, LOCK, RECEIPT, SCHEMA, SOURCE_NO, CheckError, assert_database, assert_schema,
    check_hash, check_server, column_list, connection, connection_options,
    ddl_statements, manifest, preflight_sources, qualified,
    run_main, safe_error, signature, source_rows,
)


def check_permissions(cursor, required, tables=()):
    """核验常用直接授权，复杂角色需要由管理员在本机确认后走管理员流程。"""
    cursor.execute("SHOW GRANTS")
    grants = [row[0] for row in cursor.fetchall()]
    def applies(grant, privilege, table=None):
        if not grant.startswith("GRANT ") or " ON " not in grant or " TO " not in grant:
            return False
        words, rest = grant[6:].split(" ON ", 1)
        scope = rest.split(" TO ", 1)[0].replace(chr(96), "").replace("\\_", "_")
        scopes = {"*.*", SCHEMA + ".*"}
        if table is not None:
            scopes.add(SCHEMA + "." + table.name)
        return scope in scopes and (
            words == "ALL PRIVILEGES" or privilege in {v.strip() for v in words.split(",")}
        )

    for privilege in required:
        for table in tables or (None,):
            if not any(applies(grant, privilege, table) for grant in grants):
                raise CheckError(f"未核实项目范围的直接 {privilege} 权限，请由管理员核对现有授权")
    if any(g.startswith("REVOKE ") and SCHEMA.lower() in g.lower().replace("\\_", "_")
           for g in grants):
        raise CheckError("项目范围存在部分撤销授权，请由管理员核实后再执行")


def acquire_lock(cursor):
    cursor.execute("SELECT GET_LOCK(%s, 0)", (LOCK,))
    if cursor.fetchone() != (1,):
        raise CheckError("项目原始导入已有其他运行，停止")


def receipt_content(info, args, tables):
    return {"server_uuid": info[3], "port": args.port, "schema": SCHEMA,
            "sources": {t.name: t.sha256 for t in tables}}


def project_objects(cursor):
    cursor.execute(
        "SELECT TABLE_NAME, TABLE_TYPE FROM information_schema.TABLES "
        "WHERE TABLE_SCHEMA=%s ORDER BY TABLE_NAME", (SCHEMA,),
    )
    return cursor.fetchall()


def check_project(cursor, info):
    check_permissions(cursor, ("SELECT", "INSERT", "CREATE"))
    assert_database(cursor)
    objects = project_objects(cursor)
    print(f"服务器：{info[0]}；实际认证身份：{info[1]}")
    print(f"服务器字符集/排序规则：{info[4]}/{info[5]}")
    print(f"连接字符集/排序规则：{info[6]}/{info[7]}；SQL模式：{info[8]}")
    print(f"项目数据库：{SCHEMA}，utf8mb4/{COLLATION}；InnoDB 可用")
    print("已核验项目范围 SELECT、INSERT、CREATE。")
    print(f"项目库可见表或视图：{len(objects)} 个；"
          f"{'已有对象，仅在匹配本机初始化记录时方可续跑导入' if objects else '空表目录，可进入建表步骤'}")


def initialize(session, cursor, info, args, tables, statements):
    acquire_lock(cursor)
    check_permissions(cursor, ("SELECT", "CREATE"))
    assert_database(cursor)
    if RECEIPT.exists() or project_objects(cursor):
        raise CheckError("目标库已有可见表、视图或初始化记录，停止建表并保留现状")
    RECEIPT.parent.mkdir(exist_ok=True)
    # 目标数据库由负责人创建。CREATE TABLE 单独执行，失败后保留已创建对象。
    for table, statement in zip(tables, statements):
        cursor.execute(statement)
        print(f"已创建原始表：{table.name}", flush=True)
    assert_schema(cursor, tables)
    with RECEIPT.open("x", encoding="utf-8") as stream:
        json.dump(receipt_content(info, args, tables), stream, ensure_ascii=False, indent=2)
    session.rollback()
    print("DDL 完成并已保存本地初始化记载。运行 --import-data 才会导入。")


def table_size(cursor, table):
    cursor.execute(
        f"SELECT COUNT(*), MIN({SOURCE_NO}), MAX({SOURCE_NO}) FROM {qualified(table)}"
    )
    return cursor.fetchone()


def copy_batches(cursor, table, byte_limit):
    fields = len(table.columns) + 1
    query = (f"INSERT INTO {qualified(table)} ({column_list(table)}) "
             f"VALUES ({', '.join(['%s'] * fields)})")
    batch = []
    batch_bytes = 0
    written = 0
    batches = 0

    def write_batch():
        nonlocal written, batches
        try:
            cursor.executemany(query, batch)
            if cursor.rowcount != len(batch) or cursor.warning_count:
                raise CheckError("写入行数异常或产生 SQL 警告")
        except Exception as error:
            raise CheckError(
                f"{table.name}：第 {batches + 1} 批，逻辑记录 {batch[0][0]}–{batch[-1][0]}，"
                f"前批已写入但未提交 {written} 条，{safe_error(error)}"
            ) from None
        written += len(batch)
        batches += 1

    for row in source_rows(table):
        # 字节估计按最坏的转义倍率和分隔符计算，预留语句头部空间。
        cost = 64 + 2 * sum(len(value.encode("utf-8")) + 6 for value in row[1:])
        if cost > byte_limit:
            raise CheckError(f"{table.name}：记录 {row[0]} 超出当前批写字节预算")
        if batch and (len(batch) >= 1000 or batch_bytes + cost > byte_limit):
            write_batch()
            batch.clear()
            batch_bytes = 0
        batch.append(row)
        batch_bytes += cost
    if batch:
        write_batch()
    return written, batches


def import_tables(session, cursor, info, args, tables):
    acquire_lock(cursor)
    if not RECEIPT.is_file() or json.loads(RECEIPT.read_text(encoding="utf-8")) != receipt_content(info, args, tables):
        raise CheckError("未找到匹配的项目初始化记录，停止写入已存在的库")
    check_permissions(cursor, ("SELECT", "INSERT"), tables)
    assert_schema(cursor, tables)
    session.rollback()
    committed = []
    for table in tables:
        committing = False
        try:
            session.start_transaction()
            existing = table_size(cursor, table)
            if existing[0]:
                if existing != (table.count, 1, table.count):
                    raise CheckError(f"{table.name}：目标表非空且行数或序号不符")
                expected = signature(source_rows(table))
                cursor.execute(
                    f"SELECT {column_list(table)} FROM {qualified(table)} ORDER BY {SOURCE_NO}"
                )
                actual = signature(cursor)
                check_hash(table)
                if expected[0] != table.count or expected != actual:
                    raise CheckError(f"{table.name}：非空表签名不符")
                session.rollback()
                print(f"{table.name}：已有 {actual[0]} 条，签名一致，本次跳过", flush=True)
                continue

            written, batches = copy_batches(cursor, table, min(768 * 1024, info[10] // 2))
            if written != table.count or table_size(cursor, table) != (table.count, 1, table.count):
                raise CheckError(f"{table.name}：事务内行数或序号不符")
            cursor.execute(
                f"SELECT {column_list(table)} FROM {qualified(table)} WHERE {SOURCE_NO}=1"
            )
            if cursor.fetchall() != [next(source_rows(table))]:
                raise CheckError(f"{table.name}：首条记录保真检查失败")
            check_hash(table)
            committing = True
            session.commit()
            committing = False
            committed.append(table.name)
            print(f"{table.name}：记录 1–{written}，{batches} 批，成功提交 {written} 条", flush=True)
        except (Exception, KeyboardInterrupt) as error:
            try:
                session.rollback()
            except Exception:
                committing = True
            known = "、".join(committed) or "无"
            action = "提交或回滚状态不明，先用独立会话核验" if committing else "当前表已回滚"
            raise CheckError(
                f"{table.name}：{action}；本次已经提交的表：{known}；{safe_error(error)}"
            ) from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    connection_options(parser)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--local-check", action="store_true", help="仅核对本地哈希、表头及 DDL")
    modes.add_argument("--check", action="store_true", help="仅核验数据库环境和授权")
    modes.add_argument("--initialize", action="store_true", help="在负责人创建的空项目库中建九张原始表")
    modes.add_argument("--import-data", action="store_true", help="在本项目已初始化原始层写入")
    args = parser.parse_args()
    tables = manifest()
    preflight_sources(tables)
    statements = ddl_statements(tables)
    if args.local_check:
        print("九份 CSV 哈希、表头及九表 52 列 DDL 核验通过")
        return
    with connection(args) as session, session.cursor() as cursor:
        info = check_server(cursor)
        if args.check:
            check_project(cursor, info)
        elif args.initialize:
            initialize(session, cursor, info, args, tables, statements)
        else:
            import_tables(session, cursor, info, args, tables)


if __name__ == "__main__":
    run_main(main)
