# 数据与产出校验报告（自动生成）

## 1. 文件完整性
- [PASS] raw/treasury_yield_raw.csv
- [PASS] raw/credit_curve_raw.csv
- [PASS] raw/lpr_raw.csv
- [PASS] raw/indices_raw.csv
- [PASS] panel_daily.csv
- [PASS] panel_monthly.csv
- [PASS] sector_beta.csv
- [PASS] sector_beta_rolling.csv
- [PASS] event_study.csv
- [PASS] credit_spread_events.csv
- [PASS] index.html 存在

## 2. 日频面板结构
- [PASS] 字段完整（29 列）
- [PASS] 日期唯一
- [PASS] 日期递增
- [PASS] 无超过 15 个自然日的缺口（最大间隔 11 天）

## 3. 取值范围
- [PASS] Y1 在 0~10% 区间（0.931~2.154）
- [PASS] Y3 在 0~10% 区间（1.083~2.342）
- [PASS] Y5 在 0~10% 区间（1.238~2.441）
- [PASS] Y10 在 0~10% 区间（1.501~2.560）
- [PASS] Y30 在 0~10% 区间（1.799~2.842）
- [PASS] 信用利差为正（23.1~62.8bp）

## 4. 极端收益检查（|日收益| > 阈值）
- [PASS] SSE 无 |日收益|>15% 的观测
- [PASS] CSI300 无 |日收益|>15% 的观测
- [PASS] GEM 无 |日收益|>22% 的观测
- [PASS] BANK 无 |日收益|>15% 的观测
- [PASS] REALESTATE 无 |日收益|>15% 的观测
- [PASS] TECH 无 |日收益|>15% 的观测
- [PASS] CONSUMER 无 |日收益|>15% 的观测

## 5. 看板与面板一致性
- [PASS] 看板样本数 716 与面板一致
- [PASS] 看板最新日期与面板一致

## 6. 结论
- 错误 0 项，警告 0 项
- 结果：**全部通过**
