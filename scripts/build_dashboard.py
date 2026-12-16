"""第 3 周：由真实数据生成交互式看板 index.html

读取
- data/panel_daily.csv      日频面板（真实公开数据）
- data/raw/lpr_raw.csv      LPR 报价序列
- data/sector_beta.csv      行业利率敏感度（第 5 周产出，存在时渲染）
- data/sector_beta_rolling.csv  滚动 Beta（第 5 周产出，存在时渲染）
- data/event_study.csv      降息事件研究结果（第 6 周产出，存在时渲染）

输出
- index.html                自包含看板（数据以 JSON 内嵌，仅依赖 Plotly CDN）

用法：python scripts/build_dashboard.py
"""
import os
import json

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

TENORS = ["Y1", "Y3", "Y5", "Y10", "Y30"]
SECTOR_COLS = ["BANK", "REALESTATE", "TECH", "CONSUMER"]
SECTOR_CN = {"BANK": "银行", "REALESTATE": "房地产", "TECH": "信息技术", "CONSUMER": "消费",
             "SSE": "上证综指", "CSI300": "沪深300", "GEM": "创业板指"}


def _clean(vals, nd=4):
    out = []
    for v in vals:
        if pd.isna(v):
            out.append(None)
        else:
            out.append(round(float(v), nd))
    return out


