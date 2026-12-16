"""第 4 周：LPR 调整事件与信用利差响应

对样本期内每一次 LPR 调整，比较调整前 5 个交易日与调整后 5 个交易日的
信用利差（AAA 5Y − 国债 5Y）、10Y 国债收益率、期限利差的均值变化。

输出：data/credit_spread_events.csv
用法：python scripts/analyze_credit_events.py
依赖：pandas
"""
import os
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
WIN = 5


def main():
    daily = pd.read_csv(os.path.join(DATA, "panel_daily.csv"), parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    lpr = pd.read_csv(os.path.join(DATA, "raw", "lpr_raw.csv"), parse_dates=["日期"])
    lpr["chg1"] = lpr["LPR1Y"].diff().round(2)
    lpr["chg5"] = lpr["LPR5Y"].diff().round(2)
    ev = lpr[(lpr["chg1"] != 0) | (lpr["chg5"] != 0)]
    ev = ev[(ev["日期"] >= daily["date"].min()) & (ev["日期"] <= daily["date"].max())]

    rows = []
    for _, r in ev.iterrows():
        d = r["日期"]
        pos = daily.index[daily["date"] >= d]
        if len(pos) == 0:
            continue
        i = int(pos[0])
        if i < WIN or i + WIN > len(daily):
            continue
        pre = daily.iloc[i - WIN:i]
        post = daily.iloc[i:i + WIN]

        def delta(col, nd=2):
            return round(float(post[col].mean() - pre[col].mean()), nd)

        rows.append({
            "event_date": d.strftime("%Y-%m-%d"),
            "trading_date": daily.loc[i, "date"].strftime("%Y-%m-%d"),
            "lpr1y_chg_bp": int(round(r["chg1"] * 100)) if pd.notna(r["chg1"]) else 0,
            "lpr5y_chg_bp": int(round(r["chg5"] * 100)) if pd.notna(r["chg5"]) else 0,
            "spread_pre_bp": round(float(pre["credit_spread_5y"].mean()), 1),
            "spread_post_bp": round(float(post["credit_spread_5y"].mean()), 1),
            "spread_delta_bp": delta("credit_spread_5y", 1),
            "y10_pre_pct": round(float(pre["Y10"].mean()), 3),
            "y10_post_pct": round(float(post["Y10"].mean()), 3),
            "y10_delta_bp": round(float((post["Y10"].mean() - pre["Y10"].mean()) * 100), 1),
            "term_delta_bp": round(float((post["term_spread_10_1"].mean() - pre["term_spread_10_1"].mean()) * 100), 1),
            "sse_delta_pct": round(float((post["SSE"].mean() / pre["SSE"].mean() - 1) * 100), 2),
        })

    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(DATA, "credit_spread_events.csv"), index=False, encoding="utf-8-sig")
    print(out.to_string(index=False))
    print(f"[events] {len(out)} events saved")


if __name__ == "__main__":
    main()
