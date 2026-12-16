"""第 6 周：降息事件研究（事件窗口 CAR）

事件：样本期内 4 次 LPR 调整（2024-02-20、2024-07-22、2024-10-21、2025-05-20）
事件日 t=0：事件日期当日或其后首个交易日
异常收益：AR_t = r_sector,t − r_CSI300,t（市场调整法）
窗口：事件前 [−5, −1]、事件后 [0, +5]、全窗口 [−5, +5]

输出：data/event_study.csv
用法：python scripts/event_study.py
依赖：pandas numpy
"""
import os
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

SECTORS = {"BANK": "银行", "REALESTATE": "房地产", "TECH": "信息技术", "CONSUMER": "消费"}
PRE, POST = 5, 5


def main():
    df = pd.read_csv(os.path.join(DATA, "panel_daily.csv"), parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    lpr = pd.read_csv(os.path.join(DATA, "raw", "lpr_raw.csv"), parse_dates=["日期"])
    lpr["chg1"] = lpr["LPR1Y"].diff().round(2)
    lpr["chg5"] = lpr["LPR5Y"].diff().round(2)
    ev = lpr[(lpr["chg1"] != 0) | (lpr["chg5"] != 0)]
    ev = ev[(ev["日期"] >= df["date"].min()) & (ev["日期"] <= df["date"].max())]

    rows = []
    for _, r in ev.iterrows():
        pos = df.index[df["date"] >= r["日期"]]
        if len(pos) == 0:
            continue
        i = int(pos[0])
        if i - PRE < 0 or i + POST >= len(df):
            continue
        for code, cn in SECTORS.items():
            ar = (df[f"ret_{code}"] - df["ret_CSI300"]).values
            pre = ar[i - PRE:i]
            post = ar[i:i + POST + 1]
            rows.append({
                "event_date": r["日期"].strftime("%Y-%m-%d"),
                "sector": cn,
                "code": code,
                "lpr1y_chg_bp": int(round(r["chg1"] * 100)) if pd.notna(r["chg1"]) else 0,
                "lpr5y_chg_bp": int(round(r["chg5"] * 100)) if pd.notna(r["chg5"]) else 0,
                "car_pre_pct": round(float(pre.sum()), 2),
                "car_post_pct": round(float(post.sum()), 2),
                "car_total_pct": round(float(pre.sum() + post.sum()), 2),
                "ar_t0_pct": round(float(ar[i]), 2),
            })

    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(DATA, "event_study.csv"), index=False, encoding="utf-8-sig")
    print(out.to_string(index=False))

    print("\n按行业汇总（4 次事件均值，%）:")
    piv = out.pivot_table(index="sector", values=["car_pre_pct", "car_post_pct", "car_total_pct", "ar_t0_pct"], aggfunc="mean").round(2)
    print(piv.to_string())
    print("\n按事件汇总（4 行业均值，%）:")
    piv2 = out.pivot_table(index="event_date", values=["car_pre_pct", "car_post_pct", "car_total_pct"], aggfunc="mean").round(2)
    print(piv2.to_string())


if __name__ == "__main__":
    main()
