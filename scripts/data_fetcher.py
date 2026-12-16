"""第 1 周：公开数据获取脚本（真实数据接入）

数据源
- 国债收益率曲线 / 中短期票据(AAA)收益率曲线：中国货币网（经 akshare.bond_china_yield）
- LPR 报价：东方财富（经 akshare.interest_rate_lpr_em，原始来源中国人民银行）
- A 股指数与行业 ETF 代理：新浪财经日线接口

输出（data/raw/）
- treasury_yield_raw.csv   国债收益率曲线日频（1Y/3Y/5Y/10Y/30Y）
- credit_curve_raw.csv     中短期票据 AAA 收益率曲线日频（信用利差代理）
- lpr_raw.csv              LPR 日频报价序列
- indices_raw.csv          A 股指数与行业 ETF 日频收盘价（长表）

用法：python scripts/data_fetcher.py
依赖：pip install akshare pandas requests
"""
import os
import time
import json
import datetime as dt

import pandas as pd
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
os.makedirs(RAW, exist_ok=True)

START = "20240101"
END = dt.date.today().strftime("%Y%m%d")

TENOR_MAP = {
    "1年": "1Y", "3年": "3Y", "5年": "5Y", "10年": "10Y", "30年": "30Y",
}

SINA_SYMBOLS = [
    ("sh000001", "上证综指"),
    ("sh000300", "沪深300"),
    ("sz399006", "创业板指"),
    ("sh512800", "银行ETF"),
    ("sh512200", "房地产ETF"),
    ("sz159939", "信息技术ETF"),
    ("sz159928", "消费ETF"),
]


def _half_year_chunks(start: str, end: str):
    """按半年切片，避免中债接口单次区间过长返回空数据。"""
    s = pd.Timestamp(start)
    e = pd.Timestamp(end)
    out = []
    cur = s
    while cur <= e:
        nxt = min(cur + pd.offsets.MonthEnd(6), e)
        out.append((cur.strftime("%Y%m%d"), nxt.strftime("%Y%m%d")))
        cur = nxt + pd.Timedelta(days=1)
    return out


def fetch_bond_curves():
    """通过 akshare 获取中债收益率曲线，拆分为国债与 AAA 中短期票据两张表。"""
    import akshare as ak

    frames = []
    for s, e in _half_year_chunks(START, END):
        last_err = None
        for attempt in range(4):
            try:
                part = ak.bond_china_yield(start_date=s, end_date=e)
                if len(part) > 0:
                    frames.append(part)
                    print(f"[bond] {s}-{e}: {part.shape[0]} 行")
                    break
                last_err = RuntimeError("empty result")
            except Exception as exc:  # 网络抖动重试
                last_err = exc
            time.sleep(3)
        else:
            raise RuntimeError(f"bond_china_yield failed for {s}-{e}: {last_err}")
        time.sleep(1)

    df = pd.concat(frames, ignore_index=True).drop_duplicates()
    df["日期"] = pd.to_datetime(df["日期"])
    df = df.sort_values("日期")

    gov = df[df["曲线名称"] == "中债国债收益率曲线"].copy()
    gov = gov[["日期"] + list(TENOR_MAP.keys())].rename(columns=TENOR_MAP).drop_duplicates("日期")
    gov.to_csv(os.path.join(RAW, "treasury_yield_raw.csv"), index=False, encoding="utf-8-sig")

    corp = df[df["曲线名称"] == "中债中短期票据收益率曲线(AAA)"].copy()
    corp = corp[["日期"] + list(TENOR_MAP.keys())].rename(columns=TENOR_MAP).drop_duplicates("日期")
    corp.to_csv(os.path.join(RAW, "credit_curve_raw.csv"), index=False, encoding="utf-8-sig")
    print(f"[bond] 国债 {gov.shape[0]} 行 ({gov['日期'].min().date()} ~ {gov['日期'].max().date()}), "
          f"AAA中短票 {corp.shape[0]} 行")


def fetch_lpr():
    import akshare as ak

    last_err = None
    for attempt in range(3):
        try:
            df = ak.interest_rate_lpr_em()
            break
        except Exception as e:
            last_err = e
            time.sleep(3)
    else:
        raise RuntimeError(f"interest_rate_lpr_em failed: {last_err}")

    df = df[["日期", "1年期LPR", "5年期以上LPR"]].copy()
    df["日期"] = pd.to_datetime(df["日期"])
    df = df[df["日期"] >= pd.Timestamp("2023-01-01")].sort_values("日期")
    df.columns = ["日期", "LPR1Y", "LPR5Y"]
    df.to_csv(os.path.join(RAW, "lpr_raw.csv"), index=False, encoding="utf-8-sig")
    print(f"[lpr] {df.shape[0]} 行, 最新 {df.iloc[-1]['日期'].date()} "
          f"1Y={df.iloc[-1]['LPR1Y']} 5Y={df.iloc[-1]['LPR5Y']}")


def fetch_indices():
    """新浪财经日线接口，逐只抓取后合并为长表。"""
    headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn/"}
    rows = []
    for symbol, name in SINA_SYMBOLS:
        url = ("https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData"
               f"?symbol={symbol}&scale=240&ma=no&datalen=900")
        for attempt in range(3):
            try:
                r = requests.get(url, headers=headers, timeout=20)
                data = json.loads(r.text)
                break
            except Exception:
                time.sleep(2)
        else:
            raise RuntimeError(f"sina kline failed: {symbol}")
        for item in data:
            rows.append({"date": item["day"], "symbol": symbol, "name": name, "close": float(item["close"])})
        print(f"[index] {symbol} {name}: {len(data)} 条, 最新 {data[-1]['day']} {data[-1]['close']}")
        time.sleep(0.4)

    df = pd.DataFrame(rows)
    df = df[df["date"] >= "2024-01-01"].sort_values(["symbol", "date"])
    df.to_csv(os.path.join(RAW, "indices_raw.csv"), index=False, encoding="utf-8-sig")
    print(f"[index] 合并 {df.shape[0]} 行, {df['symbol'].nunique()} 个标的")


if __name__ == "__main__":
    print("开始抓取公开数据，截止日期", END)
    fetch_bond_curves()
    fetch_lpr()
    fetch_indices()
    print("完成，原始数据已保存至 data/raw/")
