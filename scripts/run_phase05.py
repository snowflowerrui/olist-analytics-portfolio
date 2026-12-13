"""Phase 05 历史截点基线，复用只读连接和逐条恢复。"""
from raw_import_common import ROOT, run_main
from run_phase03_04 import main
from phase05_baseline import summarize

if __name__ == "__main__":
    run_main(lambda: main(
        files=("01_seller_decision_baseline.sql",),
        output_root=ROOT / ".olist-local" / "phase05",
        summarize_batch=summarize, sql_dir=ROOT / "sql" / "phase05",
    ))
