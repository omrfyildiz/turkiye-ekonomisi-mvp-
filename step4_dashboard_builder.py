"""
Türkiye Ekonomisi Asistanı — MVP Adım 4: Etkileşimli Karar Destek Dashboard Üreticisi
=====================================================================================
- Adım 1 (48 aylık canlı EVDS 3 + B2B kimya verisi), Adım 2 (ekonometrik katsayılar
  ve stres testleri) ve Adım 3 (karar ajanı teşhisleri ve 30-60-90 günlük aksiyonlar)
  çıktılarını okur.
- Harici CDN veya sunucu gerektirmeden tarayıcıda doğrudan açılabilen tek dosya
  etkileşimli HTML/JS dashboard (dashboard/index.html) oluşturur.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
DATA_PROCESSED_DIR = BASE_DIR / "data" / "processed"
DASHBOARD_DIR = BASE_DIR / "dashboard"


def build_dashboard() -> Path:
    master_csv = DATA_PROCESSED_DIR / "b2b_kimya_master_48m.csv"
    stress_json = DATA_PROCESSED_DIR / "econometric_stress_results.json"
    agent_json = DATA_PROCESSED_DIR / "decision_agent_report.json"
    summary_json = DATA_PROCESSED_DIR / "pipeline_summary.json"

    df = pd.read_csv(master_csv)
    stress_data = json.loads(stress_json.read_text(encoding="utf-8"))
    agent_data = json.loads(agent_json.read_text(encoding="utf-8"))
    summary_data = json.loads(summary_json.read_text(encoding="utf-8"))

    # Son 3 aylık baz parametreleri (canlı JS simülatörü için)
    recent = df.tail(3)
    base_params = {
        "base_rev": round(float(recent["revenue_try"].mean() / 1e6), 4),
        "base_cogs": round(float(recent["cogs_try"].mean() / 1e6), 4),
        "base_opex": round(float(recent["opex_try"].mean() / 1e6), 4),
        "base_gm_pct": round(float(recent["gross_margin_pct"].mean()), 2),
        "base_dso": round(float(recent["dso_days"].mean()), 1),
        "base_dio": round(float(recent["dio_days"].mean()), 1),
        "base_dpo": round(float(recent["dpo_days"].mean()), 1),
        "base_loan_rate": round(float(recent["commercial_loan_rate"].mean()), 2),
        "base_vol": round(float(recent["sales_volume_ton"].mean()), 1),
        "dso_rate_coef": float(stress_data["econometric_models"]["dso_model"]["coefficients"].get("commercial_loan_rate_lag1", 0.75)),
        "dso_tufe_coef": float(stress_data["econometric_models"]["dso_model"]["coefficients"].get("tufe_mom_pct", 0.0)),
        "dso_fx_coef": float(stress_data["econometric_models"]["dso_model"]["coefficients"].get("fx_basket_mom_pct", 0.0)),
        "vol_rate_coef": float(stress_data["econometric_models"]["sales_volume_model"]["coefficients"].get("commercial_loan_rate_lag1", 0.0)),
    }

    series_records = df[[
        "date", "usd_try", "eur_try", "policy_rate", "commercial_loan_rate",
        "gross_margin_pct", "ebitda_margin_pct", "dso_days", "revenue_try"
    ]].copy()
    series_records["revenue_mn_try"] = (series_records["revenue_try"] / 1e6).round(2)
    series_records = series_records.drop(columns=["revenue_try"])

    embedded_payload = {
        "summary": summary_data,
        "base_params": base_params,
        "stress": stress_data,
        "agent": agent_data,
        "timeseries": series_records.to_dict(orient="records"),
    }
    data_json_str = json.dumps(embedded_payload, ensure_ascii=False)

    html = f"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Türkiye Ekonomisi Asistanı — B2B Kimya Stres Testi & Karar Destek MVP</title>
  <style>
    :root {{
      --bg: #0b1120;
      --surface: #111827;
      --surface-2: #1e293b;
      --border: #334155;
      --text: #f8fafc;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --green: #34d399;
      --amber: #fbbf24;
      --red: #f87171;
      --purple: #a78bfa;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
      padding: 24px;
    }}
    .container {{ max-width: 1320px; margin: 0 auto; }}
    header {{
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
      gap: 16px; margin-bottom: 24px; padding-bottom: 16px; border-bottom: 1px solid var(--border);
    }}
    header h1 {{ font-size: 1.55rem; font-weight: 700; letter-spacing: -0.02em; }}
    header p {{ color: var(--muted); font-size: 0.92rem; margin-top: 4px; }}
    .badge {{
      display: inline-flex; align-items: center; gap: 8px;
      background: rgba(52, 211, 153, 0.14); color: var(--green);
      border: 1px solid rgba(52, 211, 153, 0.35);
      padding: 6px 12px; border-radius: 999px; font-size: 0.82rem; font-weight: 600;
    }}
    .kpi-grid {{
      display: grid; grid-template-columns: repeat(auto-fit, minmax(195px, 1fr));
      gap: 14px; margin-bottom: 24px;
    }}
    .kpi-card {{
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 12px; padding: 16px;
    }}
    .kpi-label {{ font-size: 0.78rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }}
    .kpi-value {{ font-size: 1.55rem; font-weight: 700; margin-top: 6px; }}
    .kpi-delta {{ font-size: 0.82rem; margin-top: 4px; color: var(--muted); }}
    .pos {{ color: var(--green); }}
    .neg {{ color: var(--red); }}
    .warn {{ color: var(--amber); }}
    .grid-2 {{
      display: grid; grid-template-columns: 1.05fr 1.35fr; gap: 20px; margin-bottom: 24px;
    }}
    @media (max-width: 980px) {{ .grid-2 {{ grid-template-columns: 1fr; }} }}
    .card {{
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 14px; padding: 20px; margin-bottom: 20px;
    }}
    .card h2 {{ font-size: 1.08rem; font-weight: 650; margin-bottom: 14px; display: flex; justify-content: space-between; align-items: center; }}
    .preset-row {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 18px; }}
    .preset-btn {{
      background: var(--surface-2); color: var(--text); border: 1px solid var(--border);
      padding: 7px 12px; border-radius: 8px; cursor: pointer; font-size: 0.82rem; font-weight: 600;
      transition: all 0.15s ease;
    }}
    .preset-btn:hover, .preset-btn.active {{
      background: rgba(56, 189, 248, 0.18); border-color: var(--accent); color: var(--accent);
    }}
    .slider-group {{ margin-bottom: 14px; }}
    .slider-header {{ display: flex; justify-content: space-between; font-size: 0.86rem; margin-bottom: 6px; }}
    .slider-header span:last-child {{ font-weight: 700; color: var(--accent); }}
    input[type="range"] {{ width: 100%; accent-color: var(--accent); cursor: pointer; }}
    .divider {{ border-top: 1px solid var(--border); margin: 16px 0; }}
    .sim-table {{ width: 100%; border-collapse: collapse; font-size: 0.88rem; }}
    .sim-table th, .sim-table td {{
      padding: 10px 10px; border-bottom: 1px solid rgba(51, 65, 85, 0.65); text-align: left;
    }}
    .sim-table th {{ color: var(--muted); font-weight: 600; font-size: 0.78rem; text-transform: uppercase; }}
    .sim-table td.num, .sim-table th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
    .pill {{
      display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 0.74rem; font-weight: 700;
    }}
    .pill-KRİTİK {{ background: rgba(248, 113, 113, 0.18); color: var(--red); border: 1px solid rgba(248, 113, 113, 0.4); }}
    .pill-YÜKSEK {{ background: rgba(251, 191, 36, 0.18); color: var(--amber); border: 1px solid rgba(251, 191, 36, 0.4); }}
    .pill-ORTA {{ background: rgba(56, 189, 248, 0.16); color: var(--accent); border: 1px solid rgba(56, 189, 248, 0.4); }}
    .pill-DÜŞÜK {{ background: rgba(52, 211, 153, 0.16); color: var(--green); border: 1px solid rgba(52, 211, 153, 0.4); }}
    .chart-wrap {{ width: 100%; overflow-x: auto; }}
    svg text {{ font-family: inherit; }}
    .summary-box {{
      background: rgba(56, 189, 248, 0.08); border-left: 3px solid var(--accent);
      padding: 14px 16px; border-radius: 8px; font-size: 0.92rem; margin-bottom: 18px; color: #e2e8f0;
    }}
    .legend {{ display: flex; flex-wrap: wrap; gap: 16px; font-size: 0.8rem; color: var(--muted); margin-top: 8px; }}
    .legend-dot {{ display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 6px; }}
  </style>
</head>
<body>
<div class="container">
  <header>
    <div>
      <h1>Türkiye Ekonomisi Asistanı — B2B Kimya Karar Destek MVP</h1>
      <p id="subtitle">Canlı TCMB EVDS 3 Makro Verileri · Ekonometrik Duyarlılık Motoru · Yönetici Aksiyon Ajanı</p>
    </div>
    <div class="badge" id="dataModeBadge">● EVDS 3 Canlı Veri</div>
  </header>

  <div class="kpi-grid" id="kpiGrid"></div>

  <div class="grid-2">
    <div class="card">
      <h2>
        <span>Canlı Stres Testi & Aksiyon Simülatörü</span>
        <span id="liveSeverityBadge" class="pill pill-ORTA">ORTA</span>
      </h2>
      <div class="preset-row">
        <button class="preset-btn active" onclick="applyPreset(0, 0, 0, 55, 0, this)">Baz Senaryo</button>
        <button class="preset-btn" onclick="applyPreset(20, 0, 5.5, 55, 0, this)">A: Kur Şoku (+%20)</button>
        <button class="preset-btn" onclick="applyPreset(0, 10, 0, 55, 0, this)">B: Faiz (+10 puan)</button>
        <button class="preset-btn" onclick="applyPreset(20, 10, 6.5, 55, 0, this)">C: Kombine Stres</button>
        <button class="preset-btn" onclick="applyPreset(20, 10, 6.5, 75, -15, this)">C + Aksiyon Paketi</button>
      </div>

      <div class="slider-group">
        <div class="slider-header"><span>Sepet Kur Şoku (USD/EUR)</span><span id="valFx">+0%</span></div>
        <input id="slFx" type="range" min="-10" max="40" step="1" value="0" oninput="recalculate()" />
      </div>
      <div class="slider-group">
        <div class="slider-header"><span>Ticari Kredi Faiz Şoku</span><span id="valRate">+0 puan</span></div>
        <input id="slRate" type="range" min="-10" max="20" step="1" value="0" oninput="recalculate()" />
      </div>
      <div class="slider-group">
        <div class="slider-header"><span>Yİ-ÜFE / Maliyet Şoku</span><span id="valPpi">+0.0%</span></div>
        <input id="slPpi" type="range" min="0" max="15" step="0.5" value="0" oninput="recalculate()" />
      </div>

      <div class="divider"></div>
      <div style="font-size:0.8rem;color:var(--green);font-weight:700;margin-bottom:10px;text-transform:uppercase;">Yönetici Karşı Aksiyon Kaldıraçları</div>

      <div class="slider-group">
        <div class="slider-header"><span>B2B Sözleşme Kur Geçişkenliği (Baz: %55)</span><span id="valPass">%55</span></div>
        <input id="slPass" type="range" min="55" max="85" step="5" value="55" oninput="recalculate()" />
      </div>
      <div class="slider-group">
        <div class="slider-header"><span>DSO Vade İyileştirme Hedefi (DBS / İskonto)</span><span id="valDsoCut">0 gün</span></div>
        <input id="slDsoCut" type="range" min="-25" max="0" step="1" value="0" oninput="recalculate()" />
      </div>
    </div>

    <div class="card">
      <h2><span>Aylık P&amp;L ve Nakit Akışı Simülasyon Çıktısı (Milyon TL)</span></h2>
      <table class="sim-table">
        <thead>
          <tr>
            <th>Metrik</th>
            <th class="num">Baz Senaryo</th>
            <th class="num">Simülasyon</th>
            <th class="num">Fark</th>
          </tr>
        </thead>
        <tbody id="simTableBody"></tbody>
      </table>
      <div class="chart-wrap" style="margin-top:16px;">
        <svg id="barChart" width="100%" height="190" viewBox="0 0 640 190"></svg>
      </div>
    </div>
  </div>

  <div class="card">
    <h2><span>48 Aylık Canlı EVDS 3 Makro &amp; B2B Kimya Trendi (2023–2026)</span></h2>
    <div class="chart-wrap">
      <svg id="trendChart" width="100%" height="260" viewBox="0 0 1200 260"></svg>
    </div>
    <div class="legend">
      <span><span class="legend-dot" style="background:#38bdf8"></span>USD/TRY Kuru</span>
      <span><span class="legend-dot" style="background:#fbbf24"></span>Ticari Kredi Faizi (%)</span>
      <span><span class="legend-dot" style="background:#34d399"></span>Brüt Kâr Marjı (%)</span>
      <span><span class="legend-dot" style="background:#a78bfa"></span>Tahsilat Vadesi — DSO (Gün)</span>
    </div>
  </div>

  <div class="card">
    <h2><span>Adım 3 Karar Ajanı — Yönetici Özeti &amp; 30-60-90 Gün Aksiyon Planı</span></h2>
    <div class="summary-box" id="agentSummaryBox"></div>
    <table class="sim-table">
      <thead>
        <tr>
          <th>Dönem</th>
          <th>Öncelik</th>
          <th>Sorumlu</th>
          <th>Aksiyon</th>
          <th>Beklenen Nicel Etki</th>
        </tr>
      </thead>
      <tbody id="actionPlanBody"></tbody>
    </table>
  </div>
</div>

<script>
const DATA = {data_json_str};

const fmt = (n, d=2) => Number(n).toLocaleString('tr-TR', {{ minimumFractionDigits: d, maximumFractionDigits: d }});
const fmtSigned = (n, d=2, suffix='') => `${{n >= 0 ? '+' : ''}}${{fmt(n, d)}}${{suffix}}`;

function initHeaderAndAgent() {{
  const s = DATA.summary;
  const srcLabel = s.company_data_source ? ` · Şirket Verisi: ${{s.company_data_source}}` : '';
  document.getElementById('dataModeBadge').textContent =
    s.data_mode === 'evds3_live' ? '● TCMB EVDS 3 Canlı Veri' : '● Offline Sentetik Mod';
  document.getElementById('subtitle').textContent =
    `${{s.date_range.start}} – ${{s.date_range.end}} (${{s.rows}} ay)${{srcLabel}} · ${{s.note}}`;

  const commentary = DATA.agent.cfo_commentary || DATA.agent.executive_summary;
  const modeTag = DATA.agent.cfo_commentary_mode ? ` [${{DATA.agent.cfo_commentary_mode}}]` : '';
  document.getElementById('agentSummaryBox').innerHTML =
    `<div style="font-size:0.76rem;color:var(--accent);font-weight:700;margin-bottom:6px;text-transform:uppercase;">CFO Doğal Dil Değerlendirmesi${{modeTag}}</div><div>${{commentary}}</div>`;

  const tbody = document.getElementById('actionPlanBody');
  tbody.innerHTML = DATA.agent.action_plan_30_60_90.map(a => `
    <tr>
      <td style="white-space:nowrap;font-weight:600;">${{a.horizon}}</td>
      <td><span class="pill ${{a.priority === 'P1' ? 'pill-KRİTİK' : 'pill-ORTA'}}">${{a.priority}}</span></td>
      <td style="white-space:nowrap;">${{a.owner}}</td>
      <td>${{a.action}}</td>
      <td class="pos" style="font-weight:600;">${{a.expected_impact}}</td>
    </tr>
  `).join('');
}}

function computeScenario(fxPct, ratePp, ppiPct, passPct, dsoCutDays) {{
  const b = DATA.base_params;
  const cpiPct = ppiPct * 0.75;
  const deltaVol = b.vol_rate_coef * ratePp;
  const simVol = Math.max(b.base_vol + deltaVol, b.base_vol * 0.70);
  const volRatio = simVol / b.base_vol;

  const unitCogsMult = 1.0 + 0.72 * (fxPct / 100.0) + 0.28 * (ppiPct / 100.0);
  const unitPriceMult = 1.0 + (passPct / 100.0) * (fxPct / 100.0) + 0.15 * (ppiPct / 100.0);

  const rev = b.base_rev * volRatio * unitPriceMult;
  const cogs = b.base_cogs * volRatio * unitCogsMult;
  const gp = rev - cogs;
  const gmPct = (gp / rev) * 100.0;
  const opex = b.base_opex * (1.0 + 0.65 * (cpiPct / 100.0) + 0.35 * (ppiPct / 100.0));
  const ebitda = gp - opex;

  const deltaDso = b.dso_rate_coef * ratePp + b.dso_tufe_coef * cpiPct + b.dso_fx_coef * fxPct + dsoCutDays;
  const dso = Math.min(Math.max(b.base_dso + deltaDso, 55.0), 145.0);
  const dio = b.base_dio + 0.12 * Math.max(fxPct, 0);
  const dpo = Math.max(b.base_dpo - 0.10 * Math.max(ratePp, 0), 35.0);
  const ccc = dso + dio - dpo;

  const nwc = (rev / 30.0) * dso + (cogs / 30.0) * dio - (cogs / 30.0) * dpo;
  const baseNwc = (b.base_rev / 30.0) * b.base_dso + (b.base_cogs / 30.0) * b.base_dio - (b.base_cogs / 30.0) * b.base_dpo;

  const loanRate = Math.max(b.base_loan_rate + ratePp, 10.0);
  const finCost = nwc * 0.55 * ((loanRate / 100.0) / 12.0);
  const ebt = ebitda - finCost;
  const nwcShock = (nwc - baseNwc) / 3.0;
  const ocf = ebitda - finCost - nwcShock;

  return {{ rev, cogs, gp, gmPct, ebitda, dso, ccc, nwc, finCost, ebt, ocf }};
}}

const BASE_SIM = computeScenario(0, 0, 0, 55, 0);

function applyPreset(fx, rate, ppi, pass, dsoCut, btn) {{
  document.getElementById('slFx').value = fx;
  document.getElementById('slRate').value = rate;
  document.getElementById('slPpi').value = ppi;
  document.getElementById('slPass').value = pass;
  document.getElementById('slDsoCut').value = dsoCut;
  document.querySelectorAll('.preset-btn').forEach(el => el.classList.remove('active'));
  if (btn) btn.classList.add('active');
  recalculate();
}}

function recalculate() {{
  const fx = Number(document.getElementById('slFx').value);
  const rate = Number(document.getElementById('slRate').value);
  const ppi = Number(document.getElementById('slPpi').value);
  const pass = Number(document.getElementById('slPass').value);
  const dsoCut = Number(document.getElementById('slDsoCut').value);

  document.getElementById('valFx').textContent = `${{fx >= 0 ? '+' : ''}}${{fx}}%`;
  document.getElementById('valRate').textContent = `${{rate >= 0 ? '+' : ''}}${{rate}} puan`;
  document.getElementById('valPpi').textContent = `+${{ppi.toFixed(1)}}%`;
  document.getElementById('valPass').textContent = `%${{pass}}`;
  document.getElementById('valDsoCut').textContent = `${{dsoCut}} gün`;

  const sim = computeScenario(fx, rate, ppi, pass, dsoCut);
  const latest = DATA.summary.latest_month_snapshot;

  // Risk rozeti
  let sev = 'DÜŞÜK';
  if (sim.ocf <= -45) sev = 'KRİTİK';
  else if (sim.ocf <= -20) sev = 'YÜKSEK';
  else if (sim.ocf < 0 || sim.finCost > sim.ebitda) sev = 'ORTA';
  const badge = document.getElementById('liveSeverityBadge');
  badge.className = `pill pill-${{sev}}`;
  badge.textContent = sev;

  // Üst KPI şeridi
  const kpis = [
    {{ label: 'Güncel USD / TRY', value: fmt(latest.usd_try, 2) + ' ₺', delta: 'EUR/TRY: ' + fmt(latest.eur_try, 2) + ' ₺', cls: '' }},
    {{ label: 'Simüle Brüt Marj', value: '%' + fmt(sim.gmPct, 1), delta: fmtSigned(sim.gmPct - BASE_SIM.gmPct, 1, ' puan'), cls: sim.gmPct >= BASE_SIM.gmPct ? 'pos' : 'neg' }},
    {{ label: 'Simüle Aylık FAVÖK', value: fmt(sim.ebitda, 2) + ' M₺', delta: fmtSigned(sim.ebitda - BASE_SIM.ebitda, 2, ' M₺'), cls: sim.ebitda >= BASE_SIM.ebitda ? 'pos' : 'neg' }},
    {{ label: 'Simüle DSO Vadesi', value: fmt(sim.dso, 1) + ' gün', delta: fmtSigned(sim.dso - BASE_SIM.dso, 1, ' gün'), cls: sim.dso <= BASE_SIM.dso ? 'pos' : 'neg' }},
    {{ label: 'Aylık Fin. Maliyeti', value: fmt(sim.finCost, 2) + ' M₺', delta: fmtSigned(sim.finCost - BASE_SIM.finCost, 2, ' M₺'), cls: sim.finCost <= BASE_SIM.finCost ? 'pos' : 'neg' }},
    {{ label: 'İşletme Nakit Akışı', value: fmt(sim.ocf, 2) + ' M₺', delta: fmtSigned(sim.ocf - BASE_SIM.ocf, 2, ' M₺'), cls: sim.ocf >= 0 ? 'pos' : 'neg' }},
  ];
  document.getElementById('kpiGrid').innerHTML = kpis.map(k => `
    <div class="kpi-card">
      <div class="kpi-label">${{k.label}}</div>
      <div class="kpi-value ${{k.cls}}">${{k.value}}</div>
      <div class="kpi-delta">${{k.delta}}</div>
    </div>
  `).join('');

  // Karşılaştırma tablosu
  const rows = [
    ['Aylık Ciro (M TL)', BASE_SIM.rev, sim.rev, true],
    ['Brüt Kâr Marjı (%)', BASE_SIM.gmPct, sim.gmPct, true],
    ['Aylık FAVÖK (M TL)', BASE_SIM.ebitda, sim.ebitda, true],
    ['Tahsilat Vadesi — DSO (Gün)', BASE_SIM.dso, sim.dso, false],
    ['Net İşletme Sermayesi (M TL)', BASE_SIM.nwc, sim.nwc, false],
    ['Aylık Finansman Maliyeti (M TL)', BASE_SIM.finCost, sim.finCost, false],
    ['İşletme Nakit Akışı (M TL)', BASE_SIM.ocf, sim.ocf, true],
  ];
  document.getElementById('simTableBody').innerHTML = rows.map(([label, bVal, sVal, higherBetter]) => {{
    const diff = sVal - bVal;
    const good = higherBetter ? diff >= -0.01 : diff <= 0.01;
    const cls = Math.abs(diff) < 0.01 ? '' : (good ? 'pos' : 'neg');
    return `
      <tr>
        <td>${{label}}</td>
        <td class="num">${{fmt(bVal, 2)}}</td>
        <td class="num" style="font-weight:700;">${{fmt(sVal, 2)}}</td>
        <td class="num ${{cls}}" style="font-weight:700;">${{fmtSigned(diff, 2)}}</td>
      </tr>
    `;
  }}).join('');

  renderBarChart(sim);
}}

function renderBarChart(sim) {{
  const svg = document.getElementById('barChart');
  const metrics = [
    {{ name: 'FAVÖK', base: BASE_SIM.ebitda, sim: sim.ebitda }},
    {{ name: 'Finansman Mal.', base: -BASE_SIM.finCost, sim: -sim.finCost }},
    {{ name: 'Nakit Akışı', base: BASE_SIM.ocf, sim: sim.ocf }},
  ];
  const allVals = metrics.flatMap(m => [m.base, m.sim, 0]);
  const minV = Math.min(...allVals, -20);
  const maxV = Math.max(...allVals, 20);
  const padT = 22, padB = 30, h = 190 - padT - padB;
  const yScale = v => padT + ((maxV - v) / (maxV - minV)) * h;
  const y0 = yScale(0);

  let html = `<line x1="30" y1="${{y0}}" x2="620" y2="${{y0}}" stroke="#475569" stroke-dasharray="4,4" />`;
  metrics.forEach((m, i) => {{
    const gx = 95 + i * 190;
    const bY = Math.min(yScale(m.base), y0), bH = Math.abs(yScale(m.base) - y0);
    const sY = Math.min(yScale(m.sim), y0), sH = Math.abs(yScale(m.sim) - y0);
    const sColor = m.sim >= 0 ? '#34d399' : '#f87171';
    html += `
      <rect x="${{gx}}" y="${{bY}}" width="36" height="${{Math.max(bH, 2)}}" rx="4" fill="#475569" />
      <rect x="${{gx + 44}}" y="${{sY}}" width="36" height="${{Math.max(sH, 2)}}" rx="4" fill="${{sColor}}" />
      <text x="${{gx + 18}}" y="${{m.base >= 0 ? bY - 5 : bY + bH + 12}}" text-anchor="middle" fill="#94a3b8" font-size="10">${{fmt(m.base, 1)}}</text>
      <text x="${{gx + 62}}" y="${{m.sim >= 0 ? sY - 5 : sY + sH + 12}}" text-anchor="middle" fill="#f8fafc" font-size="11" font-weight="700">${{fmt(m.sim, 1)}}</text>
      <text x="${{gx + 40}}" y="180" text-anchor="middle" fill="#cbd5e1" font-size="11" font-weight="600">${{m.name}}</text>
    `;
  }});
  svg.innerHTML = html;
}}

function renderTrendChart() {{
  const svg = document.getElementById('trendChart');
  const ts = DATA.timeseries;
  const W = 1200, H = 260, padL = 45, padR = 45, padT = 20, padB = 34;
  const plotW = W - padL - padR, plotH = H - padT - padB;
  const xOf = i => padL + (i / Math.max(ts.length - 1, 1)) * plotW;

  const makePath = (key, color, minV, maxV) => {{
    const pts = ts.map((r, i) => {{
      const y = padT + ((maxV - r[key]) / (maxV - minV)) * plotH;
      return `${{xOf(i).toFixed(1)}},${{y.toFixed(1)}}`;
    }}).join(' ');
    return `<polyline fill="none" stroke="${{color}}" stroke-width="2.4" points="${{pts}}" />`;
  }};

  const usdMax = Math.max(...ts.map(r => r.usd_try)) * 1.08;
  const rateMax = Math.max(...ts.map(r => r.commercial_loan_rate)) * 1.1;
  const dsoMax = Math.max(...ts.map(r => r.dso_days)) * 1.08;

  let html = '';
  for (let g = 0; g <= 4; g++) {{
    const y = padT + (g / 4) * plotH;
    html += `<line x1="${{padL}}" y1="${{y}}" x2="${{W - padR}}" y2="${{y}}" stroke="#1e293b" />`;
  }}
  ts.forEach((r, i) => {{
    if (i % 6 === 0 || i === ts.length - 1) {{
      html += `<text x="${{xOf(i)}}" y="${{H - 10}}" text-anchor="middle" fill="#94a3b8" font-size="11">${{r.date.slice(0, 7)}}</text>`;
    }}
  }});

  html += makePath('usd_try', '#38bdf8', 15, usdMax);
  html += makePath('commercial_loan_rate', '#fbbf24', 10, rateMax);
  html += makePath('gross_margin_pct', '#34d399', 15, 32);
  html += makePath('dso_days', '#a78bfa', 55, dsoMax);
  svg.innerHTML = html;
}}

initHeaderAndAgent();
renderTrendChart();
recalculate();
</script>
</body>
</html>
"""

    DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)
    out_file = DASHBOARD_DIR / "index.html"
    out_file.write_text(html, encoding="utf-8")
    return out_file


if __name__ == "__main__":
    path = build_dashboard()
    print("=== Türkiye Ekonomisi Asistanı | Adım 4 Dashboard Oluşturuldu ===")
    print(f"Dashboard : {path}")
