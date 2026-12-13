"""Olist 原始层的连接、源文件及结构契约。"""
import argparse
import csv
import getpass
import hashlib
import json
import re
import sys
import warnings
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Tuple

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "olist_business_analytics"
PROJECT_USER = "olist_analyst"
COLLATION = "utf8mb4_0900_bin"
SOURCE_NO = "source_record_no"
LOCK = SCHEMA + ":raw_import"
RECEIPT = ROOT / ".olist-local" / "raw_initialization.json"


class CheckError(Exception):
    """内容为可公开显示的审计错误，禁止包含凭据及原始单元格。"""


@dataclass(frozen=True)
class Table:
    name: str
    path: Path
    columns: Tuple[str, ...]
    count: int
    sha256: str
    profiles: tuple


def manifest():
    raw = ROOT / "data" / "raw"
    data = json.loads((ROOT / "docs" / "data_dictionary.json").read_text(encoding="utf-8-sig"))
    tables = []
    for entry in data["tables"]:
        filename = entry["source_file"]
        name = entry["planned_table_name"]
        profiles = tuple(entry["fields"])
        columns = tuple(item["name"] for item in profiles)
        if (not re.fullmatch(r"raw_[a-z_]+", name)
                or not re.fullmatch(r"[a-z_]+\.csv", filename)
                or any(not re.fullmatch(r"[a-z_]+", col) for col in columns)
                or SOURCE_NO in columns or len(columns) != len(set(columns))):
            raise CheckError("字典中存在不合规的文件名、表名或字段名")
        tables.append(Table(name, raw / filename, columns, entry["row_count"],
                            entry["source_sha256"], profiles))
    if (len(tables) != 9 or len({t.name for t in tables}) != 9
            or len({t.path for t in tables}) != 9
            or sum(len(t.columns) for t in tables) != 52):
        raise CheckError("字典的表或字段清单不符")
    if {t.path.name for t in tables} != {p.name for p in raw.glob("*.csv") if p.is_file()}:
        raise CheckError("原始目录CSV清单与九份基准不符")
    return tables


def file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check_hash(table):
    if file_hash(table.path) != table.sha256:
        raise CheckError(f"{table.name}：源文件 SHA-256 不符")


def source_rows(table):
    with table.path.open(encoding="utf-8-sig", errors="strict", newline="") as stream:
        reader = csv.reader(stream, delimiter=",", quotechar='"', doublequote=True, strict=True)
        if tuple(next(reader, [])) != table.columns:
            raise CheckError(f"{table.name}：表头或字段顺序不符")
        for number, values in enumerate(reader, 1):
            if len(values) != len(table.columns):
                raise CheckError(f"{table.name}：第 {number} 条逻辑记录字段数不符")
            yield (number, *values)


def preflight_sources(tables):
    for table in tables:
        check_hash(table)
        with table.path.open(encoding="utf-8-sig", errors="strict", newline="") as stream:
            if tuple(next(csv.reader(stream, strict=True), [])) != table.columns:
                raise CheckError(f"{table.name}：表头或字段顺序不符")


def identifier(value):
    return chr(96) + value + chr(96)


def qualified(table):
    return f"{identifier(SCHEMA)}.{identifier(table.name)}"


def column_list(table):
    return ", ".join(map(identifier, (SOURCE_NO, *table.columns)))


def connection_options(parser):
    parser.add_argument("--user", default=PROJECT_USER, help="本机 MySQL 账号，密码由隐藏提示输入")
    parser.add_argument("--port", type=int, default=3306, help="本机 MySQL 端口")


@contextmanager
def connection(args, access="写操作或环境核验", *, read_timeout=None):
    if args.user != PROJECT_USER or args.port != 3306:
        raise CheckError("数据库操作仅使用已批准的本机 olist_analyst 账号和 3306 端口")
    if not sys.stdin.isatty():
        raise CheckError("请在本机交互式终端输入密码")
    try:
        import mysql.connector
    except ImportError:
        raise CheckError("缺少驱动，请先在项目虚拟环境安装 requirements.txt") from None
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        password = getpass.getpass(f"MySQL 密码（{access}）：")
    try:
        session = mysql.connector.connect(
            host="127.0.0.1", port=args.port, user=args.user, password=password,
            charset="utf8mb4", collation=COLLATION, autocommit=False,
            get_warnings=True, raise_on_warnings=True, connection_timeout=8,
            read_timeout=read_timeout,
        )
    finally:
        del password
    try:
        yield session
    finally:
        session.close()


def safe_error(error):
    if isinstance(error, CheckError):
        return str(error)
    code = getattr(error, "errno", None)
    state = getattr(error, "sqlstate", None)
    return f"{type(error).__name__}，编号={code or '无'}，SQLSTATE={state or '无'}"


def server_info(cursor):
    cursor.execute(
        "SELECT VERSION(), CURRENT_USER(), CURRENT_ROLE(), @@server_uuid, "
        "@@character_set_server, @@collation_server, @@character_set_connection, "
        "@@collation_connection, @@SESSION.sql_mode, "
        "@@lower_case_table_names, @@GLOBAL.max_allowed_packet"
    )
    return cursor.fetchone()