def build_payload():
    daily = pd.read_csv(os.path.join(DATA, "panel_daily.csv"), parse_dates=["date"])
    dates = daily["date"].dt.strftime("%Y-%m-%d").tolist()

    series = {}
    for c in TENORS + ["C5", "C10", "term_spread_10_1", "term_spread_10_5",
                       "credit_spread_5y", "credit_spread_10y",
                       "SSE", "CSI300", "GEM", "BANK", "REALESTATE", "TECH", "CONSUMER"]:
        if c in daily.columns:
            series[c] = _clean(daily[c], 2 if c in ("SSE", "CSI300", "GEM", "BANK", "REALESTATE", "TECH", "CONSUMER") else 4)

    # 标准化指数（基期=100）
    norm = {}
    for c in ["SSE", "CSI300", "GEM", "BANK", "REALESTATE", "TECH", "CONSUMER"]:
        base = daily[c].dropna().iloc[0]
        norm[c] = _clean(daily[c] / base * 100, 2)

    # LPR 调整事件
    lpr = pd.read_csv(os.path.join(DATA, "raw", "lpr_raw.csv"), parse_dates=["日期"])
    lpr["chg1"] = lpr["LPR1Y"].diff().round(2)
    lpr["chg5"] = lpr["LPR5Y"].diff().round(2)
    ev = lpr[(lpr["chg1"] != 0) | (lpr["chg5"] != 0)]
    ev = ev[(ev["日期"] >= daily["date"].min()) & (ev["日期"] <= daily["date"].max())]
    events = []
    for _, r in ev.iterrows():
        parts = []
        if r["chg1"] != 0:
            parts.append(f"1Y {r['chg1']*100:+.0f}bp")
        if r["chg5"] != 0:
            parts.append(f"5Y {r['chg5']*100:+.0f}bp")
        events.append({
            "date": r["日期"].strftime("%Y-%m-%d"),
            "label": "LPR " + " / ".join(parts),
            "lpr1y": float(r["LPR1Y"]),
            "lpr5y": float(r["LPR5Y"]),
        })

    # 最新 KPI
    last = daily.iloc[-1]
    prev20 = daily.iloc[-21] if len(daily) > 21 else daily.iloc[0]
    kpi = {
        "date": last["date"].strftime("%Y-%m-%d"),
        "Y10": round(float(last["Y10"]), 2),
        "Y10_chg20": round((last["Y10"] - prev20["Y10"]) * 100, 1),
        "spread": round(float(last["term_spread_10_1"]), 2),
        "spread_chg20": round((last["term_spread_10_1"] - prev20["term_spread_10_1"]) * 100, 1),
        "cs": round(float(last["credit_spread_5y"]), 1),
        "cs_chg20": round(float(last["credit_spread_5y"] - prev20["credit_spread_5y"]), 1),
        "sse": round(float(last["SSE"]), 1),
        "sse_chg20": round((last["SSE"] / prev20["SSE"] - 1) * 100, 1),
        "csi": round(float(last["CSI300"]), 1),
        "csi_chg20": round((last["CSI300"] / prev20["CSI300"] - 1) * 100, 1),
        "shape": str(last["curve_shape"]),
        "n": int(len(daily)),
        "start": daily["date"].min().strftime("%Y-%m-%d"),
    }

    payload = {
        "dates": dates,
        "series": series,
        "norm": norm,
        "events": events,
        "kpi": kpi,
        "sectorBeta": [],
        "betaRolling": None,
        "eventStudy": [],
    }

    beta_path = os.path.join(DATA, "sector_beta.csv")
    if os.path.exists(beta_path):
        b = pd.read_csv(beta_path)
        payload["sectorBeta"] = b.to_dict(orient="records")

    roll_path = os.path.join(DATA, "sector_beta_rolling.csv")
    if os.path.exists(roll_path):
        r = pd.read_csv(roll_path, parse_dates=["date"])
        payload["betaRolling"] = {
            "dates": r["date"].dt.strftime("%Y-%m-%d").tolist(),
            **{c: _clean(r[c], 3) for c in r.columns if c != "date"},
        }

    ev_path = os.path.join(DATA, "event_study.csv")
    if os.path.exists(ev_path):
        e = pd.read_csv(ev_path)
        payload["eventStudy"] = e.to_dict(orient="records")

    ce_path = os.path.join(DATA, "credit_spread_events.csv")
    payload["creditEvents"] = pd.read_csv(ce_path).to_dict(orient="records") if os.path.exists(ce_path) else []

    return payload


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>利率-股价联动分析看板 | 陶鑫强 3202610032</title>
<script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { font-family: "Microsoft YaHei", "PingFang SC", "Helvetica Neue", Arial, sans-serif; background: #f0f2f5; color: #333; line-height: 1.6; }
  .header { background: linear-gradient(135deg, #1a237e 0%, #283593 50%, #3949ab 100%); color: #fff; padding: 30px 40px; text-align: center; }
  .header h1 { font-size: 26px; margin-bottom: 8px; }
  .header .subtitle { font-size: 14px; opacity: 0.88; }
  .header .meta { font-size: 12px; opacity: 0.75; margin-top: 6px; }
  .container { max-width: 1400px; margin: 0 auto; padding: 20px; }
  .section-title { font-size: 18px; font-weight: 700; color: #1a237e; border-left: 4px solid #3949ab; padding-left: 12px; margin: 30px 0 15px 0; }
  .card { background: #fff; border-radius: 10px; padding: 20px; margin-bottom: 20px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); }
  .card-title { font-size: 16px; font-weight: 600; color: #333; margin-bottom: 4px; }
  .card-sub { font-size: 12px; color: #777; margin-bottom: 12px; }
  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
  @media (max-width: 900px) { .grid-2 { grid-template-columns: 1fr; } }
  .stat-row { display: flex; gap: 16px; flex-wrap: wrap; margin-bottom: 6px; }
  .stat-box { flex: 1; min-width: 170px; background: #f8f9ff; border-radius: 8px; padding: 14px; text-align: center; }
  .stat-box .label { font-size: 12px; color: #666; margin-bottom: 4px; }
  .stat-box .value { font-size: 22px; font-weight: 700; color: #1a237e; }
  .stat-box .change { font-size: 12px; margin-top: 4px; color: #666; }
  .up { color: #d32f2f !important; }
  .down { color: #2e7d32 !important; }
  .chart-container { width: 100%; height: 380px; }
  .chart-container.tall { height: 430px; }
  .footer { text-align: center; padding: 20px; color: #888; font-size: 12px; border-top: 1px solid #ddd; margin-top: 30px; }
  .note { font-size: 13px; color: #666; margin-top: 8px; line-height: 1.6; }
  .theory-box { background: #e8eaf6; border-left: 3px solid #3949ab; padding: 10px 14px; margin: 8px 0; font-size: 13px; color: #333; border-radius: 0 6px 6px 0; }
  .theory-box strong { color: #1a237e; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  table th { background: #3949ab; color: #fff; padding: 9px; text-align: center; font-weight: 600; }
  table td { padding: 8px 10px; border-bottom: 1px solid #e0e0e0; text-align: center; }
  table tr:hover { background: #f5f5f5; }
  .badge { display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 600; }
  .badge-red { background: #ffebee; color: #c62828; }
  .badge-green { background: #e8f5e9; color: #2e7d32; }
  .badge-blue { background: #e3f2fd; color: #1565c0; }
  .badge-gray { background: #eceff1; color: #455a64; }
  .data-tag { display:inline-block; background:#e8f5e9; color:#2e7d32; border-radius: 12px; padding: 2px 12px; font-size: 12px; margin-top: 8px; }
  .method { background:#fafafa; border:1px solid #eee; border-radius:6px; padding:10px 14px; font-size:12px; color:#555; margin-top:10px; line-height:1.7; }
</style>
</head>
<body>

<div class="header">
  <h1>利率-股价联动分析看板</h1>
  <div class="subtitle">中国国债收益率、信用利差与 A 股市场估值的联动关系</div>
  <div class="meta">金融市场与金融机构期中项目 | 陶鑫强（3202610032）| 数据更新：__UPDATED__</div>
  <div class="data-tag">真实公开数据 · 日频 · __NDAYS__ 个交易日（__START__ 起）</div>
</div>

<div class="container">

  <div class="section-title">一、理论分析框架</div>
  <div class="card">
    <div class="theory-box"><strong>第三章·利率的含义：</strong>到期收益率是衡量利率的核心指标；国债收益率是无风险利率基准，实际利率 ≈ 名义利率 − 预期通胀。</div>
    <div class="theory-box"><strong>第四章·利率的变动：</strong>债券供给与需求决定均衡利率；宽松货币政策增加货币供给、压低利率。</div>
    <div class="theory-box"><strong>第五章·风险结构与期限结构：</strong>期限利差（10Y−1Y）刻画收益率曲线形态；信用利差（AAA 中短票 − 国债）刻画违约风险溢价。</div>
    <div class="theory-box"><strong>第十三章·股票市场：</strong>戈登增长模型 P = D₁/(k − g)，贴现率 k = 无风险利率 + 风险溢价；利率下行→k 下行→估值上行，但不同行业久期与杠杆不同，敏感度存在系统性差异。</div>
  </div>

  <div class="section-title">二、关键指标速览（最新交易日 __KPI_DATE__）</div>
  <div class="card">
    <div class="stat-row">
      <div class="stat-box"><div class="label">10 年期国债收益率</div><div class="value">__K_Y10__%</div><div class="change">近 20 日 <span class="__K_Y10_CLS__">__K_Y10_CHG__ bp</span></div></div>
      <div class="stat-box"><div class="label">期限利差（10Y−1Y）</div><div class="value">__K_SP__ pp</div><div class="change">近 20 日 <span class="__K_SP_CLS__">__K_SP_CHG__ bp</span> · 形态：__K_SHAPE__</div></div>
      <div class="stat-box"><div class="label">信用利差（AAA 5Y−国债 5Y）</div><div class="value">__K_CS__ bp</div><div class="change">近 20 日 <span class="__K_CS_CLS__">__K_CS_CHG__ bp</span></div></div>
      <div class="stat-box"><div class="label">上证综指</div><div class="value">__K_SSE__</div><div class="change">近 20 日 <span class="__K_SSE_CLS__">__K_SSE_CHG__%</span></div></div>
      <div class="stat-box"><div class="label">沪深 300</div><div class="value">__K_CSI__</div><div class="change">近 20 日 <span class="__K_CSI_CLS__">__K_CSI_CHG__%</span></div></div>
    </div>
    <div class="note">涨跌颜色按中国市场惯例：红色为上行、绿色为下行。收益率上行记为红色（利率上行对债券价格偏空、对估值构成压力）。</div>
  </div>

  <div class="section-title">三、收益率曲线与期限结构</div>
  <div class="card">
    <div class="card-title">国债到期收益率曲线（1Y / 3Y / 5Y / 10Y / 30Y）</div>
    <div class="card-sub">点击图例可隐藏/显示期限；浅灰竖条表示 10Y−1Y 期限利差处于「平坦」区间的时段</div>
    <div class="chart-container" id="chart_yield"></div>
    <div class="chart-container" id="chart_term" style="height:260px;margin-top:8px;"></div>
    <div class="method">口径：中债国债收益率曲线（中国货币网），日频。期限利差 = 10Y − 1Y（百分点）；形态划分：&gt;0.30 正常、0.10–0.30 平坦、0–0.10 极平坦、&lt;0 倒挂。</div>
  </div>

  <div class="section-title">四、信用利差与风险结构</div>
  <div class="card">
    <div class="card-title">信用利差（AAA 中短期票据 5Y − 国债 5Y，bp）</div>
    <div class="card-sub">虚线为 LPR 调整日；利差走阔反映风险溢价上升或流动性收紧</div>
    <div class="chart-container" id="chart_credit"></div>
    <div class="method">口径：中债中短期票据收益率曲线(AAA) 5Y 减去同期限国债收益率，单位 bp。AAA 中短票曲线无 30Y 报价，故不计算 30Y 信用利差。该口径为公开数据可得的最接近替代，区别于中债企业债 AA+ 曲线。</div>
  </div>

  __CREDIT_EVENT_SECTION__

  <div class="section-title">六、利率与股指联动</div>
  <div class="card">
    <div class="card-title">10 年期国债收益率 vs A 股指数（标准化，基期=100）</div>
    <div class="card-sub">右轴为 10Y 收益率（%），左轴为指数标准化点位；点击图例可切换指数</div>
    <div class="chart-container tall" id="chart_overlay"></div>
    <div class="method">指数区间：__START__ 至 __UPDATED__，基期为首个交易日。行业指数以行业 ETF 收盘价作为代理变量（银行 ETF 512800、房地产 ETF 512200、信息技术 ETF 159939、消费 ETF 159928），存在跟踪误差，结论仅作方向性参考。</div>
  </div>

  __BETA_SECTION__

  __EVENT_SECTION__

  <div class="section-title">数据来源与使用边界</div>
  <div class="card">
    <table>
      <tr><th>数据项</th><th>来源</th><th>频率</th><th>口径</th></tr>
      <tr><td>国债收益率曲线</td><td>中国货币网（中债估值）</td><td>日频</td><td>1Y/3Y/5Y/10Y/30Y 到期收益率</td></tr>
      <tr><td>AAA 中短期票据曲线</td><td>中国货币网（中债估值）</td><td>日频</td><td>1Y/3Y/5Y/10Y</td></tr>
      <tr><td>LPR</td><td>中国人民银行（东方财富转载）</td><td>月频</td><td>1 年期、5 年期以上</td></tr>
      <tr><td>A 股指数</td><td>新浪财经日线接口</td><td>日频</td><td>收盘价</td></tr>
      <tr><td>行业 ETF</td><td>新浪财经日线接口</td><td>日频</td><td>收盘价（行业代理）</td></tr>
    </table>
    <div class="note" style="margin-top:12px;">
      <strong>使用边界：</strong>①本看板用于课程学习与实证演示，不构成投资建议；②行业 ETF 为代理变量，与中证行业指数存在跟踪误差；
      ③降息事件样本仅 4 次，事件研究结论仅作方向性参考；④数据来自公开接口，可能存在接口口径调整，使用前请核对原始来源。
    </div>
  </div>

  <div class="footer">利率-股价联动分析看板 · 陶鑫强 3202610032 · 金融市场与金融机构期中项目 · 数据更新 __UPDATED__</div>
</div>

<script id="payload" type="application/json">__PAYLOAD__</script>
<script>
const P = JSON.parse(document.getElementById('payload').textContent);
const FONT = { family: 'Microsoft YaHei, PingFang SC, Arial, sans-serif', size: 12, color: '#333' };
const GRID = '#e8e8e8';
const CFG = { responsive: true, displaylogo: false, modeBarButtonsToRemove: ['lasso2d','select2d'] };
const LAYOUT_BASE = {
  font: FONT, paper_bgcolor: '#fff', plot_bgcolor: '#fff',
  margin: { l: 55, r: 55, t: 20, b: 40 },
  hovermode: 'x unified',
  legend: { orientation: 'h', y: -0.18, x: 0 },
  xaxis: { gridcolor: GRID, rangeslider: { visible: false } },
  yaxis: { gridcolor: GRID }
};
const TENOR_CN = { Y1: '1年期', Y3: '3年期', Y5: '5年期', Y10: '10年期', Y30: '30年期' };

// ---------- 1. 收益率曲线 ----------
(function () {
  const colors = { Y1: '#1e88e5', Y3: '#43a047', Y5: '#fb8c00', Y10: '#e53935', Y30: '#8e24aa' };
  const traces = Object.keys(TENOR_CN).map(k => ({
    x: P.dates, y: P.series[k], name: TENOR_CN[k], mode: 'lines',
    line: { width: 1.6, color: colors[k] },
    hovertemplate: TENOR_CN[k] + ' %{y:.3f}%<extra></extra>'
  }));
  // 平坦区间竖条
  const shapes = [];
  let inFlat = false, start = null;
  for (let i = 0; i < P.dates.length; i++) {
    const sp = P.series.term_spread_10_1[i];
    const flat = sp !== null && sp <= 0.30;
    if (flat && !inFlat) { inFlat = true; start = P.dates[i]; }
    if (!flat && inFlat) { inFlat = false; shapes.push({ type: 'rect', xref: 'x', yref: 'paper', x0: start, x1: P.dates[i - 1], y0: 0, y1: 1, fillcolor: 'rgba(150,150,150,0.16)', line: { width: 0 }, layer: 'below' }); }
  }
  if (inFlat) shapes.push({ type: 'rect', xref: 'x', yref: 'paper', x0: start, x1: P.dates[P.dates.length - 1], y0: 0, y1: 1, fillcolor: 'rgba(150,150,150,0.16)', line: { width: 0 }, layer: 'below' });

  Plotly.newPlot('chart_yield', traces, Object.assign({}, LAYOUT_BASE, {
    shapes: shapes, yaxis: { title: '到期收益率（%）', gridcolor: GRID, ticksuffix: '%' },
    hovermode: 'x unified'
  }), CFG);

  Plotly.newPlot('chart_term', [{
    x: P.dates, y: P.series.term_spread_10_1, type: 'scatter', mode: 'lines', fill: 'tozeroy',
    line: { width: 1.4, color: '#3949ab' }, fillcolor: 'rgba(57,73,171,0.12)', name: '期限利差 10Y−1Y',
    hovertemplate: '期限利差 %{y:.3f} pp<extra></extra>'
  }], Object.assign({}, LAYOUT_BASE, {
    margin: { l: 55, r: 55, t: 8, b: 30 }, showlegend: false,
    yaxis: { title: '10Y−1Y（百分点）', gridcolor: GRID, zeroline: true, zerolinecolor: '#999' },
    shapes: [
      { type: 'line', xref: 'paper', yref: 'y', x0: 0, x1: 1, y0: 0.30, y1: 0.30, line: { color: '#fb8c00', dash: 'dot', width: 1 } },
      { type: 'line', xref: 'paper', yref: 'y', x0: 0, x1: 1, y0: 0.10, y1: 0.10, line: { color: '#e53935', dash: 'dot', width: 1 } }
    ]
  }), CFG);
})();

// ---------- 2. 信用利差 ----------
(function () {
  const trace = {
    x: P.dates, y: P.series.credit_spread_5y, type: 'scatter', mode: 'lines',
    line: { width: 1.6, color: '#00897b' }, name: '信用利差 5Y',
    hovertemplate: '信用利差 %{y:.1f} bp<extra></extra>'
  };
  const shapes = P.events.map(e => ({ type: 'line', xref: 'x', yref: 'paper', x0: e.date, x1: e.date, y0: 0, y1: 1, line: { color: '#e53935', dash: 'dash', width: 1 } }));
  const annotations = P.events.map(e => ({ x: e.date, y: 1.02, xref: 'x', yref: 'paper', text: e.label, showarrow: false, font: { size: 10, color: '#c62828' }, textangle: -35, yanchor: 'bottom' }));
  Plotly.newPlot('chart_credit', [trace], Object.assign({}, LAYOUT_BASE, {
    shapes: shapes, annotations: annotations, showlegend: false,
    margin: { l: 55, r: 55, t: 48, b: 40 },
    yaxis: { title: '信用利差（bp）', gridcolor: GRID }
  }), CFG);
})();

// ---------- 3. 利率-股指叠加 ----------
(function () {
  const colors = { SSE: '#1a237e', CSI300: '#e53935', GEM: '#8e24aa', BANK: '#1565c0', REALESTATE: '#ef6c00', TECH: '#2e7d32', CONSUMER: '#6d4c41' };
  const cn = { SSE: '上证综指', CSI300: '沪深300', GEM: '创业板指', BANK: '银行ETF', REALESTATE: '房地产ETF', TECH: '信息技术ETF', CONSUMER: '消费ETF' };
  const traces = Object.keys(colors).map(k => ({
    x: P.dates, y: P.norm[k], name: cn[k], mode: 'lines', line: { width: 1.3, color: colors[k] },
    hovertemplate: cn[k] + ' %{y:.1f}<extra></extra>'
  }));
  traces.push({
    x: P.dates, y: P.series.Y10, name: '10Y国债收益率（右轴）', mode: 'lines', yaxis: 'y2',
    line: { width: 2.0, color: '#000', dash: 'dot' },
    hovertemplate: '10Y %{y:.3f}%<extra></extra>'
  });
  Plotly.newPlot('chart_overlay', traces, Object.assign({}, LAYOUT_BASE, {
    yaxis: { title: '标准化指数（基期=100）', gridcolor: GRID },
    yaxis2: { title: '10Y 收益率（%）', overlaying: 'y', side: 'right', gridcolor: 'transparent', ticksuffix: '%' },
    legend: { orientation: 'h', y: -0.22, x: 0, font: { size: 11 } },
    margin: { l: 55, r: 60, t: 20, b: 60 }
  }), CFG);
})();

// ---------- 4. 降息事件与信用利差响应（第 4 周产出存在时渲染） ----------
__CREDIT_EVENT_JS__

// ---------- 5. 行业利率敏感度（第 5 周产出存在时渲染） ----------
__BETA_JS__

// ---------- 6. 降息事件研究（第 6 周产出存在时渲染） ----------
__EVENT_JS__
</script>
</body>
</html>
"""


def fmt_kpi(k):
    def cls(v, invert=False):
        # 中国市场惯例：上行红、下行绿
        if v > 0:
            return "up"
        if v < 0:
            return "down"
        return ""
    return {
        "__K_Y10__": f"{k['Y10']:.2f}",
        "__K_Y10_CHG__": f"{k['Y10_chg20']:+.1f}",
        "__K_Y10_CLS__": cls(k["Y10_chg20"]),
        "__K_SP__": f"{k['spread']:.2f}",
        "__K_SP_CHG__": f"{k['spread_chg20']:+.1f}",
        "__K_SP_CLS__": cls(k["spread_chg20"]),
        "__K_SHAPE__": k["shape"],
        "__K_CS__": f"{k['cs']:.1f}",
        "__K_CS_CHG__": f"{k['cs_chg20']:+.1f}",
        "__K_CS_CLS__": cls(k["cs_chg20"]),
        "__K_SSE__": f"{k['sse']:.1f}",
        "__K_SSE_CHG__": f"{k['sse_chg20']:+.1f}",
        "__K_SSE_CLS__": cls(k["sse_chg20"]),
        "__K_CSI__": f"{k['csi']:.1f}",
        "__K_CSI_CHG__": f"{k['csi_chg20']:+.1f}",
        "__K_CSI_CLS__": cls(k["csi_chg20"]),
    }


def credit_event_section(payload):
    ev = payload.get("creditEvents") or []
    if not ev:
        return "", ""
    rows = []
    for r in ev:
        sd = r["spread_delta_bp"]
        cls = "up" if sd > 0 else ("down" if sd < 0 else "")
        rows.append(
            f"<tr><td>{r['event_date']}</td><td>{r['lpr1y_chg_bp']:+d} / {r['lpr5y_chg_bp']:+d}</td>"
            f"<td>{r['spread_pre_bp']:.1f}</td><td>{r['spread_post_bp']:.1f}</td>"
            f"<td class='{cls}'>{sd:+.1f}</td><td>{r['y10_delta_bp']:+.1f}</td>"
            f"<td>{r['term_delta_bp']:+.1f}</td><td>{r['sse_delta_pct']:+.2f}%</td></tr>"
        )
    html = f"""
  <div class="section-title">五、降息事件与信用利差响应</div>
  <div class="card">
    <div class="card-title">LPR 调整前后 5 个交易日：信用利差、10Y 收益率与股指的均值变化</div>
    <div class="card-sub">事件日取 LPR 报价日（每月 20 日）或其后首个交易日；「前/后」各取 5 个交易日均值</div>
    <div class="grid-2">
      <div class="chart-container" id="chart_credit_event"></div>
      <div class="chart-container" id="chart_credit_event2"></div>
    </div>
    <table style="margin-top:14px;">
      <tr><th>调整日</th><th>1Y / 5Y LPR 变动(bp)</th><th>调整前利差(bp)</th><th>调整后利差(bp)</th><th>利差变化(bp)</th><th>10Y 变化(bp)</th><th>期限利差变化(bp)</th><th>上证 5 日均值变化</th></tr>
      {''.join(rows)}
    </table>
    <div class="note">样本期内共 4 次 LPR 调整：3 次利差走阔（+1.4 ~ +2.6bp）、1 次收窄（−4.1bp），未呈现一致的「降息→利差收窄」规律。可能原因：降息落地时市场已提前定价（预期已被收益率曲线反映），且信用利差更多由信用风险与流动性溢价主导，而非政策利率本身。样本量仅 4 次，结论仅作方向性参考。</div>
  </div>
"""
    js = """
(function () {
  const E = P.creditEvents || [];
  if (!E.length) return;
  const dates = E.map(e => e.event_date);
  Plotly.newPlot('chart_credit_event', [
    { x: dates, y: E.map(e => e.spread_delta_bp), type: 'bar', name: '信用利差变化(bp)', marker: { color: E.map(e => e.spread_delta_bp >= 0 ? '#e53935' : '#2e7d32') }, hovertemplate: '%{y:+.1f} bp<extra></extra>' }
  ], Object.assign({}, LAYOUT_BASE, {
    showlegend: false, margin: { l: 55, r: 20, t: 30, b: 50 },
    title: { text: '信用利差 5 日均值变化（bp）', font: { size: 13 } },
    yaxis: { gridcolor: GRID, zeroline: true, zerolinecolor: '#999' },
    xaxis: { gridcolor: GRID, tickangle: -20 }
  }), CFG);

  Plotly.newPlot('chart_credit_event2', [
    { x: dates, y: E.map(e => e.y10_delta_bp), type: 'bar', name: '10Y 收益率变化(bp)', marker: { color: '#3949ab' }, hovertemplate: '%{y:+.1f} bp<extra></extra>' },
    { x: dates, y: E.map(e => e.sse_delta_pct), type: 'scatter', mode: 'lines+markers', name: '上证 5 日均值变化(%)', yaxis: 'y2', line: { color: '#fb8c00' }, hovertemplate: '%{y:+.2f}%<extra></extra>' }
  ], Object.assign({}, LAYOUT_BASE, {
    margin: { l: 55, r: 55, t: 30, b: 50 },
    title: { text: '10Y 收益率变化（柱，左轴）与上证变化（线，右轴）', font: { size: 13 } },
    yaxis: { gridcolor: GRID, zeroline: true, zerolinecolor: '#999' },
    yaxis2: { overlaying: 'y', side: 'right', ticksuffix: '%', gridcolor: 'transparent' },
    xaxis: { gridcolor: GRID, tickangle: -20 },
    legend: { orientation: 'h', y: -0.28, x: 0 }
  }), CFG);
})();
"""
    return html, js


def event_section(payload):
    ev = payload.get("eventStudy") or []
    if not ev:
        return "", ""
    ev_df = pd.DataFrame(ev)
    sectors = ["银行", "房地产", "信息技术", "消费"]
    dates = sorted(ev_df["event_date"].unique().tolist())
    # 行业汇总
    piv = ev_df.pivot_table(index="sector", values=["car_pre_pct", "car_post_pct", "car_total_pct", "ar_t0_pct"], aggfunc="mean")
    srows = []
    for s in sectors:
        r = piv.loc[s]
        srows.append(
            f"<tr><td>{s}</td><td>{r['car_pre_pct']:+.2f}%</td><td>{r['ar_t0_pct']:+.2f}%</td>"
            f"<td>{r['car_post_pct']:+.2f}%</td><td>{r['car_total_pct']:+.2f}%</td></tr>"
        )
    # 明细表
    drows = []
    for d in dates:
        sub = ev_df[ev_df["event_date"] == d]
        chg = f"{int(sub['lpr1y_chg_bp'].iloc[0]):+d} / {int(sub['lpr5y_chg_bp'].iloc[0]):+d}"
        cells = "".join(f"<td>{sub[sub['sector']==s]['car_total_pct'].iloc[0]:+.2f}%</td>" for s in sectors)
        drows.append(f"<tr><td>{d}</td><td>{chg}</td>{cells}</tr>")

    html = f"""
  <div class="section-title">八、降息事件研究（事件窗口 CAR）</div>
  <div class="card">
    <div class="card-title">LPR 调整事件窗口 [−5, +5] 累计异常收益（市场调整法：行业收益 − 沪深 300 收益）</div>
    <div class="card-sub">左：各行业 4 次事件平均 CAR；右：分事件的全窗口 CAR（4 个行业）</div>
    <div class="grid-2">
      <div class="chart-container" id="chart_event"></div>
      <div class="chart-container" id="chart_event2"></div>
    </div>
    <h4 style="margin:16px 0 8px;font-size:14px;color:#1a237e;">按行业汇总（4 次事件均值）</h4>
    <table>
      <tr><th>行业</th><th>事件前 CAR [−5,−1]</th><th>事件日 AR</th><th>事件后 CAR [0,+5]</th><th>全窗口 CAR</th></tr>
      {''.join(srows)}
    </table>
    <h4 style="margin:16px 0 8px;font-size:14px;color:#1a237e;">分事件全窗口 CAR 明细</h4>
    <table>
      <tr><th>调整日</th><th>1Y/5Y 变动(bp)</th><th>银行</th><th>房地产</th><th>信息技术</th><th>消费</th></tr>
      {''.join(drows)}
    </table>
    <div class="note">结论：4 次事件中，事件后窗口仅房地产平均 CAR 为正（+1.38%），银行/消费略为负；事件日 AR 普遍偏小（−0.64% ~ +0.32%），且信息技术事件前 CAR 已明显为正（+2.99%），提示市场对降息存在提前定价。总体上**未能识别出稳定的「降息→行业上涨」效应**，与有效市场假说及「政策预期已被价格反映」一致；样本仅 4 次，统计效力不足，结论仅作方向性参考。</div>
  </div>
"""
    js = """
(function () {
  const E = P.eventStudy || [];
  if (!E.length) return;
  const sectors = ['银行', '房地产', '信息技术', '消费'];
  const colors = { '银行': '#1565c0', '房地产': '#ef6c00', '信息技术': '#2e7d32', '消费': '#6d4c41' };
  const events = [...new Set(E.map(e => e.event_date))].sort();
  const traces = sectors.map(s => ({
    x: events, y: events.map(d => { const r = E.find(e => e.event_date === d && e.sector === s); return r ? r.car_total_pct : null; }),
    type: 'bar', name: s, marker: { color: colors[s] },
    hovertemplate: s + ' %{y:+.2f}%<extra></extra>'
  }));
  Plotly.newPlot('chart_event2', traces, Object.assign({}, LAYOUT_BASE, {
    barmode: 'group', margin: { l: 50, r: 20, t: 34, b: 60 },
    title: { text: '分事件全窗口 CAR（%）', font: { size: 12 } },
    yaxis: { gridcolor: GRID, zeroline: true, zerolinecolor: '#999', ticksuffix: '%' },
    xaxis: { gridcolor: GRID, tickangle: -15 },
    legend: { orientation: 'h', y: -0.25, x: 0, font: { size: 11 } }
  }), CFG);

  const mean = sectors.map(s => { const v = E.filter(e => e.sector === s).map(e => e.car_total_pct); return v.reduce((a, b) => a + b, 0) / v.length; });
  Plotly.newPlot('chart_event', [{
    x: sectors, y: mean, type: 'bar', marker: { color: sectors.map(s => colors[s]) },
    text: mean.map(v => v.toFixed(2) + '%'), textposition: 'outside',
    hovertemplate: '%{x}: %{y:+.2f}%<extra></extra>'
  }], Object.assign({}, LAYOUT_BASE, {
    showlegend: false, margin: { l: 50, r: 20, t: 34, b: 40 },
    title: { text: '各行业平均全窗口 CAR（%）', font: { size: 12 } },
    yaxis: { gridcolor: GRID, zeroline: true, zerolinecolor: '#999', ticksuffix: '%' }
  }), CFG);
})();
"""
    return html, js


def beta_section(payload):
    if not payload["sectorBeta"]:
        return "", ""
    rows = []
    for r in payload["sectorBeta"]:
        sig = "***" if abs(r.get("t", 0)) > 2.58 else ("**" if abs(r.get("t", 0)) > 1.96 else "")
        rows.append(
            f"<tr><td>{r['sector']}</td><td>{r['beta']:.4f}</td><td>{r.get('beta_per_100bp', r['beta']*100):.2f}</td><td>{r['se']:.4f}</td>"
            f"<td>{r['t']:.2f} {sig}</td><td>{r['r2']:.3f}</td><td>{r['n']}</td><td style='text-align:left'>{r.get('note','')}</td></tr>"
        )
    html = f"""
  <div class="section-title">七、行业利率敏感度</div>
  <div class="card">
    <div class="card-title">行业日收益率对 10Y 国债收益率日变动的回归系数（全样本）</div>
    <div class="card-sub">模型：r_industry,t = α + β·ΔY10,t + ε_t（r 单位 %，ΔY10 单位 bp）；β&gt;0 表示利率上行当日行业同向上涨，β&lt;0 表示反向</div>
    <div class="grid-2">
      <div class="chart-container" id="chart_beta"></div>
      <div class="chart-container" id="chart_beta_roll"></div>
    </div>
    <table style="margin-top:14px;">
      <tr><th>行业（代理 ETF）</th><th>Beta（%/bp）</th><th>每 100bp 对应（%）</th><th>标准误</th><th>t 值</th><th>R²</th><th>样本数</th><th>理论解释</th></tr>
      {''.join(rows)}
    </table>
    <div class="note">*** p&lt;0.01，** p&lt;0.05（双侧，Newey-West 异方差自相关稳健标准误，滞后 5 阶）。右图为 60 个交易日滚动窗口的 Beta 估计，展示敏感度的时变性。注意：全样本 Beta 为「同期相关」，受宏观经济与风险偏好共同驱动，并不直接等同于教科书中的贴现率渠道，解读需结合第 6 周事件研究。</div>
  </div>
"""
    js = """
(function () {
  const B = P.sectorBeta || [];
  if (!B.length) return;
  const names = B.map(b => b.sector);
  Plotly.newPlot('chart_beta', [{
    y: names, x: B.map(b => b.beta_per_100bp), type: 'bar', orientation: 'h',
    marker: { color: B.map(b => b.beta_per_100bp >= 0 ? '#e53935' : '#2e7d32') },
    text: B.map(b => b.beta_per_100bp.toFixed(1)), textposition: 'outside',
    hovertemplate: '%{y}: 每 100bp 对应 %{x:.1f}%<extra></extra>'
  }], Object.assign({}, LAYOUT_BASE, {
    showlegend: false, margin: { l: 70, r: 40, t: 34, b: 40 },
    title: { text: '全样本 Beta（每 100bp 收益率上行对应的行业收益率 %）', font: { size: 12 } },
    xaxis: { gridcolor: GRID, title: '%' }, yaxis: { gridcolor: GRID }
  }), CFG);

  const R = P.betaRolling;
  if (!R) return;
  const colors = { BANK: '#1565c0', REALESTATE: '#ef6c00', TECH: '#2e7d32', CONSUMER: '#6d4c41' };
  const cn = { BANK: '银行', REALESTATE: '房地产', TECH: '信息技术', CONSUMER: '消费' };
  const traces = Object.keys(colors).map(k => ({
    x: R.dates, y: R[k], name: cn[k], mode: 'lines', line: { width: 1.3, color: colors[k] },
    hovertemplate: cn[k] + ' %{y:.3f}<extra></extra>'
  }));
  Plotly.newPlot('chart_beta_roll', traces, Object.assign({}, LAYOUT_BASE, {
    margin: { l: 50, r: 20, t: 34, b: 60 },
    title: { text: '60 日滚动 Beta（%/bp）', font: { size: 12 } },
    yaxis: { gridcolor: GRID, zeroline: true, zerolinecolor: '#999' },
    legend: { orientation: 'h', y: -0.2, x: 0, font: { size: 11 } }
  }), CFG);
})();
"""
    return html, js


def main():
    payload = build_payload()
    k = payload["kpi"]
    html = HTML_TEMPLATE
    for key, val in fmt_kpi(k).items():
        html = html.replace(key, val)
    html = html.replace("__UPDATED__", k["date"]).replace("__NDAYS__", str(k["n"])).replace("__START__", k["start"])
    html = html.replace("__KPI_DATE__", k["date"])
    html = html.replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    beta_html, beta_js = beta_section(payload)
    html = html.replace("__BETA_SECTION__", beta_html)
    html = html.replace("__BETA_JS__", beta_js)
    event_html, event_js = event_section(payload)
    html = html.replace("__EVENT_SECTION__", event_html)
    ce_html, ce_js = credit_event_section(payload)
    html = html.replace("__CREDIT_EVENT_SECTION__", ce_html)
    html = html.replace("__CREDIT_EVENT_JS__", ce_js)
    html = html.replace("__EVENT_JS__", event_js)
    out = os.path.join(ROOT, "index.html")
    open(out, "w", encoding="utf-8").write(html)
    print(f"[dashboard] written {out} ({len(html)} chars), dates={len(payload['dates'])}, events={len(payload['events'])}")


if __name__ == "__main__":
    main()
