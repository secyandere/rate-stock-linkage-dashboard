"""第 2 周：数据清洗、交易日对齐与月度面板构建

输入（data/raw/）
- treasury_yield_raw.csv / credit_curve_raw.csv / lpr_raw.csv / indices_raw.csv

处理步骤
1. 日期解析、去重、按日期排序；
2. 债券曲线与股指按共同交易日取交集（债券市场与股票市场交易日不完全一致）；
3. 计算期限利差、曲线形态、信用利差（AAA 中短票 5Y − 国债 5Y，单位 bp）；
4. 计算各指数/ETF 日收益率，按月末取最后交易日聚合为月度面板；
5. 输出数据质量报告（缺失率、样本区间、交易日差异）。

输出（data/）
- panel_daily.csv    日频面板
- panel_monthly.csv  月频面板
- quality_report.md  数据质量与对齐说明

用法：python scripts/build_panel.py
依赖：pandas numpy
"""
import os
import json

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
DATA = os.path.join(ROOT, "data")

INDEX_COLS = {
    "上证综指": "SSE",
    "沪深300": "CSI300",
    "创业板指": "GEM",
    "银行ETF": "BANK",
    "房地产ETF": "REALESTATE",
    "信息技术ETF": "TECH",
    "消费ETF": "CONSUMER",
}


def load_treasury():
    df = pd.read_csv(os.path.join(RAW, "treasury_yield_raw.csv"))
    df["date"] = pd.to_datetime(df["日期"])
    df = df[["date", "1Y", "3Y", "5Y", "10Y", "30Y"]].dropna().drop_duplicates("date").sort_values("date")
    df.columns = ["date", "Y1", "Y3", "Y5", "Y10", "Y30"]
    return df.reset_index(drop=True)


def load_credit():
    df = pd.read_csv(os.path.join(RAW, "credit_curve_raw.csv"))
    df["date"] = pd.to_datetime(df["日期"])
    # AAA 中短票曲线无 30Y 报价，仅保留 1/3/5/10Y
    df = df[["date", "1Y", "3Y", "5Y", "10Y"]].dropna().drop_duplicates("date").sort_values("date")
    df.columns = ["date", "C1", "C3", "C5", "C10"]
    return df.reset_index(drop=True)


def load_indices():
    df = pd.read_csv(os.path.join(RAW, "indices_raw.csv"))
    df["date"] = pd.to_datetime(df["date"])
    df["code"] = df["name"].map(INDEX_COLS)
    wide = df.pivot_table(index="date", columns="code", values="close", aggfunc="last")
    wide = wide.sort_index()

    # ETF 份额折算 / 拆分导致的价格跳变做前复权处理（指数不做处理，创业板指单日可超 10%）
    etf_codes = ["BANK", "REALESTATE", "TECH", "CONSUMER"]
    adjustments = {}
    for c in etf_codes:
        s = wide[c].copy()
        ret = s.pct_change()
        bad = ret[ret.abs() > 0.15]
        for idx in bad.index:
            pos = s.index.get_loc(idx)
            if pos == 0:
                continue
            f = s.iloc[pos] / s.iloc[pos - 1]
            s.iloc[:pos] = s.iloc[:pos] * f
            adjustments.setdefault(c, []).append((idx.strftime("%Y-%m-%d"), round(float(ret.loc[idx]) * 100, 1), round(float(f), 3)))
        wide[c] = s
    if adjustments:
        print("[index] 复权调整:", adjustments)
    return wide.reset_index()


def classify_curve(spread):
    """按 10Y-1Y 期限利差划分曲线形态（单位：百分点）。"""
    if pd.isna(spread):
        return ""
    if spread > 0.30:
        return "正常"
    if spread > 0.10:
        return "平坦"
    if spread >= 0:
        return "极平坦"
    return "倒挂"


