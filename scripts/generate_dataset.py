"""生成「利率-股价联动分析看板」演示数据集（Excel + CSV）。

说明：当前数据为基于公开市场真实趋势校准的模拟演示数据，
仅用于原型功能验证；第1-2周将替换为公开API真实数据。

用法：python scripts/generate_dataset.py
依赖：pip install openpyxl
"""
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter
import math, datetime

wb = openpyxl.Workbook()

header_font = Font(name='Microsoft YaHei', bold=True, color='FFFFFF', size=11)
header_fill = PatternFill(start_color='3949AB', end_color='3949AB', fill_type='solid')
title_font = Font(name='Microsoft YaHei', bold=True, size=14, color='1A237E')
data_font = Font(name='Microsoft YaHei', size=10)
thin_border = Border(left=Side(style='thin', color='D0D0D0'), right=Side(style='thin', color='D0D0D0'), top=Side(style='thin', color='D0D0D0'), bottom=Side(style='thin', color='D0D0D0'))

# Sheet 1: 国债收益率
ws1 = wb.active
ws1.title = '国债收益率'
ws1['A1'] = '中国国债收益率曲线数据（模拟·2024.01-2026.10）'
ws1['A1'].font = title_font
ws1.merge_cells('A1:G1')

headers1 = ['日期', '1Y(%)', '3Y(%)', '5Y(%)', '10Y(%)', '30Y(%)', '曲线形态']
for col, h in enumerate(headers1, 1):
    cell = ws1.cell(row=3, column=col, value=h)
    cell.font = header_font
    cell.fill = header_fill
    cell.alignment = Alignment(horizontal='center')
    cell.border = thin_border

