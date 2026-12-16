# 版本日志（CHANGELOG）

本项目按「周次」组织迭代，版本号 `v0.x.y`；每周对应一个功能提交与一份周报（`docs/weekly/`）。

> 说明：第 1–7 周任务于 2026-12-16 集中补齐，提交时间均为真实日期，未回填历史时间；周次按十周计划的任务顺序编排。

## v0.8.0 — 第 7 周（2026-12-16）

### 新增
- `scripts/validate_data.py`：数据与产出校验（文件完整性、字段、日期连续性、取值范围、极端收益、看板与面板一致性），输出 `data/validation_report.md`（0 错误 0 警告）
- `scripts/run_all.py`：一键复现全流程（`--skip-fetch` 可离线重建）
- `requirements.txt`
- `.github/workflows/refresh.yml`：每周一自动抓取数据、重建看板并提交（GitHub Actions）

### 变更
- README 全面更新为真实数据版本（8 模块、目录结构、复现步骤、实证发现、使用边界）

## v0.7.0 — 第 6 周（2026-12-16）

### 新增
- `scripts/event_study.py`：4 次 LPR 调整的事件研究（市场调整法 AR，[−5,+5] 窗口 CAR）
- `data/event_study.csv`（16 行）
- 看板新增「八、降息事件研究」模块（行业平均 CAR、分事件分组柱状图、明细表）

### 发现
- 事件后窗口仅房地产平均 CAR 为正（+1.38%）；事件日 AR 普遍偏小；信息技术事件前 CAR 已达 +2.99%（预期提前定价）

## v0.6.0 — 第 5 周（2026-12-16）

### 新增
- `scripts/analyze_sector_beta.py`：全样本 OLS（Newey-West HAC，滞后 5 阶）+ 60 日滚动 Beta
- `data/sector_beta.csv`、`data/sector_beta_rolling.csv`
- 看板新增「七、行业利率敏感度」模块

### 修复
- `scripts/build_panel.py`：ETF 份额折算/拆分导致的价格跳变（银行 ETF 2025-07-07 −49.7%、房地产 ETF 2024-08-12 +170.1%）增加前复权处理，并重跑第 2–4 周全部产出

### 发现
- 全样本 Beta 均为正（银行 0.038、消费 0.145、房地产 0.238、信息技术 0.241，%/bp），与贴现率渠道的负向预期相反

## v0.5.0 — 第 4 周（2026-12-16）

### 新增
- `scripts/analyze_credit_events.py`：LPR 调整前后 5 个交易日信用利差、10Y 收益率、期限利差、上证变化
- `data/credit_spread_events.csv`
- 看板新增「五、降息事件与信用利差响应」模块

### 发现
- 4 次降息中 3 次信用利差走阔、1 次收窄，无一致规律

## v0.4.0 — 第 3 周（2026-12-16）

### 新增
- `scripts/build_dashboard.py`：由数据自动生成看板（JSON 内嵌，单文件离线可用）
- 看板切换为真实公开数据，新增 KPI 速览、期限利差子图、平坦区间标注、LPR 调整日竖线

### 变更
- 原型模拟数据归档至 `data/prototype_v0.1/`

## v0.3.0 — 第 2 周（2026-12-16）

### 新增
- `scripts/build_panel.py`：交易日对齐（716 个共同交易日）、期限利差、曲线形态、信用利差、收益率计算、月度面板
- `data/panel_daily.csv`（716 × 29）、`data/panel_monthly.csv`（36 行）、`data/quality_report.md`

### 修复
- `load_treasury()` 列顺序错位导致 date 被重命名为 Y1 的问题

## v0.2.0 — 第 1 周（2026-12-16）

### 新增
- `scripts/data_fetcher.py`：中国货币网中债收益率曲线（按半年切片）、LPR、新浪指数/ETF 日线
- `data/raw/`：treasury_yield_raw.csv（736 行）、credit_curve_raw.csv（736 行）、lpr_raw.csv、indices_raw.csv（5012 行）

## v0.1.1 — 2026-12-16

### 变更
- 整理项目仓库结构：`data/`、`scripts/`、`docs/` 分层
- 新增数据字典与口径说明（`docs/数据说明与字段口径.md`）
- 新增项目周报与版本日志
- 数据集同步导出 5 个 CSV，便于版本差异比对
- 看板文件统一命名为 `index.html`
- 修正看板署名（陶鑫强 3202610032）与收益率曲线期间标注（2024–2026）

## v0.1.0 — 2026-10-27（期中原型）

### 新增
- 交互式看板 `index.html`：6 个模块（收益率曲线、信用利差、利率-股指叠加、行业敏感度热力图、LPR-股指、传导 Sankey 图）
- 数据集 `rate-stock-linkage-dataset.xlsx`：6 个工作表
- 数据生成脚本 `scripts/generate_dataset.py`
- 期中项目说明（四部分）：知识点与问题、原型与成果、行业对标、十周计划

### 已知限制（已在 v0.2.0–v0.4.0 解决）
- 数据为模拟演示数据 → 第 1 周接入真实公开数据
- 行业敏感度 Beta 为示例估计值 → 第 5 周重新估计
- 尚未部署在线版本 → 第 8 周计划部署
