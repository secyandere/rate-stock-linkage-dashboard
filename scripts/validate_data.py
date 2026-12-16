"""第 7 周：数据与产出校验脚本

检查项
1. 必要文件是否存在（原始数据、面板、分析结果、看板）
2. 面板字段完整性、日期唯一且递增、交易日缺口
3. 关键字段取值范围（收益率 0~10%、信用利差 > 0）
4. 极端收益检查（|日收益| > 15% 视为可疑，ETF 应已复权）
5. 看板内嵌 JSON 是否可解析、样本数与面板一致

输出：data/validation_report.md；存在失败项时以非零码退出。
用法：python scripts/validate_data.py
"""
import os
import re
import json
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

REQUIRED = [
    "raw/treasury_yield_raw.csv", "raw/credit_curve_raw.csv", "raw/lpr_raw.csv", "raw/indices_raw.csv",
    "panel_daily.csv", "panel_monthly.csv", "sector_beta.csv", "sector_beta_rolling.csv",
    "event_study.csv", "credit_spread_events.csv",
]

PANEL_COLS = ["date", "Y1", "Y3", "Y5", "Y10", "Y30", "C5", "C10", "term_spread_10_1",
              "credit_spread_5y", "SSE", "CSI300", "GEM", "BANK", "REALESTATE", "TECH", "CONSUMER"]

lines = ["# 数据与产出校验报告（自动生成）", ""]
errors, warnings = [], []


def check(cond, ok_msg, err_msg, level="error"):
    if cond:
        lines.append(f"- [PASS] {ok_msg}")
    else:
        lines.append(f"- [FAIL] {err_msg}")
        (errors if level == "error" else warnings).append(err_msg)


lines.append("## 1. 文件完整性")
for f in REQUIRED:
    p = os.path.join(DATA, f)
    check(os.path.exists(p), f, f"缺少文件 {f}")
check(os.path.exists(os.path.join(ROOT, "index.html")), "index.html 存在", "缺少 index.html")

lines.append("\n## 2. 日频面板结构")
daily = pd.read_csv(os.path.join(DATA, "panel_daily.csv"), parse_dates=["date"])
missing_cols = [c for c in PANEL_COLS if c not in daily.columns]
check(not missing_cols, f"字段完整（{len(daily.columns)} 列）", f"缺少字段 {missing_cols}")
check(daily["date"].is_unique, "日期唯一", "日期存在重复")
check(daily["date"].is_monotonic_increasing, "日期递增", "日期未按升序排列")
gaps = daily["date"].diff().dt.days.dropna()
big_gaps = int((gaps > 15).sum())
check(big_gaps == 0, f"无超过 15 个自然日的缺口（最大间隔 {int(gaps.max())} 天）", f"存在 {big_gaps} 处超过 15 天的缺口", "warning")

lines.append("\n## 3. 取值范围")
for col in ["Y1", "Y3", "Y5", "Y10", "Y30"]:
    s = daily[col]
    check(bool(((s > 0) & (s < 10)).all()), f"{col} 在 0~10% 区间（{s.min():.3f}~{s.max():.3f}）", f"{col} 存在越界值")
check(bool((daily["credit_spread_5y"] > 0).all()), f"信用利差为正（{daily['credit_spread_5y'].min():.1f}~{daily['credit_spread_5y'].max():.1f}bp）", "信用利差存在非正值")

lines.append("\n## 4. 极端收益检查（|日收益| > 阈值）")
# 创业板指成分股涨跌幅上限 20%，指数单日可超 15%，阈值放宽至 22%；ETF 与主板指数阈值 15%
THRESH = {"SSE": 15, "CSI300": 15, "GEM": 22, "BANK": 15, "REALESTATE": 15, "TECH": 15, "CONSUMER": 15}
for c, th in THRESH.items():
    r = daily[c].pct_change() * 100
    n = int((r.abs() > th).sum())
    check(n == 0, f"{c} 无 |日收益|>{th}% 的观测", f"{c} 存在 {n} 个 |日收益|>{th}% 的观测（可能为份额折算未复权）", "warning")

lines.append("\n## 5. 看板与面板一致性")
html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
m = re.search(r'<script id="payload" type="application/json">(.*?)</script>', html, re.S)
if m:
    payload = json.loads(m.group(1))
    check(len(payload["dates"]) == len(daily), f"看板样本数 {len(payload['dates'])} 与面板一致", "看板样本数与面板不一致")
    check(payload["dates"][-1] == daily["date"].iloc[-1].strftime("%Y-%m-%d"), "看板最新日期与面板一致", "看板最新日期不一致")
else:
    check(False, "", "看板未找到内嵌数据 payload")

lines.append("\n## 6. 结论")
lines.append(f"- 错误 {len(errors)} 项，警告 {len(warnings)} 项")
if errors:
    lines.append("- 结果：**未通过**，请修复错误项后重跑 `python scripts/run_all.py`")
elif warnings:
    lines.append("- 结果：通过（有警告，建议核查）")
else:
    lines.append("- 结果：**全部通过**")

out = os.path.join(DATA, "validation_report.md")
open(out, "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("\n".join(lines[-12:]))
print(f"[validate] report saved: {out}")
sys.exit(1 if errors else 0)
