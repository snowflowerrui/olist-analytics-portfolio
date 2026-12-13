"""第二批经营分析，复用第一批的认证、超时与续跑机制。"""
from raw_import_common import run_main
from run_phase03_04 import OUT, main
from summarize_phase03_04_batch02 import summarize

if __name__ == "__main__":
    run_main(lambda: main(
        files=("06_fulfillment.sql", "07_seller_followup.sql"),
        output_root=OUT / "batch02", summarize_batch=summarize,
    ))
