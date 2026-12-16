"""第 7 周：一键复现脚本

依次执行：数据抓取（可选）→ 面板构建 → 信用利差事件 → 行业敏感度 → 事件研究 → 看板生成 → 数据校验

用法：
    python scripts/run_all.py              # 全流程（含在线抓取）
    python scripts/run_all.py --skip-fetch # 仅用本地 data/raw 重建全部产出
"""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEPS = [
    ("data_fetcher.py", "抓取公开数据 → data/raw/"),
    ("build_panel.py", "清洗对齐 → data/panel_*.csv"),
    ("analyze_credit_events.py", "LPR 事件与信用利差响应"),
    ("analyze_sector_beta.py", "行业利率敏感度回归"),
    ("event_study.py", "降息事件研究 CAR"),
    ("build_dashboard.py", "生成 index.html"),
    ("validate_data.py", "数据与产出校验"),
]


def main():
    skip_fetch = "--skip-fetch" in sys.argv
    for script, desc in STEPS:
        if script == "data_fetcher.py" and skip_fetch:
            print(f"[skip] {script} ({desc})")
            continue
        t0 = time.time()
        print(f"\n>>> [{script}] {desc}")
        r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", script)])
        if r.returncode != 0:
            print(f"!! {script} 失败（exit {r.returncode}），流程中止")
            sys.exit(r.returncode)
        print(f"<<< 完成，用时 {time.time() - t0:.1f}s")
    print("\n全部步骤完成。")


if __name__ == "__main__":
    main()