def main():
    gov = load_treasury()
    corp = load_credit()
    idx = load_indices()

    n_gov, n_idx = len(gov), len(idx)
    merged = gov.merge(corp, on="date", how="inner").merge(idx, on="date", how="inner")
    merged = merged.sort_values("date").reset_index(drop=True)

    # 期限利差（百分点）
    merged["term_spread_10_1"] = (merged["Y10"] - merged["Y1"]).round(4)
    merged["term_spread_10_5"] = (merged["Y10"] - merged["Y5"]).round(4)
    merged["curve_shape"] = merged["term_spread_10_1"].map(classify_curve)

    # 信用利差（bp）
    merged["credit_spread_5y"] = ((merged["C5"] - merged["Y5"]) * 100).round(2)
    merged["credit_spread_10y"] = ((merged["C10"] - merged["Y10"]) * 100).round(2)

    # 指数日收益率（%）
    codes = list(INDEX_COLS.values())
    for c in codes:
        merged[f"ret_{c}"] = (merged[c].pct_change() * 100).round(4)

    merged.to_csv(os.path.join(DATA, "panel_daily.csv"), index=False, encoding="utf-8-sig")

    # 月度面板：月末最后交易日
    m = merged.set_index("date").resample("ME").last().dropna(how="all").reset_index()
    m["month"] = m["date"].dt.strftime("%Y-%m")
    m.to_csv(os.path.join(DATA, "panel_monthly.csv"), index=False, encoding="utf-8-sig")

    # 数据质量报告
    daily_na = merged.isna().sum()
    lines = [
        "# 数据质量与对齐说明（自动生成）",
        "",
        f"- 生成时间：{pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')}",
        f"- 国债曲线样本：{n_gov} 个交易日（{gov['date'].min().date()} ~ {gov['date'].max().date()}）",
        f"- 股指样本：{n_idx} 个交易日（{idx['date'].min().date()} ~ {idx['date'].max().date()}）",
        f"- 对齐后共同交易日：{len(merged)} 天（{merged['date'].min().date()} ~ {merged['date'].max().date()}）",
        f"- 债券有而股票无的交易日：{len(set(gov['date']) - set(idx['date']))} 天；"
        f"股票有而债券无的交易日：{len(set(idx['date']) - set(gov['date']))} 天（已按交集剔除）",
        "",
        "## 字段缺失统计（日频面板，剔除首日收益率）",
        "",
        "| 字段 | 缺失数 |",
        "|------|--------|",
    ]
    for k, v in daily_na.items():
        if v > 0:
            lines.append(f"| {k} | {int(v)} |")
    lines += [
        "",
        "## 曲线形态分布（日频）",
        "",
        "| 形态 | 天数 | 占比 |",
        "|------|------|------|",
    ]
    vc = merged["curve_shape"].value_counts()
    for k, v in vc.items():
        lines.append(f"| {k} | {int(v)} | {v / len(merged) * 100:.1f}% |")
    lines += [
        "",
        "## 关键统计（日频）",
        "",
        "| 指标 | 均值 | 最小 | 最大 |",
        "|------|------|------|------|",
    ]
    for col in ["Y10", "term_spread_10_1", "credit_spread_5y"]:
        lines.append(f"| {col} | {merged[col].mean():.3f} | {merged[col].min():.3f} | {merged[col].max():.3f} |")
    open(os.path.join(DATA, "quality_report.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")

    print(f"[panel] daily={merged.shape[0]} rows x {merged.shape[1]} cols, "
          f"{merged['date'].min().date()} ~ {merged['date'].max().date()}")
    print(f"[panel] monthly={m.shape[0]} rows")
    print("[panel] curve shape:", vc.to_dict())
    print("[panel] credit spread 5Y mean/min/max:",
          round(merged["credit_spread_5y"].mean(), 2),
          round(merged["credit_spread_5y"].min(), 2),
          round(merged["credit_spread_5y"].max(), 2))


if __name__ == "__main__":
    main()
