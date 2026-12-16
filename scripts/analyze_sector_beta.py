"""第 5 周：行业利率敏感度（全样本 OLS + 60 日滚动 Beta）

模型：ret_sector,t (%) = α + β·ΔY10,t (bp) + ε_t
- 标准误：Newey-West HAC（滞后 5 阶），处理异方差与自相关
- 滚动窗口：60 个交易日

输出
- data/sector_beta.csv            全样本回归结果
- data/sector_beta_rolling.csv    60 日滚动 Beta

用法：python scripts/analyze_sector_beta.py
依赖：pandas numpy statsmodels
"""
import os
import numpy as np
import pandas as pd
import statsmodels.api as sm

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

SECTORS = {
    "BANK": ("银行", "银行ETF 512800", "高杠杆、利率下行缓解资产质量压力，但净息差收窄形成对冲"),
    "REALESTATE": ("房地产", "房地产ETF 512200", "高杠杆行业，融资成本对利率最敏感，理论敏感度最高"),
    "TECH": ("信息技术", "信息技术ETF 159939", "成长型现金流后置（久期长），对贴现率变化敏感"),
    "CONSUMER": ("消费", "消费ETF 159928", "现金流稳定、久期短，理论敏感度最低"),
}
WIN = 60


def main():
    df = pd.read_csv(os.path.join(DATA, "panel_daily.csv"), parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    df["dY10"] = (df["Y10"].diff() * 100).round(3)  # bp
    df = df.dropna(subset=["dY10"]).reset_index(drop=True)

    rows = []
    for code, (cn, proxy, note) in SECTORS.items():
        sub = df[["dY10", f"ret_{code}"]].dropna()
        X = sm.add_constant(sub["dY10"])
        y = sub[f"ret_{code}"]
        model = sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": 5})
        beta = model.params["dY10"]
        rows.append({
            "sector": cn,
            "code": code,
            "proxy": proxy,
            "beta": round(float(beta), 4),
            "beta_per_100bp": round(float(beta * 100), 2),
            "se": round(float(model.bse["dY10"]), 4),
            "t": round(float(model.tvalues["dY10"]), 2),
            "p": round(float(model.pvalues["dY10"]), 4),
            "r2": round(float(model.rsquared), 4),
            "n": int(model.nobs),
            "note": note,
        })
    out = pd.DataFrame(rows).sort_values("beta")
    out.to_csv(os.path.join(DATA, "sector_beta.csv"), index=False, encoding="utf-8-sig")
    print(out[["sector", "beta", "beta_per_100bp", "t", "r2", "n"]].to_string(index=False))

    # 60 日滚动 Beta
    roll = pd.DataFrame({"date": df["date"]})
    for code in SECTORS:
        s = []
        x = df["dY10"].values
        yv = df[f"ret_{code}"].values
        for i in range(len(df)):
            if i < WIN - 1:
                s.append(np.nan)
                continue
            xs = x[i - WIN + 1:i + 1]
            ys = yv[i - WIN + 1:i + 1]
            mask = ~np.isnan(xs) & ~np.isnan(ys)
            xs, ys = xs[mask], ys[mask]
            if len(xs) < WIN * 0.8 or np.std(xs) == 0:
                s.append(np.nan)
                continue
            s.append(float(np.cov(xs, ys, bias=True)[0, 1] / np.var(xs)))
        roll[code] = np.round(s, 4)
    roll = roll.dropna(how="all", subset=list(SECTORS.keys()))
    roll.to_csv(os.path.join(DATA, "sector_beta_rolling.csv"), index=False, encoding="utf-8-sig")
    print(f"[beta] rolling rows={len(roll)}, {roll['date'].min().date()} ~ {roll['date'].max().date()}")


if __name__ == "__main__":
    main()