def check_server(cursor):
    info = server_info(cursor)
    if info[1] != f"{PROJECT_USER}@127.0.0.1":
        raise CheckError("MySQL 实际认证身份与已批准的项目专用账号不符")
    modes = set(info[8].split(","))
    if (not info[0].startswith("8.0.") or info[6:8] != ("utf8mb4", COLLATION)
            or not modes.intersection({"STRICT_TRANS_TABLES", "STRICT_ALL_TABLES"})):
        raise CheckError("需 MySQL 8.0、连接字符集与排序规则正确，并启用严格会话模式")
    cursor.execute("SELECT SUPPORT FROM information_schema.ENGINES WHERE ENGINE='InnoDB'")
    engine = cursor.fetchone()
    if not engine or engine[0] not in {"YES", "DEFAULT"}:
        raise CheckError("当前 MySQL 未支持 InnoDB")
    cursor.execute(
        "SELECT PAD_ATTRIBUTE FROM information_schema.COLLATIONS WHERE COLLATION_NAME=%s",
        (COLLATION,),
    )
    if cursor.fetchone() != ("NO PAD",):
        raise CheckError("目标排序规则无法确认保留尾部空格的比较差别")
    return info


def assert_database(cursor):
    cursor.execute(
        "SELECT DEFAULT_CHARACTER_SET_NAME, DEFAULT_COLLATION_NAME "
        "FROM information_schema.SCHEMATA WHERE SCHEMA_NAME=%s", (SCHEMA,),
    )
    if cursor.fetchone() != ("utf8mb4", COLLATION):
        raise CheckError("目标库不存在、不可见或字符集/排序规则不符")


def assert_schema(cursor, tables, allowed_extra=()):
    assert_database(cursor)
    cursor.execute(
        "SELECT TABLE_NAME,TABLE_TYPE,ENGINE,TABLE_COLLATION "
        "FROM information_schema.TABLES WHERE TABLE_SCHEMA=%s", (SCHEMA,),
    )
    objects = set(cursor.fetchall())
    expected = {(t.name, "BASE TABLE", "InnoDB", COLLATION) for t in tables}
    # 默认仍要求纯 RAW 库；模型脚本必须显式声明允许的分析对象。
    extras = {r for r in objects if r[0] in allowed_extra}
    if objects - extras != expected:
        raise CheckError("目标库的九张原始表、引擎或排序规则不符")
    cursor.execute(
        "SELECT TRIGGER_NAME FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA=%s",
        (SCHEMA,),
    )
    if cursor.fetchall():
        raise CheckError("原始层存在非预期触发器")
    for table in tables:
        cursor.execute(
            "SELECT COLUMN_NAME,COLUMN_TYPE,IS_NULLABLE,COLLATION_NAME,COLUMN_DEFAULT,EXTRA "
            "FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s "
            "ORDER BY ORDINAL_POSITION", (SCHEMA, table.name),
        )
        expected = [(SOURCE_NO, "bigint unsigned", "NO", None, None, "")]
        expected.extend((name, "longtext", "YES", COLLATION, None, "") for name in table.columns)
        if cursor.fetchall() != expected:
            raise CheckError(f"{table.name}：字段结构与批准方案不符")
        cursor.execute(
            "SELECT CONSTRAINT_NAME,CONSTRAINT_TYPE FROM information_schema.TABLE_CONSTRAINTS "
            "WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s", (SCHEMA, table.name),
        )
        if cursor.fetchall() != [("PRIMARY", "PRIMARY KEY")]:
            raise CheckError(f"{table.name}：检测到未批准的约束")
        cursor.execute(
            "SELECT COLUMN_NAME FROM information_schema.KEY_COLUMN_USAGE "
            "WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND CONSTRAINT_NAME='PRIMARY' "
            "ORDER BY ORDINAL_POSITION", (SCHEMA, table.name),
        )
        if cursor.fetchall() != [(SOURCE_NO,)]:
            raise CheckError(f"{table.name}：技术主键不符")


def row_payload(values):
    return json.dumps(values, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def signature(rows):
    digest = hashlib.sha256()
    count = 0
    for count, row in enumerate(rows, 1):
        if row[0] != count:
            raise CheckError("记录序号不连续")
        digest.update(row_payload(row))
        digest.update(b"\n")
    return count, digest.hexdigest()


def ddl_statements(tables):
    text = (ROOT / "sql" / "01_create_tables.sql").read_text(encoding="utf-8-sig")
    statements = [s.strip() for s in re.sub(r"(?m)^--[^\n]*", "", text).split(";") if s.strip()]
    expected = []
    for table in tables:
        lines = [f"{identifier(SOURCE_NO)} BIGINT UNSIGNED NOT NULL"]
        lines.extend(f"{identifier(col)} LONGTEXT NULL" for col in table.columns)
        lines.append(f"PRIMARY KEY ({identifier(SOURCE_NO)})")
        expected.append(
            f"CREATE TABLE {qualified(table)} (" + ", ".join(lines) +
            f") ENGINE = InnoDB DEFAULT CHARACTER SET = utf8mb4 COLLATE = {COLLATION}"
        )
    collapse = lambda value: " ".join(value.split()).replace("( ", "(").replace(" )", ")")
    if list(map(collapse, statements)) != list(map(collapse, expected)):
        raise CheckError("DDL 与九表、52字段及技术主键契约不符")
    return statements


def run_main(main):
    try:
        main()
    except (Exception, KeyboardInterrupt) as error:
        print(f"停止：{safe_error(error)}", file=sys.stderr)
        raise SystemExit(1) from None
