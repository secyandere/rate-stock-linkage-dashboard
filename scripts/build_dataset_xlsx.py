"""导出真实数据 Excel 数据集（供提交与离线查看）

读取 data/ 下的分析产出，汇总为 8 个工作表的 xlsx：
说明 / 国债收益率(月频) / 信用利差(月频) / A股指数(月频) / LPR调整 / 行业敏感度 / 利差事件响应 / 事件研究CAR

用法：python scripts/build_dataset_xlsx.py
依赖：pandas openpyxl
"""
import os
import pandas as pd
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "rate-stock-linkage-dataset-v0.8.xlsx")

HEADER_FONT = Font(name="Microsoft YaHei", bold=True, color="FFFFFF", size=10)
HEADER_FILL = PatternFill(start_color="3949AB", end_color="3949AB", fill_type="solid")
DATA_FONT = Font(name="Microsoft YaHei", size=10)
THIN = Border(*[Side(style="thin", color="D0D0D0")] * 4)


def write_sheet(writer, df, name, widths=None):
    df.to_excel(writer, sheet_name=name, index=False, startrow=1)
    ws = writer.sheets[name]
    for c in range(1, len(df.columns) + 1):
        cell = ws.cell(row=2, column=c)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = THIN
        ws.column_dimensions[get_column_letter(c)].width = (widths or {}).get(df.columns[c - 1], 14)
    for r in range(3, len(df) + 3):
        for c in range(1, len(df.columns) + 1):
            cell = ws.cell(row=r, column=c)
            cell.font = DATA_FONT
            cell.alignment = Alignment(horizontal="center")
            cell.border = THIN


def main():
    monthly = pd.read_csv(os.path.join(DATA, "panel_monthly.csv"), parse_dates=["date"])
    monthly["date"] = monthly["date"].dt.strftime("%Y-%m")

    y = monthly[["date", "Y1", "Y3", "Y5", "Y10", "Y30", "term_spread_10_1", "curve_shape"]].copy()
    y.columns = ["月份", "1Y(%)", "3Y(%)", "5Y(%)", "10Y(%)", "30Y(%)", "期限利差10Y-1Y(pp)", "曲线形态"]

    cs = monthly[["date", "C5", "Y5", "credit_spread_5y"]].copy()
    cs.columns = ["月份", "AAA中短票5Y(%)", "国债5Y(%)", "信用利差5Y(bp)"]

    idx = monthly[["date", "SSE", "CSI300", "GEM", "BANK", "REALESTATE", "TECH", "CONSUMER"]].copy()
    idx.columns = ["月份", "上证综指", "沪深300", "创业板指", "银行ETF", "房地产ETF", "信息技术ETF", "消费ETF"]

    lpr = pd.read_csv(os.path.join(DATA, "raw", "lpr_raw.csv"))
    lpr["chg1"] = lpr["LPR1Y"].diff().round(2)
    lpr["chg5"] = lpr["LPR5Y"].diff().round(2)
    lpr = lpr[(lpr["chg1"] != 0) | (lpr["chg5"] != 0)]
    lpr_out = pd.DataFrame({
        "调整日期": lpr["日期"],
        "1年期LPR(%)": lpr["LPR1Y"],
        "5年期LPR(%)": lpr["LPR5Y"],
        "1Y变动(bp)": (lpr["chg1"] * 100).fillna(0).astype(int),
        "5Y变动(bp)": (lpr["chg5"] * 100).fillna(0).astype(int),
    })

    beta = pd.read_csv(os.path.join(DATA, "sector_beta.csv"))
    beta_out = beta[["sector", "proxy", "beta", "beta_per_100bp", "se", "t", "p", "r2", "n", "note"]].copy()
    beta_out.columns = ["行业", "代理ETF", "Beta(%/bp)", "每100bp对应(%)", "标准误", "t值", "p值", "R²", "样本数", "理论解释"]

    ce = pd.read_csv(os.path.join(DATA, "credit_spread_events.csv"))
    ce_out = ce.rename(columns={
        "event_date": "调整日", "lpr1y_chg_bp": "1Y变动(bp)", "lpr5y_chg_bp": "5Y变动(bp)",
        "spread_pre_bp": "调整前利差(bp)", "spread_post_bp": "调整后利差(bp)", "spread_delta_bp": "利差变化(bp)",
        "y10_delta_bp": "10Y变化(bp)", "term_delta_bp": "期限利差变化(bp)", "sse_delta_pct": "上证5日均值变化(%)",
    })[["调整日", "1Y变动(bp)", "5Y变动(bp)", "调整前利差(bp)", "调整后利差(bp)", "利差变化(bp)", "10Y变化(bp)", "期限利差变化(bp)", "上证5日均值变化(%)"]]

    es = pd.read_csv(os.path.join(DATA, "event_study.csv"))
    es_out = es.rename(columns={
        "event_date": "事件日", "sector": "行业", "car_pre_pct": "事件前CAR[-5,-1](%)",
        "ar_t0_pct": "事件日AR(%)", "car_post_pct": "事件后CAR[0,+5](%)", "car_total_pct": "全窗口CAR(%)",
    })[["事件日", "行业", "事件前CAR[-5,-1](%)", "事件日AR(%)", "事件后CAR[0,+5](%)", "全窗口CAR(%)"]]

    info = pd.DataFrame({
        "项目": ["数据集名称", "版本", "数据区间", "频率", "样本", "国债收益率", "信用利差", "LPR", "A股指数", "行业代理",
                 "数据性质", "使用边界"],
        "说明": [
            "利率-股价联动分析数据集", "v0.8.0（第 7 周）", "2024-01-02 ~ 2026-12-16", "日频（本表为月频汇总）",
            "716 个共同交易日 / 36 个月", "中债国债收益率曲线（中国货币网，经 akshare）",
            "AAA 中短期票据 5Y − 国债 5Y（中债估值）", "中国人民银行（东方财富转载）",
            "上证综指、沪深300、创业板指（新浪财经）", "银行/房地产/信息技术/消费 ETF（已复权）",
            "真实公开数据（原型阶段模拟数据已归档至 data/prototype_v0.1/）",
            "仅用于课程学习与实证演示，不构成投资建议；行业 ETF 为代理变量；事件样本仅 4 次",
        ],
    })

    with pd.ExcelWriter(OUT, engine="openpyxl") as writer:
        write_sheet(writer, info, "说明", {"项目": 16, "说明": 70})
        write_sheet(writer, y, "国债收益率(月频)")
        write_sheet(writer, cs, "信用利差(月频)")
        write_sheet(writer, idx, "A股指数(月频)")
        write_sheet(writer, lpr_out, "LPR调整记录")
        write_sheet(writer, beta_out, "行业敏感度", {"理论解释": 40, "代理ETF": 18})
        write_sheet(writer, ce_out, "利差事件响应")
        write_sheet(writer, es_out, "事件研究CAR")

    print(f"[xlsx] saved {OUT}")
    print("sheets:", ["说明", "国债收益率(月频)", "信用利差(月频)", "A股指数(月频)", "LPR调整记录", "行业敏感度", "利差事件响应", "事件研究CAR"])


if __name__ == "__main__":
    main()