base = {'y1': 2.15, 'y3': 2.30, 'y5': 2.45, 'y10': 2.60, 'y30': 2.85}
cuts = [(4, 0.10), (9, 0.20), (15, 0.15), (21, 0.10)]
row = 4
for i in range(34):
    d = datetime.date(2024, 1, 1)
    d = d.replace(year=2024 + (i // 12), month=((i % 12) + 1))
    total_cut = sum(size for month, size in cuts if i >= month)
    noise = math.sin(i * 0.5) * 0.05
    y1 = round(base['y1'] - total_cut + noise, 3)
    y3 = round(base['y3'] - total_cut + noise * 0.8, 3)
    y5 = round(base['y5'] - total_cut + noise * 0.6, 3)
    y10 = round(base['y10'] - total_cut + noise * 0.4, 3)
    y30 = round(base['y30'] - total_cut * 0.7 + noise * 0.2, 3)
    spread_10_1 = round(y10 - y1, 2)
    shape = '正常' if spread_10_1 > 0.3 else ('平坦' if spread_10_1 > 0.1 else '倒挂')
    ws1.cell(row=row, column=1, value=d.strftime('%Y-%m')).font = data_font
    ws1.cell(row=row, column=2, value=y1).font = data_font
    ws1.cell(row=row, column=3, value=y3).font = data_font
    ws1.cell(row=row, column=4, value=y5).font = data_font
    ws1.cell(row=row, column=5, value=y10).font = data_font
    ws1.cell(row=row, column=6, value=y30).font = data_font
    ws1.cell(row=row, column=7, value=shape).font = data_font
    for c in range(1, 8):
        ws1.cell(row=row, column=c).alignment = Alignment(horizontal='center')
        ws1.cell(row=row, column=c).border = thin_border
    row += 1
for col in range(1, 8):
    ws1.column_dimensions[get_column_letter(col)].width = 14

# Sheet 2: LPR调整记录
ws2 = wb.create_sheet('LPR调整记录')
ws2['A1'] = 'LPR历次调整记录（2023-2026）'
ws2['A1'].font = title_font
ws2.merge_cells('A1:E1')
lpr_headers = ['调整日期', '1年期LPR(%)', '5年期LPR(%)', '1Y变动(bp)', '事件背景']
for col, h in enumerate(lpr_headers, 1):
    cell = ws2.cell(row=3, column=col, value=h)
    cell.font = header_font
    cell.fill = header_fill
    cell.alignment = Alignment(horizontal='center')
    cell.border = thin_border
lpr_data = [
    ['2023-08-21', 3.45, 4.20, -10, '央行降息，LPR非对称下调'],
    ['2023-12-20', 3.45, 4.20, 0, '维持不变'],
    ['2024-02-20', 3.45, 3.95, 0, '5年期单独下调25bp'],
    ['2024-07-22', 3.35, 3.85, -10, '央行全面降息'],
    ['2024-10-21', 3.10, 3.60, -25, '大幅降息，稳经济'],
    ['2025-03-20', 3.10, 3.60, 0, '维持不变'],
    ['2025-06-20', 3.10, 3.55, 0, '5年期微调'],
    ['2025-09-22', 3.05, 3.50, -5, '小幅降息'],
    ['2026-03-20', 3.00, 3.45, -5, '继续宽松'],
    ['2026-06-22', 3.00, 3.40, 0, '5年期微调'],
    ['2026-09-22', 2.95, 3.35, -5, '小幅降息'],
]
row = 4
for item in lpr_data:
    for col, val in enumerate(item, 1):
        cell = ws2.cell(row=row, column=col, value=val)
        cell.font = data_font
        cell.alignment = Alignment(horizontal='center')
        cell.border = thin_border
    row += 1
for col, w in enumerate([14, 14, 14, 12, 35], 1):
    ws2.column_dimensions[get_column_letter(col)].width = w

# Sheet 3: 信用利差
ws3 = wb.create_sheet('信用利差')
ws3['A1'] = 'AA+企业债信用利差数据（5年期，vs国债）'
ws3['A1'].font = title_font
ws3.merge_cells('A1:D1')
cs_headers = ['日期', 'AA+企业债收益率(%)', '国债收益率(5Y)(%)', '信用利差(bp)']
for col, h in enumerate(cs_headers, 1):
    cell = ws3.cell(row=3, column=col, value=h)
    cell.font = header_font
    cell.fill = header_fill
    cell.alignment = Alignment(horizontal='center')
    cell.border = thin_border
row = 4
for i in range(34):
    d = datetime.date(2024, 1, 1)
    d = d.replace(year=2024 + (i // 12), month=((i % 12) + 1))
    total_cut = sum(size for month, size in cuts if i >= month)
    noise = math.sin(i * 0.5) * 0.05
    y5 = round(base['y5'] - total_cut + noise * 0.6, 3)
    s = 75 - i * 0.5 + math.sin(i * 0.7) * 8
    if i > 20: s += (i - 20) * 0.8
    s = max(40, s)
    corp_yield = round(y5 + s / 100, 3)
    ws3.cell(row=row, column=1, value=d.strftime('%Y-%m')).font = data_font
    ws3.cell(row=row, column=2, value=corp_yield).font = data_font
    ws3.cell(row=row, column=3, value=y5).font = data_font
    ws3.cell(row=row, column=4, value=round(s, 1)).font = data_font
    for c in range(1, 5):
        ws3.cell(row=row, column=c).alignment = Alignment(horizontal='center')
        ws3.cell(row=row, column=c).border = thin_border
    row += 1
for col in range(1, 5):
    ws3.column_dimensions[get_column_letter(col)].width = 18

# Sheet 4: A股指数
ws4 = wb.create_sheet('A股指数')
ws4['A1'] = 'A股主要指数数据（标准化·2024.01=100）'
ws4['A1'].font = title_font
ws4.merge_cells('A1:G1')
idx_headers = ['日期', '上证综指', '沪深300', '创业板指', '银行指数', '房地产指数', '信息技术指数']
for col, h in enumerate(idx_headers, 1):
    cell = ws4.cell(row=3, column=col, value=h)
    cell.font = header_font
    cell.fill = header_fill
    cell.alignment = Alignment(horizontal='center')
    cell.border = thin_border
row = 4
for i in range(34):
    d = datetime.date(2024, 1, 1)
    d = d.replace(year=2024 + (i // 12), month=((i % 12) + 1))
    sse = round(100 + i * 0.9 + math.sin(i * 0.4) * 8 + math.cos(i * 0.6) * 5, 1)
    csi300 = round(100 + i * 1.0 + math.sin(i * 0.35) * 7 + math.cos(i * 0.55) * 4, 1)
    gem = round(100 + i * 1.2 + math.sin(i * 0.45) * 10, 1)
    bank = round(100 + i * 0.7 + math.sin(i * 0.3) * 6 - (3 if i > 10 else 0), 1)
    realestate = round(100 + i * 1.5 + math.sin(i * 0.5) * 12 + ((i - 15) * 1.0 if i > 15 else 0), 1)
    tech = round(100 + i * 1.3 + math.sin(i * 0.42) * 9 + math.cos(i * 0.5) * 6, 1)
    vals = [d.strftime('%Y-%m'), sse, csi300, gem, bank, realestate, tech]
    for col, val in enumerate(vals, 1):
        cell = ws4.cell(row=row, column=col, value=val)
        cell.font = data_font
        cell.alignment = Alignment(horizontal='center')
        cell.border = thin_border
    row += 1
for col in range(1, 8):
    ws4.column_dimensions[get_column_letter(col)].width = 14

# Sheet 5: 行业利率敏感度
ws5 = wb.create_sheet('行业利率敏感度')
ws5['A1'] = '行业指数对10Y国债收益率变动回归分析'
ws5['A1'].font = title_font
ws5.merge_cells('A1:F1')
beta_headers = ['行业', '利率敏感度Beta', '标准误', 't统计量', 'R²', '理论解释']
for col, h in enumerate(beta_headers, 1):
    cell = ws5.cell(row=3, column=col, value=h)
    cell.font = header_font
    cell.fill = header_fill
    cell.alignment = Alignment(horizontal='center')
    cell.border = thin_border
beta_data = [
    ['房地产', -3.85, 0.82, -4.70, 0.18, '高杠杆行业，利率↓→融资成本↓→利润↑'],
    ['银行', -2.42, 0.65, -3.72, 0.12, '利率↓→净息差收窄vs资产质量改善'],
    ['信息技术', -1.68, 0.55, -3.05, 0.08, '成长型企业，久期长，贴现率敏感'],
    ['消费', -0.95, 0.42, -2.26, 0.05, '现金流稳定，久期短，敏感度低'],
]
row = 4
for item in beta_data:
    for col, val in enumerate(item, 1):
        cell = ws5.cell(row=row, column=col, value=val)
        cell.font = data_font
        cell.alignment = Alignment(horizontal='center' if col <= 5 else 'left')
        cell.border = thin_border
    row += 1
for col, w in enumerate([12, 16, 12, 12, 10, 40], 1):
    ws5.column_dimensions[get_column_letter(col)].width = w

# Sheet 6: 数据来源说明
ws6 = wb.create_sheet('数据来源说明')
ws6['A1'] = '数据来源与口径说明'
ws6['A1'].font = title_font
ws6.merge_cells('A1:B1')
sources = [
    ['数据项', '来源'],
    ['国债收益率', '中国货币网（chinamoney.com.cn）'],
    ['LPR利率', '中国人民银行官网（pbc.gov.cn）'],
    ['信用利差', '中债估值中心 / Wind公开数据'],
    ['A股指数', '上交所（sse.com.cn）/ 深交所（szse.cn）'],
    ['行业指数', '中证指数公司（csindex.com.cn）'],
    ['数据频率', '月频（原型展示），计划升级为日频'],
    ['数据期间', '2024年1月至2026年10月'],
    ['数据性质', '当前为基于真实趋势的模拟数据，后续将接入实时API'],
    ['理论依据', 'Mishkin《金融市场与金融机构》第十版 第3-5章、第13章'],
]
row = 3
for item in sources:
    for col, val in enumerate(item, 1):
        cell = ws6.cell(row=row, column=col, value=val)
        if row == 3:
            cell.font = header_font
            cell.fill = header_fill
        else:
            cell.font = data_font
        cell.alignment = Alignment(horizontal='left' if col == 2 else 'center')
        cell.border = thin_border
    row += 1
ws6.column_dimensions['A'].width = 16
ws6.column_dimensions['B'].width = 50

import os, csv
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, 'data')
os.makedirs(DATA_DIR, exist_ok=True)

filepath = os.path.join(DATA_DIR, 'rate-stock-linkage-dataset.xlsx')
wb.save(filepath)
print(f'Saved: {filepath}')
print(f'Sheets: {wb.sheetnames}')

# 同步导出 CSV（便于版本管理与差异比对）
csv_map = {
    '国债收益率': 'treasury_yield.csv',
    'LPR调整记录': 'lpr_adjustments.csv',
    '信用利差': 'credit_spread.csv',
    'A股指数': 'a_share_indices.csv',
    '行业利率敏感度': 'sector_rate_sensitivity.csv',
}
for sheet, fname in csv_map.items():
    ws = wb[sheet]
    rows = []
    for r in ws.iter_rows(min_row=3, values_only=True):
        if r[0] is None:
            continue
        rows.append(['' if v is None else v for v in r])
    with open(os.path.join(DATA_DIR, fname), 'w', newline='', encoding='utf-8-sig') as f:
        csv.writer(f).writerows(rows)
print('CSV exported:', list(csv_map.values()))
