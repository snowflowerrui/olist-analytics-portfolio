"""通过本机隐藏密码提示，只读检查已创建的 Olist 项目库。"""
import argparse

from import_raw_data import check_project
from raw_import_common import check_server, connection, connection_options, run_main


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    connection_options(parser)
    args = parser.parse_args()
    with connection(args, "项目库只读连接测试") as session, session.cursor() as cursor:
        check_project(cursor, check_server(cursor))


if __name__ == "__main__":
    run_main(main)
