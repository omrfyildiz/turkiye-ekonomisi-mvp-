"""
Türkiye Ekonomisi Asistanı — MVP Adım 4: Etkileşimli Karar Destek Dashboard Üreticisi
=====================================================================================
- Adım 1 (48 aylık canlı EVDS 3 + ERP/B2B kimya verisi), Adım 2 (ekonometrik katsayılar
  ve stres testleri) ve Adım 3 (karar ajanı teşhisleri, canlı Gemini CFO yorumu ve
  30-60-90 günlük aksiyonlar) çıktılarını okur.
- Harici CDN veya sunucu gerektirmeden tarayıcıda doğrudan açılabilen, etkileşimli
  tooltip, seri filtreleme, aksiyon kazanım özeti ve PDF yazdırma destekli tek dosya
  HTML/JS dashboard (dashboard/index.html) oluşturur.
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

    recent = df.tail(3)
    dso_model_meta = stress_data["econometric_models"]["dso_model"]
    dso_sig = dso_model_meta.get("significant_coefficients", dso_model_meta["coefficients"])
    vol_model_meta = stress_data["econometric_models"]["sales_volume_model"]
    vol_sig = vol_model_meta.get("significant_coefficients", vol_model_meta["coefficients"])
    base_rev_mn = round(float(recent["revenue_try"].mean() / 1e6), 4)
    base_da_mn = round((base_rev_mn * 0.02) * 2) / 2
    base_da_tr = f"{base_da_mn:.1f}".replace(".", ",")

    base_params = {
        "base_rev": base_rev_mn,
        "base_cogs": round(float(recent["cogs_try"].mean() / 1e6), 4),
        "base_opex": round(float(recent["opex_try"].mean() / 1e6), 4),
        "base_da": base_da_mn,
        "base_gm_pct": round(float(recent["gross_margin_pct"].mean()), 2),
        "base_dso": round(float(recent["dso_days"].mean()), 1),
        "base_dio": round(float(recent["dio_days"].mean()), 1),
        "base_dpo": round(float(recent["dpo_days"].mean()), 1),
        "base_loan_rate": round(float(recent["commercial_loan_rate"].mean()), 2),
        "base_vol": round(float(recent["sales_volume_ton"].mean()), 1),
        "dso_rate_coef": float(dso_sig.get("commercial_loan_rate_lag1", 0.75)),
        "dso_tufe_coef": float(dso_sig.get("tufe_mom_pct", 0.0)),
        "dso_fx_coef": float(dso_sig.get("fx_basket_mom_pct", 0.0)),
        "vol_rate_coef": float(vol_sig.get("commercial_loan_rate_lag1", 0.0)),
    }

    wanted_cols = [
        "date", "usd_try", "eur_try", "policy_rate", "commercial_loan_rate",
        "commercial_loan_rate_lag1", "fx_basket_mom_pct", "tufe_mom_pct",
        "tufe_yoy_pct", "yi_ufe_mom_pct", "yi_ufe_yoy_pct",
        "yi_ufe_c10_mom_pct", "yi_ufe_c10_yoy_pct", "sue_c10_index",
        "yi_ufe_c13_mom_pct", "yi_ufe_c13_yoy_pct", "sue_c13_index",
        "yi_ufe_chem_mom_pct", "yi_ufe_chem_yoy_pct", "sue_chem_index",
        "yi_ufe_c24_mom_pct", "yi_ufe_c24_yoy_pct", "sue_c24_index",
        "yi_ufe_c28_mom_pct", "yi_ufe_c28_yoy_pct", "sue_c28_index",
        "yi_ufe_c29_mom_pct", "yi_ufe_c29_yoy_pct", "sue_c29_index",
        "kko_rate", "rkge_index", "sue_total_index",
        "gross_margin_pct", "ebitda_margin_pct", "dso_days", "revenue_try"
    ]
    avail_cols = [c for c in wanted_cols if c in df.columns]
    series_records = df[avail_cols].copy()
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
  <title>MakroView — B2B Kimya Finans &amp; Satış Karar Terminali</title>
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 40 40' fill='none'%3E%3Cdefs%3E%3ClinearGradient id='g' x1='6' y1='34' x2='34' y2='6' gradientUnits='userSpaceOnUse'%3E%3Cstop offset='0%25' stop-color='%232962ff'/%3E%3Cstop offset='100%25' stop-color='%23089981'/%3E%3C/linearGradient%3E%3C/defs%3E%3Crect width='40' height='40' rx='10' fill='%23131722'/%3E%3Cpath d='M20 5.5L32.5 12.75V27.25L20 34.5L7.5 27.25V12.75L20 5.5Z' stroke='url(%23g)' stroke-width='2.4' stroke-linejoin='round'/%3E%3Cpath d='M11.5 24.5L17.2 18.8L21.3 22.3L28.5 14.5' stroke='url(%23g)' stroke-width='2.8' stroke-linecap='round' stroke-linejoin='round'/%3E%3Cpath d='M24 14.5H28.5V19' stroke='%23ffffff' stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E" />
  <script src="https://cdn.sheetjs.com/xlsx-0.20.3/package/dist/xlsx.full.min.js" defer></script>
  <style>
    :root {{
      --bg: #0f131a;
      --surface: #131722;
      --surface-2: #1e222d;
      --surface-hover: #2a2e39;
      --border: #2a2e39;
      --border-strong: #363a45;
      --text: #d1d4dc;
      --text-strong: #f0f3fa;
      --muted: #787b86;
      --accent: #2962ff;
      --accent-soft: #5b9cf6;
      --green: #089981;
      --green-text: #26a69a;
      --amber: #ff9800;
      --red: #f23645;
      --purple: #ab47bc;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html {{ scroll-behavior: smooth; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Trebuchet MS", Roboto, Inter, "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.48;
      padding: 0;
      -webkit-font-smoothing: antialiased;
    }}
    .tv-ticker-bar {{
      position: sticky; top: 0; z-index: 40;
      background: var(--surface); border-bottom: 1px solid var(--border);
      width: 100%; overflow: hidden;
    }}
    .tv-ticker-inner {{
      max-width: 1380px; margin: 0 auto; padding: 7px 20px;
      display: flex; align-items: center; gap: 14px; white-space: nowrap; font-size: 0.77rem;
    }}
    .tv-live-pill {{
      display: inline-flex; align-items: center; gap: 6px; flex-shrink: 0;
      color: var(--green-text); font-weight: 700; letter-spacing: 0.05em;
      font-size: 0.7rem; text-transform: uppercase;
      padding: 2px 7px; border-radius: 4px;
      background: rgba(8, 153, 129, 0.14); border: 1px solid rgba(8, 153, 129, 0.35);
    }}
    .tv-live-dot {{
      width: 6px; height: 6px; border-radius: 50%; background: var(--green);
      box-shadow: 0 0 6px var(--green);
    }}
    .tv-ticker-viewport {{
      flex: 1; min-width: 0; overflow: hidden; position: relative;
      mask-image: linear-gradient(to right, transparent 0%, #000 22px, #000 calc(100% - 22px), transparent 100%);
      -webkit-mask-image: linear-gradient(to right, transparent 0%, #000 22px, #000 calc(100% - 22px), transparent 100%);
    }}
    .tv-ticker-track {{
      display: inline-flex; align-items: center; width: max-content;
      will-change: transform;
      animation: tvTickerScroll 34s linear infinite;
    }}
    .tv-ticker-viewport:hover .tv-ticker-track {{
      animation-play-state: paused;
    }}
    .tv-ticker-group {{
      display: inline-flex; align-items: center; gap: 18px; padding-right: 18px; flex-shrink: 0;
    }}
    @keyframes tvTickerScroll {{
      0% {{ transform: translate3d(0, 0, 0); }}
      100% {{ transform: translate3d(-50%, 0, 0); }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      .tv-ticker-track {{ animation: none; }}
      .tv-ticker-viewport {{ overflow-x: auto; scrollbar-width: none; mask-image: none; -webkit-mask-image: none; }}
      .tv-ticker-viewport::-webkit-scrollbar {{ display: none; }}
    }}
    .tv-tick {{ display: inline-flex; align-items: baseline; gap: 6px; font-variant-numeric: tabular-nums; }}
    .tv-tick-sym {{ color: var(--muted); font-weight: 700; font-size: 0.71rem; letter-spacing: 0.04em; }}
    .tv-tick-val {{ color: var(--text-strong); font-weight: 700; font-size: 0.8rem; }}
    .tv-tick-chg {{ font-size: 0.72rem; font-weight: 600; }}
    .tv-tick-sep {{ color: var(--border-strong); }}
    .tv-tick-src {{ flex-shrink: 0; color: var(--muted); font-size: 0.74rem; }}
    .tv-tick-src strong {{ color: var(--accent-soft); }}
    .container {{ max-width: 1380px; margin: 0 auto; padding: 16px 20px 32px; }}
    header {{
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
      gap: 14px; margin-bottom: 12px; padding-bottom: 12px; border-bottom: 1px solid var(--border);
    }}
    .brand-row {{ display: flex; align-items: center; gap: 11px; }}
    .brand-mark {{
      width: 40px; height: 40px; border-radius: 10px;
      background: #131722;
      border: 1px solid rgba(41, 98, 255, 0.35);
      display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
      box-shadow: 0 2px 10px rgba(41, 98, 255, 0.22);
      overflow: hidden;
    }}
    .brand-mark svg {{ width: 100%; height: 100%; display: block; }}
    header h1 {{ font-size: 1.32rem; font-weight: 700; letter-spacing: -0.02em; color: var(--text-strong); }}
    header p {{ color: var(--muted); font-size: 0.81rem; margin-top: 2px; }}
    .header-actions {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }}
    .badge {{
      display: inline-flex; align-items: center; gap: 6px;
      background: rgba(8, 153, 129, 0.14); color: var(--green-text);
      border: 1px solid rgba(8, 153, 129, 0.38);
      padding: 5px 10px; border-radius: 4px; font-size: 0.76rem; font-weight: 700;
    }}
    .print-btn {{
      background: var(--surface-2); color: var(--text); border: 1px solid var(--border-strong);
      padding: 6px 11px; border-radius: 6px; font-size: 0.79rem; font-weight: 600; cursor: pointer;
      transition: all 0.12s ease;
    }}
    .print-btn:hover {{ background: var(--surface-hover); border-color: var(--accent); color: var(--text-strong); }}
    .tv-nav {{
      position: sticky; top: 35px; z-index: 30;
      display: flex; align-items: center; gap: 6px; overflow-x: auto; scrollbar-width: none;
      background: rgba(15, 19, 26, 0.94); backdrop-filter: blur(8px);
      padding: 8px 0 10px; margin-bottom: 12px; border-bottom: 1px solid var(--border);
    }}
    .tv-nav::-webkit-scrollbar {{ display: none; }}
    .tv-nav a {{
      text-decoration: none; color: var(--muted); font-size: 0.78rem; font-weight: 600;
      padding: 5px 10px; border-radius: 5px; white-space: nowrap;
      border: 1px solid transparent; transition: all 0.12s ease;
    }}
    .tv-nav a:hover {{ color: var(--text-strong); background: var(--surface-2); border-color: var(--border); }}
    .guide-banner {{
      background: var(--surface); border: 1px solid var(--border); border-left: 3px solid var(--accent);
      border-radius: 6px; padding: 9px 13px; margin-bottom: 14px;
      font-size: 0.82rem; color: var(--text); display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px;
    }}
    .kpi-grid {{
      display: grid; grid-template-columns: repeat(auto-fit, minmax(195px, 1fr));
      gap: 10px; margin-bottom: 16px;
    }}
    .kpi-card {{
      background: var(--surface); border: 1px solid var(--border); border-top: 2px solid var(--border-strong);
      border-radius: 6px; padding: 13px 14px; transition: border-color 0.15s ease, background 0.15s ease;
    }}
    .kpi-card.kpi-pos {{ border-top-color: var(--green); }}
    .kpi-card.kpi-neg {{ border-top-color: var(--red); }}
    .kpi-card.kpi-accent {{ border-top-color: var(--accent); }}
    .kpi-card:hover {{ border-color: var(--border-strong); background: #161b28; }}
    .kpi-label {{ font-size: 0.7rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; font-weight: 700; }}
    .kpi-value {{ font-size: 1.42rem; font-weight: 700; margin-top: 5px; color: var(--text-strong); font-variant-numeric: tabular-nums; letter-spacing: -0.01em; }}
    .kpi-delta {{ font-size: 0.76rem; margin-top: 4px; color: var(--muted); font-variant-numeric: tabular-nums; }}
    .pos {{ color: var(--green-text); }}
    .neg {{ color: var(--red); }}
    .warn {{ color: var(--amber); }}
    .grid-2 {{
      display: grid; grid-template-columns: 1.05fr 1.35fr; gap: 14px; margin-bottom: 14px;
      scroll-margin-top: 96px;
    }}
    @media (max-width: 980px) {{ .grid-2 {{ grid-template-columns: 1fr; }} }}
    .card {{
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 6px; padding: 16px 18px; margin-bottom: 14px;
      scroll-margin-top: 96px;
    }}
    .card h2 {{
      font-size: 0.94rem; font-weight: 700; color: var(--text-strong); letter-spacing: 0.01em;
      margin-bottom: 14px; padding-bottom: 10px; border-bottom: 1px solid var(--border);
      display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap;
    }}
    .preset-row {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 14px; }}
    .preset-btn {{
      background: var(--surface-2); color: var(--text); border: 1px solid var(--border-strong);
      padding: 6px 11px; border-radius: 6px; cursor: pointer; font-size: 0.78rem; font-weight: 600;
      transition: all 0.12s ease;
    }}
    .preset-btn:hover {{ background: var(--surface-hover); color: var(--text-strong); border-color: var(--accent-soft); }}
    .preset-btn.active {{
      background: var(--accent); border-color: var(--accent); color: #ffffff;
    }}
    .slider-group {{ margin-bottom: 13px; }}
    .slider-header {{ display: flex; justify-content: space-between; font-size: 0.83rem; margin-bottom: 4px; color: var(--text); }}
    .slider-header span:last-child {{ font-weight: 700; color: var(--accent-soft); font-variant-numeric: tabular-nums; }}
    .slider-hint {{ font-size: 0.73rem; color: var(--muted); margin-top: 2px; }}
    input[type="range"] {{ width: 100%; accent-color: var(--accent); cursor: pointer; }}
    .divider {{ border-top: 1px solid var(--border); margin: 13px 0; }}
    .action-impact-box {{
      margin-top: 12px; padding: 10px 12px; border-radius: 6px;
      background: rgba(8, 153, 129, 0.12); border: 1px solid rgba(8, 153, 129, 0.35);
      font-size: 0.82rem; color: #b2dfdb; display: none;
    }}
    .sim-table {{ width: 100%; border-collapse: collapse; font-size: 0.84rem; }}
    .sim-table th, .sim-table td {{
      padding: 9px 10px; border-bottom: 1px solid var(--border); text-align: left;
    }}
    .sim-table thead th {{
      background: rgba(30, 34, 45, 0.75); color: var(--muted); font-weight: 700;
      font-size: 0.71rem; text-transform: uppercase; letter-spacing: 0.04em;
    }}
    .sim-table tbody tr:hover {{ background: rgba(41, 98, 255, 0.06); }}
    .sim-table td.num, .sim-table th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
    .pill {{
      display: inline-block; padding: 3px 8px; border-radius: 4px; font-size: 0.71rem; font-weight: 700; letter-spacing: 0.03em;
    }}
    .pill-KRİTİK {{ background: rgba(242, 54, 69, 0.16); color: var(--red); border: 1px solid rgba(242, 54, 69, 0.42); }}
    .pill-YÜKSEK {{ background: rgba(255, 152, 0, 0.16); color: var(--amber); border: 1px solid rgba(255, 152, 0, 0.42); }}
    .pill-ORTA {{ background: rgba(41, 98, 255, 0.18); color: var(--accent-soft); border: 1px solid rgba(41, 98, 255, 0.45); }}
    .pill-DÜŞÜK {{ background: rgba(8, 153, 129, 0.16); color: var(--green-text); border: 1px solid rgba(8, 153, 129, 0.42); }}
    .chart-wrap {{ width: 100%; overflow-x: auto; position: relative; -webkit-overflow-scrolling: touch; }}
    svg text {{ font-family: inherit; }}
    .summary-box {{
      background: var(--surface-2); border: 1px solid var(--border); border-left: 3px solid var(--accent);
      padding: 13px 15px; border-radius: 6px; font-size: 0.88rem; margin-bottom: 16px; color: var(--text);
      white-space: pre-line;
    }}
    .legend {{ display: flex; flex-wrap: wrap; gap: 8px; font-size: 0.78rem; color: var(--muted); margin-top: 10px; }}
    .legend-btn {{
      display: inline-flex; align-items: center; gap: 6px; cursor: pointer;
      background: var(--surface-2); border: 1px solid var(--border-strong); color: var(--text);
      padding: 4px 10px; border-radius: 4px; font-size: 0.76rem; font-weight: 600; transition: opacity 0.15s ease;
    }}
    .legend-btn:hover {{ border-color: var(--accent-soft); }}
    .legend-btn.off {{ opacity: 0.35; text-decoration: line-through; }}
    .legend-dot {{ display: inline-block; width: 8px; height: 8px; border-radius: 2px; }}
    .tooltip {{
      position: absolute; pointer-events: none; display: none;
      background: rgba(19, 23, 34, 0.97); border: 1px solid var(--border-strong);
      border-radius: 6px; padding: 9px 11px; font-size: 0.78rem; color: var(--text);
      box-shadow: 0 8px 24px rgba(0,0,0,0.55); min-width: 195px; z-index: 20;
    }}
    .tooltip-title {{ font-weight: 700; color: var(--text-strong); margin-bottom: 6px; border-bottom: 1px solid var(--border); padding-bottom: 4px; }}
    .tooltip-row {{ display: flex; justify-content: space-between; gap: 12px; margin-top: 3px; font-variant-numeric: tabular-nums; }}
    .deal-grid {{ display: grid; grid-template-columns: 1fr 1.15fr; gap: 18px; align-items: start; }}
    @media (max-width: 980px) {{ .deal-grid {{ grid-template-columns: 1fr; }} }}
    .deal-kpi-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; margin-bottom: 12px; }}
    .deal-kpi {{ background: var(--surface-2); border: 1px solid var(--border); border-radius: 6px; padding: 12px 13px; }}
    .deal-kpi .kpi-label {{ font-size: 0.69rem; }}
    .deal-kpi .kpi-value {{ font-size: 1.24rem; margin-top: 4px; }}
    .verdict-box {{ padding: 12px 14px; border-radius: 6px; font-size: 0.84rem; line-height: 1.5; border: 1px solid var(--border); }}
    .verdict-ok {{ background: rgba(8, 153, 129, 0.12); border-color: rgba(8, 153, 129, 0.4); color: #b2dfdb; }}
    .verdict-warn {{ background: rgba(255, 152, 0, 0.12); border-color: rgba(255, 152, 0, 0.4); color: #ffe0b2; }}
    .verdict-bad {{ background: rgba(242, 54, 69, 0.12); border-color: rgba(242, 54, 69, 0.4); color: #ffcdd2; }}
    .cfo-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; align-items: start; }}
    @media (max-width: 980px) {{ .cfo-grid {{ grid-template-columns: repeat(2, 1fr); }} }}
    @media (max-width: 600px) {{ .cfo-grid {{ grid-template-columns: 1fr; }} }}
    .upload-strip {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; margin-top: 12px; padding: 11px 13px; border: 1px dashed var(--border-strong); border-radius: 6px; background: var(--surface-2); transition: border-color 0.15s ease, background 0.15s ease; }}
    .upload-strip.dragover {{ border-color: var(--accent); background: rgba(41, 98, 255, 0.12); }}
    .upload-status {{ font-size: 0.8rem; color: var(--muted); }}
    .seg-tabs {{ display: flex; gap: 6px; flex-wrap: wrap; }}
    .seg-tab {{ background: var(--surface-2); color: var(--text); border: 1px solid var(--border-strong); padding: 5px 11px; border-radius: 6px; font-size: 0.78rem; font-weight: 600; cursor: pointer; transition: all 0.12s ease; }}
    .seg-tab:hover {{ background: var(--surface-hover); color: var(--text-strong); }}
    .seg-tab.active {{ background: var(--accent); border-color: var(--accent); color: #ffffff; }}
    .heat-cell {{ display: inline-block; padding: 2px 7px; border-radius: 4px; font-weight: 700; font-size: 0.79rem; }}
    .heat-good {{ background: rgba(8, 153, 129, 0.18); color: var(--green-text); }}
    .heat-warn {{ background: rgba(255, 152, 0, 0.18); color: var(--amber); }}
    .heat-bad {{ background: rgba(242, 54, 69, 0.18); color: var(--red); }}
    .seg-insight {{ margin-top: 12px; padding: 10px 13px; border-radius: 6px; background: var(--surface-2); border: 1px solid var(--border); border-left: 3px solid var(--accent); font-size: 0.82rem; color: var(--text); }}
    .save-bar {{ display: flex; gap: 8px; flex-wrap: wrap; margin-top: 13px; padding-top: 12px; border-top: 1px solid var(--border); align-items: center; }}
    .save-input {{ flex: 1; min-width: 180px; background: var(--bg); color: var(--text-strong); border: 1px solid var(--border-strong); border-radius: 6px; padding: 7px 10px; font-size: 0.8rem; outline: none; }}
    .save-input:focus {{ border-color: var(--accent); }}
    .mini-btn {{ background: var(--surface-2); color: var(--text); border: 1px solid var(--border-strong); padding: 4px 8px; border-radius: 4px; font-size: 0.74rem; font-weight: 600; cursor: pointer; }}
    .mini-btn:hover {{ border-color: var(--accent); color: var(--text-strong); background: var(--surface-hover); }}
    .mini-btn-del:hover {{ border-color: var(--red); color: var(--red); }}
    .scenario-meta {{ font-size: 0.72rem; color: var(--muted); margin-top: 2px; }}
    .empty-state {{ padding: 16px 14px; text-align: center; color: var(--muted); font-size: 0.84rem; border: 1px dashed var(--border-strong); border-radius: 6px; background: var(--surface-2); }}
    .table-scroll {{ width: 100%; overflow-x: auto; -webkit-overflow-scrolling: touch; }}
    .cfo-grid-3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; align-items: start; }}
    .cfo-grid-2 {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 16px; align-items: start; }}
    .kpi-grid-4 {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; align-items: stretch; }}
    .mobile-scroll-hint {{ display: none; font-size: 0.71rem; color: var(--muted); text-align: right; margin-top: 4px; }}
    @media (max-width: 980px) {{
      .cfo-grid-3 {{ grid-template-columns: repeat(2, 1fr); }}
      .kpi-grid-4 {{ grid-template-columns: repeat(2, 1fr); }}
    }}
    @media (max-width: 768px) {{
      body {{ overflow-x: hidden; }}
      .tv-ticker-inner {{ padding: 6px 12px; gap: 10px; font-size: 0.73rem; }}
      .tv-tick-src {{ display: none; }}
      .tv-ticker-track {{ animation-duration: 28s; }}
      .container {{ padding: 12px 12px 24px; }}
      header {{ gap: 10px; margin-bottom: 10px; padding-bottom: 10px; }}
      header h1 {{ font-size: 1.12rem; line-height: 1.25; }}
      header p {{ font-size: 0.76rem; }}
      .header-actions {{ width: 100%; display: grid; grid-template-columns: repeat(2, 1fr); gap: 7px; }}
      .header-actions .badge {{ grid-column: 1 / -1; justify-content: center; }}
      .header-actions .print-btn {{ width: 100%; min-height: 36px; text-align: center; }}
      .tv-nav {{ top: 31px; padding: 6px 0 8px; margin-bottom: 10px; }}
      .tv-nav a {{ padding: 6px 9px; font-size: 0.75rem; }}
      .guide-banner {{ font-size: 0.79rem; padding: 9px 11px; margin-bottom: 12px; }}
      .kpi-grid {{ grid-template-columns: repeat(2, 1fr); gap: 8px; margin-bottom: 12px; }}
      .kpi-card {{ padding: 11px; }}
      .kpi-label {{ font-size: 0.66rem; }}
      .kpi-value {{ font-size: 1.15rem; margin-top: 4px; }}
      .kpi-delta {{ font-size: 0.7rem; }}
      .card {{ padding: 13px; border-radius: 6px; margin-bottom: 12px; }}
      .card h2 {{ font-size: 0.9rem; margin-bottom: 12px; padding-bottom: 8px; gap: 8px; }}
      .grid-2, .deal-grid {{ gap: 12px; margin-bottom: 12px; }}
      .cfo-grid-3, .cfo-grid-2 {{ grid-template-columns: 1fr; gap: 12px; }}
      .kpi-grid-4 {{ grid-template-columns: repeat(2, 1fr); gap: 8px; }}
      .deal-kpi-grid {{ gap: 8px; }}
      .deal-kpi {{ padding: 10px 11px; }}
      .deal-kpi .kpi-value {{ font-size: 1.08rem; }}
      .preset-row {{ gap: 6px; }}
      .preset-btn, .seg-tab {{ padding: 7px 10px; font-size: 0.76rem; min-height: 36px; }}
      .print-btn {{ min-height: 36px; padding: 7px 10px; font-size: 0.77rem; }}
      input[type="range"] {{ height: 28px; }}
      .slider-header {{ font-size: 0.8rem; gap: 8px; flex-wrap: wrap; }}
      .upload-strip {{ flex-direction: column; align-items: stretch; padding: 11px; }}
      .upload-strip > div:last-child {{ display: grid !important; grid-template-columns: 1fr 1fr; width: 100%; }}
      .save-bar {{ flex-direction: column; align-items: stretch; }}
      .save-input {{ min-width: 0; width: 100%; min-height: 38px; }}
      .save-bar button {{ width: 100%; min-height: 38px; }}
      .sim-table {{ font-size: 0.79rem; min-width: 520px; }}
      .sim-table th, .sim-table td {{ padding: 8px 7px; }}
      .chart-svg-wide {{ min-width: 680px; }}
      .chart-svg-bar {{ min-width: 460px; }}
      .mobile-scroll-hint {{ display: block; }}
      .summary-box {{ padding: 11px; font-size: 0.83rem; }}
      .verdict-box, .seg-insight {{ padding: 10px 11px; font-size: 0.8rem; }}
      .guide-roles-grid, .guide-faq-grid {{ grid-template-columns: 1fr; }}
      .guide-step-head {{ flex-direction: column; align-items: flex-start; }}
      .guide-step-actions {{ width: 100%; display: grid; grid-template-columns: 1fr 1fr; }}
      .guide-step-actions button {{ width: 100%; min-height: 36px; text-align: center; }}
      .tv-main-tab {{ min-height: 34px; padding: 5px 10px; font-size: 0.76rem; }}
    }}
    .tv-main-tabs {{ display: inline-flex; align-items: center; gap: 6px; flex-shrink: 0; }}
    .tv-main-tab {{
      display: inline-flex; align-items: center; gap: 6px;
      background: var(--surface-2); color: var(--text); border: 1px solid var(--border-strong);
      padding: 5px 11px; border-radius: 5px; font-size: 0.78rem; font-weight: 700;
      cursor: pointer; white-space: nowrap; transition: all 0.12s ease;
    }}
    .tv-main-tab:hover {{ background: var(--surface-hover); color: var(--text-strong); border-color: var(--accent-soft); }}
    .tv-main-tab.active {{ background: var(--accent); border-color: var(--accent); color: #ffffff; }}
    .tv-main-tab-guide {{ border-color: rgba(41, 98, 255, 0.45); color: var(--accent-soft); }}
    .tv-main-tab-guide.active {{ background: var(--accent); border-color: var(--accent); color: #ffffff; }}
    .tv-tab-badge {{
      font-size: 0.67rem; font-weight: 700; padding: 1px 6px; border-radius: 999px;
      background: rgba(41, 98, 255, 0.18); color: var(--accent-soft);
    }}
    .tv-main-tab.active .tv-tab-badge {{ background: rgba(255, 255, 255, 0.22); color: #ffffff; }}
    .tv-nav-sep {{ color: var(--border-strong); flex-shrink: 0; user-select: none; padding: 0 2px; }}
    .guide-hero {{
      background: linear-gradient(135deg, rgba(41, 98, 255, 0.12) 0%, var(--surface) 60%);
      border: 1px solid var(--border); border-left: 3px solid var(--accent);
      border-radius: 6px; padding: 18px 20px; margin-bottom: 14px;
    }}
    .guide-hero-top {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 12px; }}
    .guide-hero h2 {{ font-size: 1.12rem; color: var(--text-strong); margin-bottom: 5px; border: none; padding: 0; }}
    .guide-hero p {{ font-size: 0.85rem; color: var(--text); max-width: 760px; }}
    .guide-progress-row {{ display: flex; flex-wrap: wrap; align-items: center; gap: 12px; margin-top: 14px; }}
    .guide-progress-bar {{ flex: 1; min-width: 180px; height: 8px; border-radius: 999px; background: var(--surface-2); border: 1px solid var(--border); overflow: hidden; }}
    .guide-progress-fill {{ height: 100%; background: linear-gradient(90deg, var(--accent) 0%, var(--green) 100%); transition: width 0.2s ease; }}
    .guide-progress-text {{ font-size: 0.8rem; font-weight: 700; color: var(--text-strong); font-variant-numeric: tabular-nums; white-space: nowrap; }}
    .guide-roles-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; margin-bottom: 14px; }}
    .guide-role-card {{
      background: var(--surface); border: 1px solid var(--border); border-radius: 6px; padding: 14px 16px;
      display: flex; flex-direction: column; justify-content: space-between; gap: 10px;
    }}
    .guide-role-title {{ font-size: 0.88rem; font-weight: 700; color: var(--text-strong); display: flex; align-items: center; justify-content: space-between; gap: 8px; }}
    .guide-role-desc {{ font-size: 0.81rem; color: var(--muted); }}
    .guide-role-path {{ font-size: 0.78rem; color: var(--accent-soft); font-weight: 600; }}
    .guide-steps-list {{ display: flex; flex-direction: column; gap: 12px; margin-bottom: 14px; }}
    .guide-step-card {{
      background: var(--surface); border: 1px solid var(--border); border-left: 3px solid var(--border-strong);
      border-radius: 6px; padding: 15px 18px; transition: border-color 0.15s ease, background 0.15s ease;
    }}
    .guide-step-card:hover {{ border-color: var(--border-strong); border-left-color: var(--accent); }}
    .guide-step-card.done {{ border-left-color: var(--green); background: rgba(8, 153, 129, 0.05); }}
    .guide-step-head {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 10px; }}
    .guide-step-title-wrap {{ display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }}
    .guide-step-num {{
      font-size: 0.71rem; font-weight: 800; letter-spacing: 0.05em; padding: 3px 8px; border-radius: 4px;
      background: rgba(41, 98, 255, 0.16); color: var(--accent-soft); border: 1px solid rgba(41, 98, 255, 0.35);
    }}
    .guide-step-card.done .guide-step-num {{ background: rgba(8, 153, 129, 0.18); color: var(--green-text); border-color: rgba(8, 153, 129, 0.42); }}
    .guide-step-title {{ font-size: 0.94rem; font-weight: 700; color: var(--text-strong); }}
    .guide-step-tag {{ font-size: 0.72rem; color: var(--muted); background: var(--surface-2); border: 1px solid var(--border); padding: 2px 7px; border-radius: 4px; }}
    .guide-step-actions {{ display: flex; align-items: center; gap: 8px; flex-shrink: 0; }}
    .guide-check-btn {{
      background: var(--surface-2); color: var(--text); border: 1px solid var(--border-strong);
      padding: 5px 10px; border-radius: 5px; font-size: 0.77rem; font-weight: 600; cursor: pointer; transition: all 0.12s ease;
    }}
    .guide-check-btn:hover {{ border-color: var(--green); color: var(--text-strong); }}
    .guide-check-btn.done {{ background: rgba(8, 153, 129, 0.18); border-color: rgba(8, 153, 129, 0.48); color: var(--green-text); }}
    .guide-step-summary {{ font-size: 0.84rem; color: var(--text); margin-bottom: 8px; }}
    .guide-step-bullets {{ margin: 0 0 10px 18px; font-size: 0.81rem; color: var(--muted); display: flex; flex-direction: column; gap: 4px; }}
    .guide-step-bullets strong {{ color: var(--text); }}
    .guide-step-tip {{
      font-size: 0.79rem; color: var(--text); background: var(--surface-2); border: 1px solid var(--border);
      border-left: 2px solid var(--accent-soft); padding: 7px 10px; border-radius: 4px;
    }}
    .guide-faq-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }}
    .guide-faq-card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 6px; padding: 14px 16px; }}
    .guide-faq-card h3 {{ font-size: 0.85rem; color: var(--text-strong); margin-bottom: 6px; }}
    .guide-faq-card p {{ font-size: 0.79rem; color: var(--muted); line-height: 1.5; }}
    .col-mapper-box {{
      margin-top: 12px; padding: 14px; border-radius: 10px;
      background: rgba(19,23,34,0.92); border: 1px solid rgba(41,98,255,0.45);
      display: none;
    }}
    .col-mapper-box.open {{ display: block; }}
    .col-mapper-header {{
      display: flex; justify-content: space-between; align-items: center; gap: 10px;
      flex-wrap: wrap; margin-bottom: 10px;
    }}
    .col-mapper-title {{ font-size: 0.84rem; font-weight: 700; color: var(--text-strong); }}
    .col-mapper-grid {{
      display: grid; grid-template-columns: repeat(auto-fit, minmax(185px, 1fr)); gap: 10px;
      margin-bottom: 12px;
    }}
    .col-mapper-field label {{
      display: block; font-size: 0.72rem; color: var(--muted); margin-bottom: 4px; font-weight: 600;
    }}
    .col-mapper-field label .req {{ color: var(--red); }}
    .col-mapper-field select {{
      width: 100%; background: var(--surface-2); color: var(--text);
      border: 1px solid var(--border); border-radius: 6px; padding: 6px 8px; font-size: 0.78rem;
    }}
    .col-mapper-preview {{
      overflow-x: auto; border: 1px solid var(--border); border-radius: 8px;
      margin-bottom: 10px; font-size: 0.72rem;
    }}
    .col-mapper-preview table {{ width: 100%; border-collapse: collapse; }}
    .col-mapper-preview th, .col-mapper-preview td {{
      padding: 5px 8px; border-bottom: 1px solid rgba(42,46,57,0.7); text-align: left; white-space: nowrap;
    }}
    .col-mapper-preview th {{ color: var(--muted); background: rgba(255,255,255,0.03); }}
    .profile-basis-bar {{
      display: grid; grid-template-columns: 1.2fr 1fr; gap: 12px; margin-bottom: 14px;
      padding: 12px 14px; border-radius: 6px; background: var(--surface-2); border: 1px solid var(--border);
    }}
    @media (max-width: 820px) {{ .profile-basis-bar {{ grid-template-columns: 1fr; }} }}
    .pb-group label {{ display: block; font-size: 0.72rem; color: var(--muted); font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; margin-bottom: 6px; }}
    .profile-select {{
      width: 100%; background: var(--bg); color: var(--text-strong);
      border: 1px solid var(--border-strong); border-radius: 6px; padding: 7px 10px; font-size: 0.81rem; font-weight: 600;
    }}
    .profile-select:focus {{ outline: none; border-color: var(--accent); }}
    .tms29-banner {{
      display: none; margin-bottom: 14px; padding: 10px 13px; border-radius: 6px;
      background: rgba(255, 152, 0, 0.11); border: 1px solid rgba(255, 152, 0, 0.4); border-left: 3px solid var(--amber);
      font-size: 0.8rem; color: #ffe0b2; line-height: 1.48;
    }}
    .tms29-banner.open {{ display: block; }}
    #boardPrintReport {{ display: none; }}
    @media print {{
      @page {{ size: A4 portrait; margin: 12mm 14mm; }}
      html, body {{ background: #ffffff !important; color: #0f172a !important; padding: 0 !important; margin: 0 !important; font-size: 11px !important; }}
      .tv-ticker-bar, .container {{ display: none !important; }}
      #boardPrintReport {{ display: block !important; color: #0f172a; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
      .bp-header {{ display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 2px solid #2962ff; padding-bottom: 10px; margin-bottom: 14px; }}
      .bp-title {{ font-size: 18px; font-weight: 800; color: #0f172a; margin: 0 0 3px 0; }}
      .bp-sub {{ font-size: 10.5px; color: #475569; margin: 0; }}
      .bp-meta {{ text-align: right; font-size: 10px; color: #475569; line-height: 1.5; }}
      .bp-pill {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-weight: 700; font-size: 10px; border: 1px solid #cbd5e1; }}
      .bp-pill-KRİTİK {{ background: #fee2e2; color: #b91c1c; border-color: #fca5a5; }}
      .bp-pill-YÜKSEK {{ background: #ffedd5; color: #c2410c; border-color: #fdba74; }}
      .bp-pill-ORTA {{ background: #fef9c3; color: #a16207; border-color: #fde047; }}
      .bp-pill-DÜŞÜK {{ background: #dcfce7; color: #15803d; border-color: #86efac; }}
      .bp-kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-bottom: 14px; }}
      .bp-kpi {{ border: 1px solid #cbd5e1; border-radius: 6px; padding: 8px 10px; background: #f8fafc; break-inside: avoid; }}
      .bp-kpi-lbl {{ font-size: 9px; text-transform: uppercase; letter-spacing: 0.04em; color: #64748b; font-weight: 700; }}
      .bp-kpi-val {{ font-size: 15px; font-weight: 800; color: #0f172a; margin-top: 2px; }}
      .bp-kpi-sub {{ font-size: 9.5px; color: #475569; margin-top: 2px; }}
      .bp-section-title {{ font-size: 12px; font-weight: 800; color: #1e293b; text-transform: uppercase; letter-spacing: 0.04em; margin: 12px 0 6px 0; border-left: 3px solid #2962ff; padding-left: 7px; }}
      .bp-assump-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 12px; }}
      .bp-box {{ border: 1px solid #cbd5e1; border-radius: 6px; padding: 8px 10px; background: #f8fafc; font-size: 10px; line-height: 1.5; break-inside: avoid; }}
      .bp-table {{ width: 100%; border-collapse: collapse; font-size: 10px; margin-bottom: 10px; }}
      .bp-table th, .bp-table td {{ border-bottom: 1px solid #e2e8f0; padding: 5px 6px; text-align: left; }}
      .bp-table th {{ background: #f1f5f9; color: #334155; font-weight: 700; }}
      .bp-table td.num, .bp-table th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
      .bp-pos {{ color: #15803d; font-weight: 700; }}
      .bp-neg {{ color: #b91c1c; font-weight: 700; }}
      .bp-page-break {{ page-break-before: always; break-before: page; }}
      .bp-footer {{ margin-top: 12px; padding-top: 8px; border-top: 1px solid #cbd5e1; font-size: 9px; color: #64748b; line-height: 1.45; }}
    }}
  </style>
</head>
<body>
<div class="tv-ticker-bar">
  <div class="tv-ticker-inner" id="tvTickerBar"></div>
</div>
<div class="container">
  <header>
    <div class="brand-row">
      <div class="brand-mark">
        <svg width="40" height="40" viewBox="0 0 40 40" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="MakroView">
          <defs>
            <linearGradient id="mvGrad" x1="6" y1="34" x2="34" y2="6" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stop-color="#2962ff"/>
              <stop offset="100%" stop-color="#089981"/>
            </linearGradient>
            <linearGradient id="mvBg" x1="0" y1="0" x2="40" y2="40" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stop-color="#1b2234"/>
              <stop offset="100%" stop-color="#0f141e"/>
            </linearGradient>
          </defs>
          <rect width="40" height="40" rx="10" fill="url(#mvBg)"/>
          <path d="M20 5.5L32.5 12.75V27.25L20 34.5L7.5 27.25V12.75L20 5.5Z" stroke="url(#mvGrad)" stroke-width="2.2" stroke-linejoin="round" fill="rgba(41,98,255,0.08)"/>
          <path d="M11.5 24.5L17.2 18.8L21.3 22.3L28.5 14.5" stroke="url(#mvGrad)" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M24 14.5H28.5V19" stroke="#ffffff" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/>
          <circle cx="17.2" cy="18.8" r="1.7" fill="#ffffff"/>
        </svg>
      </div>
      <div>
        <h1>MakroView</h1>
        <p id="subtitle">B2B Kimya · Makro Stres Testi, Nakit &amp; Teklif Karar Terminali</p>
      </div>
    </div>
    <div class="header-actions">
      <div class="badge" id="dataModeBadge">● EVDS 3 Canlı Veri</div>
      <button class="print-btn" onclick="document.getElementById('csvFileInput').click()">ERP Excel / CSV Yükle</button>
      <button class="print-btn" onclick="downloadSampleCsv()">Örnek CSV</button>
      <button class="print-btn" onclick="printBoardReport()">Kurul Raporu (PDF)</button>
      <input id="csvFileInput" type="file" accept=".xlsx,.xls,.csv,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,application/vnd.ms-excel" style="display:none" onchange="handleCsvUpload(event)" />
    </div>
  </header>

  <nav class="tv-nav" aria-label="Modül Gezinme">
    <div class="tv-main-tabs" role="tablist" aria-label="Ana Sekmeler">
      <button id="btnTabTerminal" class="tv-main-tab active" role="tab" aria-selected="true" onclick="switchMainTab('terminal')">Terminal</button>
      <button id="btnTabGuide" class="tv-main-tab tv-main-tab-guide" role="tab" aria-selected="false" onclick="switchMainTab('guide')">Kullanım Rehberi <span class="tv-tab-badge">8 Adım</span></button>
    </div>
    <span class="tv-nav-sep" aria-hidden="true">|</span>
    <a href="#secCfo" onclick="openTerminalSection('secCfo'); return false;">Bilanço &amp; ERP</a>
    <a href="#secSim" onclick="openTerminalSection('secSim'); return false;">Stres Simülatörü</a>
    <a href="#secScenarios" onclick="openTerminalSection('secScenarios'); return false;">Senaryo Karşılaştırma</a>
    <a href="#secCash" onclick="openTerminalSection('secCash'); return false;">12 Ay Nakit &amp; Limit</a>
    <a href="#secDeal" onclick="openTerminalSection('secDeal'); return false;">Satış Masası</a>
    <a href="#secSeg" onclick="openTerminalSection('secSeg'); return false;">Segment &amp; Prim</a>
    <a href="#secTrend" onclick="openTerminalSection('secTrend'); return false;">48 Ay Makro Trend</a>
    <a href="#secAgent" onclick="openTerminalSection('secAgent'); return false;">CFO Ajanı &amp; Aksiyon</a>
  </nav>

  <div id="tabViewTerminal">
  <div class="guide-banner">
    <span><strong>Terminal Kullanımı:</strong> Hazır stres senaryolarından birini seçin, bilanço parametrelerini uyarlayın veya kendi ERP CSV dosyanızı sürükleyip bırakın; tüm P&amp;L, nakit ve teklif hesapları anlık güncellenir.</span>
    <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
      <span id="activeScenarioLabel" style="color:var(--accent-soft);font-weight:700;">Aktif: C: Kombine Stres</span>
      <button class="print-btn" onclick="switchMainTab('guide')">Kullanım Rehberi →</button>
    </div>
  </div>

  <div class="kpi-grid" id="kpiGrid"></div>

  <div class="card" id="secCfo">
    <h2>
      <span>Sektör Profili, CFO Bilanço Parametreleri &amp; Kendi ERP Verini Yükle</span>
      <button class="print-btn" onclick="resetCfoParams()">Varsayılanlara Sıfırla</button>
    </h2>
    <div class="profile-basis-bar">
      <div class="pb-group">
        <label for="selIndustryProfile">Sektör Profili Şablonu (TCMB EVDS 3 NACE + Varsayılanlar)</label>
        <select id="selIndustryProfile" class="profile-select" onchange="onIndustryProfileChange()">
          <option value="kimya">B2B Kimya (NACE C20 — MVP Varsayılan)</option>
          <option value="genel">Genel Sanayi / B2B (Sektör Bağımsız EVDS)</option>
          <option value="otomotiv">Otomotiv Yan Sanayi (NACE C29)</option>
          <option value="tekstil">Tekstil &amp; Hazır Giyim (NACE C13)</option>
          <option value="gida">Gıda &amp; İçecek (NACE C10)</option>
          <option value="metal">Metal &amp; Makine (NACE C24 / C28)</option>
          <option value="toptan">Toptan Ticaret &amp; Dağıtım (Genel EVDS)</option>
        </select>
      </div>
      <div class="pb-group">
        <label>Muhasebe Bazı (Çifte Enflasyon Sayımı Koruması)</label>
        <div class="seg-tabs">
          <button type="button" class="seg-tab active" id="btnBasisNominal" onclick="setAccountingBasis('nominal')">Nominal (Tarihsel TL)</button>
          <button type="button" class="seg-tab" id="btnBasisTms29" onclick="setAccountingBasis('tms29_vuk')">TMS 29 / VUK Enflasyon Düzeltmeli</button>
        </div>
      </div>
    </div>
    <div class="tms29-banner" id="tms29NoticeBar">
      <strong>TMS 29 / VUK Enflasyon Düzeltmesi Aktif:</strong> Tablolarınız halihazırda satın alma gücüne göre endekslenmiş kabul edilir. Çifte enflasyon sayımını (<em>double-counting</em>) engellemek için yerel Yİ-ÜFE / TÜFE şokları SMM ve OPEX’e tekrar eklenmez; kur şoku yalnızca enflasyon üstü <strong>reel kur sapması (Kur − Yİ-ÜFE)</strong> kadar etki eder. Tarayıcı OLS regresyonlarından enflasyon serileri otomatik dışlanır.
    </div>
    <div class="cfo-grid-3">
      <div class="slider-group" style="margin-bottom:0;">
        <div class="slider-header"><span>İthal Hammadde Payı (% COGS)</span><span id="valImportShare">%72</span></div>
        <input id="slImportShare" type="range" min="30" max="95" step="1" value="72" oninput="onCfoParamChange()" />
        <div class="slider-hint">COGS içinde döviz bazlı ithal girdi ağırlığı.</div>
      </div>
      <div class="slider-group" style="margin-bottom:0;">
        <div class="slider-header"><span>NWC Kredi Fonlama Oranı</span><span id="valCreditShare">%55</span></div>
        <input id="slCreditShare" type="range" min="10" max="90" step="5" value="55" oninput="onCfoParamChange()" />
        <div class="slider-hint">İşletme sermayesinin ticari krediyle fonlanan kısmı.</div>
      </div>
      <div class="slider-group" style="margin-bottom:0;">
        <div class="slider-header"><span>NWC Şoku Yayılım Süresi</span><span id="valNwcMonths">3 ay</span></div>
        <input id="slNwcMonths" type="range" min="1" max="6" step="1" value="3" oninput="onCfoParamChange()" />
        <div class="slider-hint">Artan NWC yükünün nakit akışına bölündüğü ay sayısı.</div>
      </div>
      <div class="slider-group" style="margin-bottom:0;">
        <div class="slider-header"><span>Net Açık Döviz Pozisyonu</span><span id="valOpenFx">5,0 M$</span></div>
        <input id="slOpenFx" type="range" min="0" max="25" step="0.5" value="5" oninput="onCfoParamChange()" />
        <div class="slider-hint">Hedge edilmemiş döviz borç/alacak açığının tek seferlik kur farkı etkisi.</div>
      </div>
      <div class="slider-group" style="margin-bottom:0;">
        <div class="slider-header"><span>Aylık Amortisman &amp; İtfa (D&amp;A)</span><span id="valDa">{base_da_tr} M₺/ay</span></div>
        <input id="slDa" type="range" min="0" max="20" step="0.5" value="{base_da_mn}" oninput="onCfoParamChange()" />
        <div class="slider-hint">EBIT ve kurumlar vergisi kalkanı (tax shield) hesabında kullanılır; nakit çıkışı yaratmaz.</div>
      </div>
      <div class="slider-group" style="margin-bottom:0;">
        <div class="slider-header"><span>Mevcut Uzun Vadeli Kredi Faizi</span><span id="valFixedDebtInt">0,0 M₺/ay</span></div>
        <input id="slFixedDebtInt" type="range" min="0" max="25" step="0.5" value="0" oninput="onCfoParamChange()" />
        <div class="slider-hint">NWC rotatif kredisi dışındaki mevcut yatırım/taksitli kredilerin aylık faiz gideri.</div>
      </div>
      <div class="slider-group" style="margin-bottom:0;">
        <div class="slider-header"><span>İhracat / Dövizli Satış Payı</span><span id="valExportShare">%15</span></div>
        <input id="slExportShare" type="range" min="0" max="90" step="5" value="15" oninput="onCfoParamChange()" />
        <div class="slider-hint">Cironun döviz bazlı (doğal hedge) kısmı; kur şokuna %100 otomatik fiyat uyumu sağlar.</div>
      </div>
      <div class="slider-group" style="margin-bottom:0;">
        <div class="slider-header"><span>Kur Hedge Oranı (Forward/Opsiyon)</span><span id="valFxHedge">%0</span></div>
        <input id="slFxHedge" type="range" min="0" max="100" step="5" value="0" oninput="onCfoParamChange()" />
        <div class="slider-hint">Açık FX pozisyonunun korunan oranı (yıllık ~%3,5 net opsiyon/spread taşıma maliyeti dahil).</div>
      </div>
    </div>
    <div class="upload-strip" id="csvDropZone">
      <div class="upload-status" id="csvUploadStatus"><strong>Tarayıcıdan ERP Excel / CSV Yükle:</strong> Kendi aylık P&amp;L/bilanço <code>.xlsx</code>, <code>.xls</code> veya <code>.csv</code> dosyanızı buraya sürükleyip bırakın. Kolon adları farklıysa otomatik eşleştirici açılır; veriler tarayıcınızdan hiç çıkmaz.</div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button class="print-btn" onclick="document.getElementById('csvFileInput').click()">Dosya Seç (.xlsx / .csv)</button>
        <button class="print-btn" id="btnToggleMapper" style="display:none;" onclick="toggleColMapper()">Kolon Eşleştir</button>
        <button class="print-btn" onclick="downloadSampleCsv()">Şablon CSV İndir</button>
      </div>
    </div>
    <div class="col-mapper-box no-print" id="colMapperBox">
      <div class="col-mapper-header">
        <div>
          <div class="col-mapper-title" id="colMapperTitle">Kolon Eşleştirme (Logo / Mikro / SAP / Özel Excel)</div>
          <div style="font-size:0.73rem;color:var(--muted);" id="colMapperSub">Dosyanızdaki kolonları MakroView alanlarıyla eşleştirip uygulayın.</div>
        </div>
        <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;">
          <label style="display:inline-flex;align-items:center;gap:6px;font-size:0.76rem;color:var(--text);cursor:pointer;">
            <input type="checkbox" id="chkMapperTms29" onchange="setAccountingBasis(this.checked ? 'tms29_vuk' : 'nominal')" /> TMS 29 / VUK Enflasyon Düzeltmeli
          </label>
          <button class="print-btn" onclick="applyMappedTable()">Eşleştirmeyi Uygula</button>
          <button class="print-btn" onclick="closeColMapper()">Kapat</button>
        </div>
      </div>
      <div class="col-mapper-grid" id="colMapperGrid"></div>
      <div class="col-mapper-preview" id="colMapperPreview"></div>
    </div>
    <div class="seg-insight" id="cfoLiveImpactStrip" style="margin-top:12px;"></div>
  </div>

  <div class="grid-2" id="secSim">
    <div class="card">
      <h2>
        <span>Canlı Stres Testi &amp; Aksiyon Simülatörü</span>
        <span id="liveSeverityBadge" class="pill pill-KRİTİK">KRİTİK</span>
      </h2>
      <div class="preset-row">
        <button class="preset-btn" data-name="Baz Senaryo" onclick="applyPreset(0, 0, 0, 55, 0, this)">Baz Senaryo</button>
        <button class="preset-btn" data-name="A: Kur Şoku (+%20)" onclick="applyPreset(20, 0, 5.5, 55, 0, this)">A: Kur Şoku (+%20)</button>
        <button class="preset-btn" data-name="B: Faiz Sıkılaşması (+10 puan)" onclick="applyPreset(0, 10, 0, 55, 0, this)">B: Faiz (+10 puan)</button>
        <button class="preset-btn active" data-name="C: Kombine Stres" onclick="applyPreset(20, 10, 6.5, 55, 0, this)">C: Kombine Stres</button>
        <button class="preset-btn" data-name="C + Aksiyon Paketi" onclick="applyPreset(20, 10, 6.5, 75, -15, this)">C + Aksiyon Paketi</button>
      </div>

      <div class="slider-group">
        <div class="slider-header"><span>Sepet Kur Şoku (USD/EUR)</span><span id="valFx">+20%</span></div>
        <input id="slFx" type="range" min="-10" max="40" step="1" value="20" oninput="onManualSlider()" />
        <div class="slider-hint">İthal hammadde (<span id="hintImportSharePct">%72</span> COGS) kura anlık duyarlıdır; satış fiyatı sözleşme geçişkenliği oranında yansır.</div>
      </div>
      <div class="slider-group">
        <div class="slider-header"><span>Ticari Kredi Faiz Şoku</span><span id="valRate">+10 puan</span></div>
        <input id="slRate" type="range" min="-10" max="20" step="1" value="10" oninput="onManualSlider()" />
        <div class="slider-hint">Faiz artışı 1 ay gecikmeli olarak tahsilat vadesini (DSO) ve kredi maliyetini yükseltir.</div>
      </div>
      <div class="slider-group">
        <div class="slider-header"><span>Yİ-ÜFE / Yerel Maliyet Şoku</span><span id="valPpi">+6.5%</span></div>
        <input id="slPpi" type="range" min="0" max="15" step="0.5" value="6.5" oninput="onManualSlider()" />
        <div class="slider-hint">Yerli enerji, lojistik ve OPEX giderlerini doğrudan etkiler.</div>
      </div>

      <div class="divider"></div>
      <div style="font-size:0.78rem;color:var(--green);font-weight:700;margin-bottom:10px;text-transform:uppercase;">Yönetici Karşı Aksiyon Kaldıraçları</div>

      <div class="slider-group">
        <div class="slider-header"><span>B2B Sözleşme Kur Geçişkenliği (Baz: %55)</span><span id="valPass">%55</span></div>
        <input id="slPass" type="range" min="55" max="85" step="5" value="55" oninput="onManualSlider()" />
        <div class="slider-hint">Haftalık/döviz endeksli fiyatlamayla kur şokunun satış fiyatına yansıma oranı.</div>
      </div>
      <div class="slider-group">
        <div class="slider-header"><span>DSO Vade İyileştirme Hedefi (DBS / İskonto)</span><span id="valDsoCut">0 gün</span></div>
        <input id="slDsoCut" type="range" min="-25" max="0" step="1" value="0" oninput="onManualSlider()" />
        <div class="slider-hint">DBS ve erken ödeme iskontosuyla ortalama tahsilat süresinde hedeflenen kısalma.</div>
      </div>
      <div class="slider-group">
        <div class="slider-header"><span>Fiyat / Vade Sıkılaştırması Hacim Kaybı (Churn)</span><span id="valChurn">%0</span></div>
        <input id="slChurn" type="range" min="0" max="25" step="1" value="0" oninput="onManualSlider()" />
        <div class="slider-hint">Daha sık fiyat revizyonu veya kısa vade nedeniyle olası müşteri / tonaj kaybı hassasiyeti.</div>
      </div>

      <div class="action-impact-box" id="actionImpactBox"></div>
      <div class="save-bar">
        <input id="scenarioNameInput" class="save-input" type="text" maxlength="60" placeholder="Senaryo adı (örn. Q1 Yönetim Kurulu Planı)" />
        <button class="preset-btn active" onclick="saveCurrentScenario()">Senaryoyu Kaydet</button>
      </div>
    </div>

    <div class="card">
      <h2>
        <span>Aylık P&amp;L ve Nakit Akışı Simülasyon Çıktısı (Milyon TL)</span>
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
          <span style="font-size:0.78rem;color:var(--muted);font-weight:500;">Fark = Simülasyon − Baz</span>
          <button class="print-btn" onclick="exportCurrentSimCsv()">Simülasyonu CSV İndir</button>
        </div>
      </h2>
      <div class="table-scroll">
        <table class="sim-table">
          <thead>
            <tr>
              <th>Metrik</th>
              <th class="num">Baz Senaryo</th>
              <th class="num">Simülasyon</th>
              <th class="num">Baz’a Göre Fark</th>
            </tr>
          </thead>
          <tbody id="simTableBody"></tbody>
        </table>
      </div>
      <div class="chart-wrap" style="margin-top:16px;">
        <svg id="barChart" class="chart-svg-bar" width="100%" height="190" viewBox="0 0 640 190"></svg>
      </div>
      <div class="mobile-scroll-hint">← Tablo ve grafiği yatay kaydırabilirsiniz →</div>
      <div style="display:flex;gap:16px;font-size:0.76rem;color:var(--muted);margin-top:6px;">
        <span><span class="legend-dot" style="background:#434651"></span> Baz Senaryo</span>
        <span><span class="legend-dot" style="background:#089981"></span> Simülasyon (Pozitif)</span>
        <span><span class="legend-dot" style="background:#f23645"></span> Simülasyon (Negatif)</span>
      </div>
    </div>
  </div>

  <div class="card" id="secScenarios">
    <h2>
      <span>Kaydedilmiş Senaryolar — Yan Yana Karşılaştırma &amp; Excel (CSV) Dışa Aktarım</span>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button class="print-btn" onclick="seedDefaultScenarios()">Hazır 3 Senaryoyu Ekle</button>
        <button class="print-btn" onclick="exportComparisonCsv()">Karşılaştırmayı Excel (CSV) İndir</button>
        <button class="print-btn" onclick="clearSavedScenarios()">Listeyi Temizle</button>
      </div>
    </h2>
    <div id="savedScenariosContainer"></div>
    <div class="seg-insight" id="savedScenariosInsight" style="display:none;"></div>
  </div>

  <div class="card" id="secCash">
    <h2>
      <span>12 Aylık Kümülatif Nakit Akışı Projeksiyonu &amp; Banka Kredi Limiti Kontrolü</span>
      <span id="creditLimitPill" class="pill pill-DÜŞÜK">LİMİT GÜVENLİ</span>
    </h2>
    <div class="cfo-grid-3" style="margin-bottom: 14px;">
      <div class="slider-group" style="margin-bottom:0;">
        <div class="slider-header"><span>Mevcut Banka Kredi Limiti</span><span id="valCreditLimit">450 M₺</span></div>
        <input id="slCreditLimit" type="range" min="100" max="1200" step="25" value="450" oninput="recalculate()" />
        <div class="slider-hint">Toplam rotatif + DBS + spot ticari kredi tavanı.</div>
      </div>
      <div class="slider-group" style="margin-bottom:0;">
        <div class="slider-header"><span>Başlangıç Nakit Rezervi</span><span id="valInitCash">50 M₺</span></div>
        <input id="slInitCash" type="range" min="0" max="300" step="5" value="50" oninput="recalculate()" />
        <div class="slider-hint">Dönem başı serbest nakit ve likit mevduat.</div>
      </div>
      <div class="slider-group" style="margin-bottom:0;">
        <div class="slider-header"><span>Aylık Kredi Anapara İtfası</span><span id="valDebtRepay">8 M₺/ay</span></div>
        <input id="slDebtRepay" type="range" min="0" max="50" step="1" value="8" oninput="recalculate()" />
        <div class="slider-hint">Mevcut taksitli kredilerin aylık anapara ödemesi.</div>
      </div>
    </div>
    <div class="kpi-grid-4" id="cashProjKpis" style="margin-bottom: 14px;"></div>
    <div class="chart-wrap">
      <svg id="cashProjChart" class="chart-svg-wide" width="100%" height="240" viewBox="0 0 1160 240"></svg>
    </div>
    <div class="mobile-scroll-hint">← 12 aylık grafiği yatay kaydırabilirsiniz →</div>
    <div style="display:flex;gap:16px;font-size:0.76rem;color:var(--muted);margin:6px 0 12px 0;flex-wrap:wrap;">
      <span><span class="legend-dot" style="background:#2962ff"></span> Toplam Kredi İhtiyacı (Limit İçi)</span>
      <span><span class="legend-dot" style="background:#f23645"></span> Kredi Limiti Aşımı</span>
      <span><span class="legend-dot" style="background:#089981"></span> Kümülatif Nakit Bakiyesi (M₺)</span>
    </div>
    <div class="verdict-box verdict-ok" id="cashProjAlert"></div>
  </div>

  <div class="card" id="secDeal">
    <h2>
      <span>Satış Masası — Münferit Teklif, Parçalı Ödeme &amp; Dövizli Vade Hesaplayıcısı</span>
      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
        <div class="seg-tabs">
          <button class="seg-tab active" id="btnCurTRY" onclick="setDealCurrency('TRY')">TL Fatura</button>
          <button class="seg-tab" id="btnCurUSD" onclick="setDealCurrency('USD')">USD Endeksli</button>
          <button class="seg-tab" id="btnCurEUR" onclick="setDealCurrency('EUR')">EUR Endeksli</button>
        </div>
        <span id="dealVerdictBadge" class="pill pill-DÜŞÜK">ONAY</span>
      </div>
    </h2>
    <div class="deal-grid">
      <div>
        <div class="slider-group">
          <div class="slider-header"><span>Teklif Tutarı (Milyon TL Karşılığı)</span><span id="valDealAmt">10,0 M₺</span></div>
          <input id="slDealAmt" type="range" min="1" max="50" step="0.5" value="10" oninput="recalcDeal()" />
        </div>
        <div class="slider-group">
          <div class="slider-header"><span>Liste Brüt Kâr Marjı (%)</span><span id="valDealGm">%24,7</span></div>
          <input id="slDealGm" type="range" min="-20" max="65" step="0.5" value="24.7" oninput="recalcDeal()" />
        </div>
        <div class="slider-group">
          <div class="slider-header"><span>Standart / Hedef Vade (Gün)</span><span id="valDealStd">60 gün</span></div>
          <input id="slDealStd" type="range" min="0" max="180" step="5" value="60" oninput="recalcDeal()" />
        </div>
        <div class="slider-group">
          <div class="slider-header"><span>Kalan Tutarın Vadesi (Gün)</span><span id="valDealReq">120 gün</span></div>
          <input id="slDealReq" type="range" min="0" max="240" step="5" value="120" oninput="recalcDeal()" />
        </div>
        <div class="slider-group">
          <div class="slider-header"><span>Parçalı Ödeme — Peşinat Oranı (%)</span><span id="valDealUpfront">%0 (Efektif: 120 gün)</span></div>
          <input id="slDealUpfront" type="range" min="0" max="80" step="5" value="0" oninput="recalcDeal()" />
          <div class="slider-hint">Örn. %30 peşin + %70 120 gün çek = 84 gün efektif vade.</div>
        </div>
        <div class="slider-group">
          <div class="slider-header"><span id="lblDealRate">Yıllık TL Ticari Kredi Faizi (Canlı EVDS 3 Bazlı)</span><span id="valDealRate">%48,0</span></div>
          <input id="slDealRate" type="range" min="20" max="75" step="0.5" value="48" oninput="recalcDeal()" />
        </div>
        <div class="slider-group">
          <div class="slider-header"><span>Önerilen Tam Peşin Ödeme İskontosu</span><span id="valDealDisc">%3,0</span></div>
          <input id="slDealDisc" type="range" min="0" max="15" step="0.5" value="3" oninput="recalcDeal()" />
          <div class="slider-hint">Müşteri mevcut vadeli/parçalı teklif yerine %100 peşin öderse uygulanacak iskonto.</div>
        </div>
      </div>
      <div>
        <div class="deal-kpi-grid" id="dealKpiGrid"></div>
        <div class="verdict-box verdict-ok" id="dealVerdictBox"></div>
      </div>
    </div>
  </div>

  <div class="card" id="secSeg">
    <h2>
      <span>Müşteri &amp; Ürün Grubu Kırılımı — Canlı Marj, DSO &amp; Satış Primi Simülasyonu</span>
      <div class="seg-tabs">
        <button class="seg-tab active" id="tabCustomer" onclick="switchSegmentView('customer')">A/B/C Müşteri Segmentleri</button>
        <button class="seg-tab" id="tabProduct" onclick="switchSegmentView('product')">Ürün Grupları</button>
        <button class="seg-tab" id="tabCommission" onclick="switchSegmentView('commission')">Satış Primi &amp; Teşvik</button>
        <button class="print-btn" id="btnSegEdit" onclick="toggleSegmentEditor()">Segmentleri Düzenle</button>
        <button class="print-btn" onclick="resetSegments()">Varsayılana Dön</button>
      </div>
    </h2>
    <div id="commissionControls" class="cfo-grid-2" style="display:none; margin-bottom: 14px;">
      <div class="slider-group" style="margin-bottom:0;">
        <div class="slider-header"><span>Eski Model — Ciro Bazlı Prim Oranı</span><span id="valRevComm">%1,0 ciro</span></div>
        <input id="slRevComm" type="range" min="0.2" max="3.0" step="0.1" value="1.0" oninput="recalculate()" />
        <div class="slider-hint">Vade ve kârlılıktan bağımsız fatura tutarı üzerinden ödenen prim.</div>
      </div>
      <div class="slider-group" style="margin-bottom:0;">
        <div class="slider-header"><span>Yeni Model — Vade Düzeltmeli Net Katkı Primi</span><span id="valNetComm">%5,5 net katkı</span></div>
        <input id="slNetComm" type="range" min="1.0" max="12.0" step="0.5" value="5.5" oninput="recalculate()" />
        <div class="slider-hint">Brüt kârdan vade finansman maliyeti düşüldükten sonra kalan net katkı üzerinden prim.</div>
      </div>
    </div>
    <div class="table-scroll">
      <table class="sim-table">
        <thead id="segmentTableHead"></thead>
        <tbody id="segmentTableBody"></tbody>
      </table>
    </div>
    <div class="mobile-scroll-hint">← Segment tablosunu yatay kaydırabilirsiniz →</div>
    <div class="seg-insight" id="segmentInsightBox"></div>
  </div>

  <div class="card" id="secTrend">
    <h2>
      <span>48 Aylık Canlı EVDS 3 Makro &amp; B2B Kimya Trendi (2023–2026)</span>
      <span style="font-size:0.76rem;color:var(--muted);font-weight:500;">Aylık detaylar için dokunun veya gezinin · serileri tıklayarak açıp kapatın</span>
    </h2>
    <div class="chart-wrap" id="trendWrap">
      <div class="tooltip" id="trendTooltip"></div>
      <svg id="trendChart" class="chart-svg-wide" width="100%" height="270" viewBox="0 0 1200 270"></svg>
    </div>
    <div class="mobile-scroll-hint">← 48 aylık grafiği yatay kaydırabilir veya aylara dokunabilirsiniz →</div>
    <div class="legend" id="trendLegend"></div>
  </div>

  <div class="card" id="secAgent">
    <h2>
      <span>Adım 3 Karar Ajanı — Canlı CFO Değerlendirmesi &amp; 30-60-90 Gün Aksiyon Planı</span>
      <span id="agentModePill" class="pill pill-ORTA">Canlı AI · Varsayılan Şirket</span>
    </h2>
    <div class="summary-box" id="agentSummaryBox"></div>
    <div class="table-scroll">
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
    <div class="mobile-scroll-hint">← Aksiyon tablosunu yatay kaydırabilirsiniz →</div>
    <div class="seg-insight" id="methodologyNote" style="margin-top:14px;"></div>
  </div>
  </div>
  <div id="tabViewGuide" style="display:none;"></div>
</div>
<div id="boardPrintReport" aria-hidden="true"></div>

<script>
const DATA = {data_json_str};

const fmt = (n, d=2) => Number(n).toLocaleString('tr-TR', {{ minimumFractionDigits: d, maximumFractionDigits: d }});
const fmtSigned = (n, d=2, suffix='') => `${{n >= 0 ? '+' : ''}}${{fmt(n, d)}}${{suffix}}`;

const SERIES_META = [
  {{ key: 'usd_try', label: 'USD/TRY Kuru', color: '#5b9cf6', suffix: ' ₺', min: 15, visible: true }},
  {{ key: 'commercial_loan_rate', label: 'Ticari Kredi Faizi', color: '#ff9800', suffix: '%', min: 10, visible: true }},
  {{ key: 'gross_margin_pct', label: 'Brüt Kâr Marjı', color: '#089981', suffix: '%', min: 15, visible: true }},
  {{ key: 'dso_days', label: 'Tahsilat Vadesi (DSO)', color: '#ab47bc', suffix: ' gün', min: 55, visible: true }},
  {{ key: 'yi_ufe_yoy_pct', label: 'Yİ-ÜFE (Yıllık %)', color: '#f23645', suffix: '%', visible: false }},
  {{ key: 'yi_ufe_chem_yoy_pct', label: 'Kimya Yİ-ÜFE (Yıllık %)', color: '#ec407a', suffix: '%', visible: false }},
  {{ key: 'kko_rate', label: 'Kapasite Kullanımı (KKO)', color: '#26c6da', suffix: '%', visible: false }},
  {{ key: 'rkge_index', label: 'Reel Kesim Güven (RKGE)', color: '#66bb6a', suffix: '', visible: false }},
  {{ key: 'sue_chem_index', label: 'Kimya Sanayi Üretimi (C20)', color: '#ffa726', suffix: '', visible: false }},
];

const INDUSTRY_PROFILES = {{
  kimya: {{
    key: 'kimya', name: 'B2B Kimya', badge: 'NACE C20', importShare: 72, exportShare: 15, creditShare: 55,
    ufeMomKey: 'yi_ufe_chem_mom_pct', ufeYoyKey: 'yi_ufe_chem_yoy_pct', sueKey: 'sue_chem_index', sueLabel: 'KİMYA SÜE',
    customerSegments: [
      {{ name: 'A — Büyük Sanayi / OEM Hesaplar', share: 0.44, dsoOff: 16, gmOff: -2.2, passFactor: 0.85, action: 'DBS geçişi + 7–14 gün kur eskalasyonu' }},
      {{ name: 'B — Orta Ölçekli Üreticiler', share: 0.31, dsoOff: -4, gmOff: 0.8, passFactor: 1.00, action: '%2–3 peşin iskonto & kademeli vade kısaltma' }},
      {{ name: 'C — Bölgesel Dağıtıcı & KOBİ', share: 0.15, dsoOff: -24, gmOff: 3.4, passFactor: 1.10, action: 'Kredi limiti kontrolü + hızlı tahsilat koruma' }},
      {{ name: 'İhracat / Döviz Endeksli Müşteriler', share: 0.10, dsoOff: -26, gmOff: 2.6, passFactor: 1.35, action: 'Öncelikli büyüme & doğal FX hedge payını artır' }},
    ],
    productSegments: [
      {{ name: 'Temel Solventler & Emtia Kimyasallar', share: 0.36, importShare: 0.85, gmOff: -4.5, dsoOff: 8, action: 'Fiyat revizyonunu haftalığa çek; düşük marjlı vadeyi kısalt' }},
      {{ name: 'Polimerler & Reçineler', share: 0.30, importShare: 0.75, gmOff: -0.5, dsoOff: 4, action: 'USD/EUR (%60/%40) eskalasyon + %50 forward hedge' }},
      {{ name: 'Özel Katkılar & Formülasyonlar', share: 0.22, importShare: 0.58, gmOff: 5.5, dsoOff: -10, action: 'Satış ekibi prim ağırlığını bu yüksek marjlı gruba kaydır' }},
      {{ name: 'Yüzey İşlem & Teknik Kimyasallar', share: 0.12, importShare: 0.48, gmOff: 4.8, dsoOff: -14, action: 'Çapraz satış ve uzun dönemli teknik hizmet sözleşmesi' }},
    ],
  }},
  genel: {{
    key: 'genel', name: 'Genel Sanayi / B2B', badge: 'Genel EVDS', importShare: 55, exportShare: 20, creditShare: 50,
    ufeMomKey: 'yi_ufe_mom_pct', ufeYoyKey: 'yi_ufe_yoy_pct', sueKey: 'sue_total_index', sueLabel: 'SANAYİ SÜE',
    customerSegments: [
      {{ name: 'A — Kurumsal & Ana Hesaplar', share: 0.45, dsoOff: 14, gmOff: -1.8, passFactor: 0.90, action: 'DBS + endeksli fiyat revizyon maddesi' }},
      {{ name: 'B — Orta Ölçekli B2B Müşteriler', share: 0.30, dsoOff: -3, gmOff: 0.7, passFactor: 1.00, action: 'Erken ödeme iskontosu & vade disiplini' }},
      {{ name: 'C — KOBİ & Bayi Kanalı', share: 0.15, dsoOff: -18, gmOff: 2.5, passFactor: 1.08, action: 'Teminat/limit takibi ve peşin satış teşviki' }},
      {{ name: 'İhracat / Dövizli Hesaplar', share: 0.10, dsoOff: -20, gmOff: 2.2, passFactor: 1.35, action: 'Doğal FX hedge payını büyüt' }},
    ],
    productSegments: [
      {{ name: 'Standart Seri Üretim Ürünleri', share: 0.40, importShare: 0.62, gmOff: -3.0, dsoOff: 6, action: 'Maliyet geçişkenliğini kısalt ve stok devrini hızlandır' }},
      {{ name: 'Yarı Mamul & Endüstriyel Bileşenler', share: 0.30, importShare: 0.55, gmOff: 0.5, dsoOff: 2, action: 'Sözleşme bazlı kur/Yİ-ÜFE eskalasyonu uygula' }},
      {{ name: 'Katma Değerli Özel Çözümler', share: 0.20, importShare: 0.42, gmOff: 4.5, dsoOff: -8, action: 'Satış primini bu yüksek marjlı segmente yönlendir' }},
      {{ name: 'Servis, Yedek Parça & Bakım', share: 0.10, importShare: 0.35, gmOff: 6.0, dsoOff: -15, action: 'Yıllık bakım/servis abonelikleriyle nakit akışı sabitle' }},
    ],
  }},
  otomotiv: {{
    key: 'otomotiv', name: 'Otomotiv Yan Sanayi', badge: 'NACE C29', importShare: 62, exportShare: 45, creditShare: 50,
    ufeMomKey: 'yi_ufe_c29_mom_pct', ufeYoyKey: 'yi_ufe_c29_yoy_pct', sueKey: 'sue_c29_index', sueLabel: 'OTO SÜE (C29)',
    customerSegments: [
      {{ name: 'Yurt İçi OEM & Ana Sanayi', share: 0.35, dsoOff: 15, gmOff: -2.0, passFactor: 0.95, action: 'EUR endeksli fiyat + tedarikçi finansmanı (SCF)' }},
      {{ name: 'İhracat Tier-1 / AB OEM', share: 0.45, dsoOff: -8, gmOff: 1.5, passFactor: 1.35, action: 'Doğal EUR hedge koru; navlun ve enerji eskalasyonu ekle' }},
      {{ name: 'Yedek Parça (Aftermarket) Yurt İçi', share: 0.15, dsoOff: -12, gmOff: 3.8, passFactor: 1.05, action: 'Yüksek marjlı aftermarket payını büyüt' }},
      {{ name: 'Özel Proje & Kalıp Müşterileri', share: 0.05, dsoOff: -20, gmOff: 4.5, passFactor: 1.10, action: 'Kalıp/proje başlangıcında %40 avans şartı koru' }},
    ],
    productSegments: [
      {{ name: 'Metal & Şasi Parçaları', share: 0.35, importShare: 0.68, gmOff: -2.2, dsoOff: 5, action: 'Sac/çelik endeksli çeyreklik fiyat güncellemesi' }},
      {{ name: 'Plastik, Kauçuk & Trim Sistemleri', share: 0.30, importShare: 0.65, gmOff: -0.5, dsoOff: 2, action: 'Polimer kur geçişkenliğini aylık revizyona bağla' }},
      {{ name: 'Elektrik / Elektronik Alt Montaj', share: 0.20, importShare: 0.72, gmOff: 2.8, dsoOff: -4, action: 'Yarı iletken/komponent stok tamponunu optimize et' }},
      {{ name: 'Yüksek Hassasiyetli Talaşlı İmalat', share: 0.15, importShare: 0.45, gmOff: 4.2, dsoOff: -8, action: 'Kapasiteyi yüksek katma değerli ihracat siparişlerine ayır' }},
    ],
  }},
  tekstil: {{
    key: 'tekstil', name: 'Tekstil & Hazır Giyim', badge: 'NACE C13', importShare: 48, exportShare: 55, creditShare: 60,
    ufeMomKey: 'yi_ufe_c13_mom_pct', ufeYoyKey: 'yi_ufe_c13_yoy_pct', sueKey: 'sue_c13_index', sueLabel: 'TEKSTİL SÜE',
    customerSegments: [
      {{ name: 'Avrupa / Global İhracat Markaları', share: 0.55, dsoOff: -10, gmOff: 1.2, passFactor: 1.35, action: 'EUR/USD fiyatlama + TL işçilik enflasyonu farkını izle' }},
      {{ name: 'Yurt İçi Perakende Zincirleri', share: 0.25, dsoOff: 22, gmOff: -1.8, passFactor: 0.80, action: 'Çek vadelerini kısalt; DBS ve faktoring maliyeti yansıt' }},
      {{ name: 'Toptan & Merter / Laleli Kanalı', share: 0.12, dsoOff: 8, gmOff: 0.8, passFactor: 0.95, action: 'Kredi sigortası ve peşinat oranını artır' }},
      {{ name: 'Teknik Tekstil & Kurumsal', share: 0.08, dsoOff: -14, gmOff: 4.0, passFactor: 1.15, action: 'Yüksek marjlı teknik kumaş portföyünü genişlet' }},
    ],
    productSegments: [
      {{ name: 'Temel İplik & Ham Kumaş', share: 0.35, importShare: 0.60, gmOff: -3.2, dsoOff: 8, action: 'Pamuk/elyaf vadeli alım + stok devir hızını artır' }},
      {{ name: 'Boyalı & Apreli Kumaş', share: 0.30, importShare: 0.48, gmOff: 0.6, dsoOff: 2, action: 'Enerji ve kimyasal maliyet artışlarını fiyata yansıt' }},
      {{ name: 'Hazır Giyim / Konfeksiyon İhracat', share: 0.25, importShare: 0.35, gmOff: 2.2, dsoOff: -6, action: 'İşçilik (TÜFE) baskısına karşı verimlilik ve tasarım primi' }},
      {{ name: 'Teknik & Fonksiyonel Tekstil', share: 0.10, importShare: 0.45, gmOff: 5.5, dsoOff: -10, action: 'Niş ürünlerde uzun vadeli EUR sözleşmeler kur' }},
    ],
  }},
  gida: {{
    key: 'gida', name: 'Gıda & İçecek', badge: 'NACE C10', importShare: 35, exportShare: 15, creditShare: 45,
    ufeMomKey: 'yi_ufe_c10_mom_pct', ufeYoyKey: 'yi_ufe_c10_yoy_pct', sueKey: 'sue_c10_index', sueLabel: 'GIDA SÜE (C10)',
    customerSegments: [
      {{ name: 'Ulusal Organize Zincir Marketler', share: 0.42, dsoOff: 18, gmOff: -2.4, passFactor: 0.78, action: 'Listeleme/raf vadesini optimize et; promosyon marjını koru' }},
      {{ name: 'Bölgesel Distribütörler & Toptan', share: 0.28, dsoOff: -6, gmOff: 0.8, passFactor: 0.95, action: 'DBS ile vade disiplini + erken ödeme iskontosu' }},
      {{ name: 'HORECA & Ev Dışı Tüketim', share: 0.15, dsoOff: -14, gmOff: 2.6, passFactor: 1.05, action: 'Hızlı tahsilatlı paket ürün karmasını büyüt' }},
      {{ name: 'İhracat & Private Label', share: 0.15, dsoOff: -18, gmOff: 2.0, passFactor: 1.30, action: 'Dövizli ihracat payıyla ambalaj/hammadde kur riskini dengele' }},
    ],
    productSegments: [
      {{ name: 'Temel Tüketim & Emtia Gıda', share: 0.40, importShare: 0.38, gmOff: -3.0, dsoOff: 4, action: 'Tarımsal hammadde alımlarında sezonluk stok planı yap' }},
      {{ name: 'Ambalajlı Markalı Ürünler', share: 0.32, importShare: 0.35, gmOff: 1.8, dsoOff: -2, action: 'Gramaj/fiyat mimarisi ile enflasyon geçişkenliğini koru' }},
      {{ name: 'Katma Değerli / Fonksiyonel Gıda', share: 0.18, importShare: 0.30, gmOff: 4.8, dsoOff: -8, action: 'Yüksek marjlı SKU’lara pazarlama ağırlığı ver' }},
      {{ name: 'Endüstriyel B2B Gıda Girdileri', share: 0.10, importShare: 0.42, gmOff: 1.2, dsoOff: -4, action: 'Hammadde endeksli aylık fiyat formülü uygula' }},
    ],
  }},
  metal: {{
    key: 'metal', name: 'Metal & Makine', badge: 'NACE C24/C28', importShare: 65, exportShare: 30, creditShare: 55,
    ufeMomKey: 'yi_ufe_c24_mom_pct', ufeYoyKey: 'yi_ufe_c24_yoy_pct', sueKey: 'sue_c24_index', sueLabel: 'METAL SÜE',
    customerSegments: [
      {{ name: 'Büyük İnşaat & Altyapı Müteahhitleri', share: 0.35, dsoOff: 24, gmOff: -2.0, passFactor: 0.85, action: 'Teminat mektubu / DBS zorunluluğu ve hakediş takibi' }},
      {{ name: 'Sanayi & Makine Üreticileri', share: 0.35, dsoOff: 4, gmOff: 0.5, passFactor: 1.00, action: 'LME/HRC endeksli fiyatlama + sipariş avansı' }},
      {{ name: 'İhracat Proje & Ekipman', share: 0.22, dsoOff: -16, gmOff: 2.8, passFactor: 1.35, action: 'Akreditifli/dövizli proje teslimatlarını büyüt' }},
      {{ name: 'Servis & Yedek Parça', share: 0.08, dsoOff: -22, gmOff: 5.5, passFactor: 1.15, action: 'Yüksek marjlı yedek parça nakit akışını genişlet' }},
    ],
    productSegments: [
      {{ name: 'Yassı / Uzun Metal & Profil', share: 0.40, importShare: 0.78, gmOff: -3.5, dsoOff: 10, action: 'Stok kur riskine karşı back-to-back sipariş ve hedge' }},
      {{ name: 'Çelik Konstrüksiyon & Yarı Mamul', share: 0.25, importShare: 0.62, gmOff: 0.4, dsoOff: 4, action: 'Proje bazlı %30 peşinat + kur farkı maddesi' }},
      {{ name: 'Endüstriyel Makine & Hatlar', share: 0.25, importShare: 0.55, gmOff: 3.6, dsoOff: -6, action: 'Eximbank / döviz bazlı uzun vadeli proje finansmanı' }},
      {{ name: 'Otomasyon & Teknik Servis', share: 0.10, importShare: 0.45, gmOff: 6.2, dsoOff: -14, action: 'Periyodik bakım sözleşmeleriyle nakit istikrarı sağla' }},
    ],
  }},
  toptan: {{
    key: 'toptan', name: 'Toptan Ticaret & Dağıtım', badge: 'Genel EVDS', importShare: 50, exportShare: 5, creditShare: 65,
    ufeMomKey: 'yi_ufe_mom_pct', ufeYoyKey: 'yi_ufe_yoy_pct', sueKey: 'sue_total_index', sueLabel: 'SANAYİ SÜE',
    customerSegments: [
      {{ name: 'Büyük Bayiler & Zincir Noktalar', share: 0.42, dsoOff: 18, gmOff: -2.5, passFactor: 0.85, action: 'DBS limiti bağla; vade aşımında otomatik fiyat farkı uygula' }},
      {{ name: 'Bölgesel Toptancılar', share: 0.30, dsoOff: 2, gmOff: 0.4, passFactor: 0.98, action: 'Kademeli erken ödeme iskontosu ile nakit döngüsünü kısalt' }},
      {{ name: 'Bağımsız Perakende & KOBİ', share: 0.23, dsoOff: -16, gmOff: 3.2, passFactor: 1.08, action: 'Kredi kartı / DBS tahsilatıyla risk primini koru' }},
      {{ name: 'Kurumsal / İhracat Tedarik', share: 0.05, dsoOff: -18, gmOff: 2.0, passFactor: 1.25, action: 'Dövizli kurumsal tedarik kontratlarını artır' }},
    ],
    productSegments: [
      {{ name: 'Yüksek Devirli İthal Dağıtım Ürünleri', share: 0.45, importShare: 0.82, gmOff: -2.8, dsoOff: 6, action: 'Fiyat listesini döviz bazlı günlük güncelle' }},
      {{ name: 'Yerli Marka Dağıtım Portföyü', share: 0.30, importShare: 0.25, gmOff: 0.8, dsoOff: 0, action: 'Tedarikçi vadesi (DPO) ile müşteri vadesini (DSO) eşleştir' }},
      {{ name: 'Özel Marka (Private Label) Ürünler', share: 0.15, importShare: 0.40, gmOff: 4.2, dsoOff: -6, action: 'Yüksek marjlı özel marka payını büyüt' }},
      {{ name: 'Lojistik & Katma Değerli Hizmetler', share: 0.10, importShare: 0.15, gmOff: 5.0, dsoOff: -12, action: 'Teslimat ve depolama hizmetlerini ayrı fiyatla' }},
    ],
  }},
}};

let ACTIVE_INDUSTRY_KEY = 'kimya';
let ACCOUNTING_BASIS = 'nominal';
let LAST_PARSED_ERP_ROWS = null;
let LAST_PARSED_ERP_META = null;
let IS_CUSTOM_COMPANY = false;
let CUSTOM_ROW_COUNT = 0;
const DEFAULT_BASE_REV = DATA.base_params.base_rev || 190.13;
let ACTIVE_DEFAULT_OPEN_FX = 5.0;
let ACTIVE_DEFAULT_DA = DATA.base_params.base_da || 3.8;
let CUSTOM_OLS_STATUS = null;

function getActiveProfile() {{
  return INDUSTRY_PROFILES[ACTIVE_INDUSTRY_KEY] || INDUSTRY_PROFILES.kimya;
}}

function resolveSectorSeries(profile) {{
  const sample = (DATA.timeseries && DATA.timeseries[0]) || {{}};
  const ufeMomKey = (profile.ufeMomKey in sample) ? profile.ufeMomKey : (('yi_ufe_mom_pct' in sample) ? 'yi_ufe_mom_pct' : 'yi_ufe_chem_mom_pct');
  const ufeYoyKey = (profile.ufeYoyKey in sample) ? profile.ufeYoyKey : 'yi_ufe_yoy_pct';
  const sueKey = (profile.sueKey in sample) ? profile.sueKey : 'sue_total_index';
  const sueLabel = (profile.sueKey in sample) ? profile.sueLabel : 'SANAYİ SÜE';
  return {{ ufeMomKey, ufeYoyKey, sueKey, sueLabel }};
}}

function setAccountingBasis(basis) {{
  ACCOUNTING_BASIS = basis === 'tms29_vuk' ? 'tms29_vuk' : 'nominal';
  const isTms = ACCOUNTING_BASIS === 'tms29_vuk';
  document.getElementById('btnBasisNominal')?.classList.toggle('active', !isTms);
  document.getElementById('btnBasisTms29')?.classList.toggle('active', isTms);
  document.getElementById('tms29NoticeBar')?.classList.toggle('open', isTms);
  const chk = document.getElementById('chkMapperTms29');
  if (chk) chk.checked = isTms;
  if (IS_CUSTOM_COMPANY && LAST_PARSED_ERP_ROWS) {{
    reestimateCustomOls(LAST_PARSED_ERP_ROWS);
  }}
  BASE_SIM = computeScenario(0, 0, 0, 55, 0, 0);
  initHeaderAndAgent();
  recalculate();
}}

function onIndustryProfileChange(skipResetSegments=false) {{
  const sel = document.getElementById('selIndustryProfile');
  const key = sel ? sel.value : 'kimya';
  ACTIVE_INDUSTRY_KEY = INDUSTRY_PROFILES[key] ? key : 'kimya';
  const prof = getActiveProfile();
  document.getElementById('slImportShare').value = prof.importShare;
  document.getElementById('slExportShare').value = prof.exportShare;
  document.getElementById('slCreditShare').value = prof.creditShare;
  if (!skipResetSegments) {{
    CUSTOMER_SEGMENTS = prof.customerSegments.map(s => ({{ ...s }}));
    PRODUCT_SEGMENTS = prof.productSegments.map(s => ({{ ...s }}));
  }}
  if (IS_CUSTOM_COMPANY && LAST_PARSED_ERP_ROWS) {{
    reestimateCustomOls(LAST_PARSED_ERP_ROWS);
  }}
  initHeaderAndAgent();
  onCfoParamChange();
}}

function isDefaultCfoParams() {{
  const cfo = getCfoParams();
  return ACTIVE_INDUSTRY_KEY === 'kimya'
    && ACCOUNTING_BASIS === 'nominal'
    && Math.round(cfo.importShare * 100) === 72
    && Math.round(cfo.creditShare * 100) === 55
    && cfo.nwcMonths === 3
    && Math.abs(cfo.openFxUsd - ACTIVE_DEFAULT_OPEN_FX) < 0.01
    && Math.abs(cfo.daMonthly - ACTIVE_DEFAULT_DA) < 0.05
    && Math.abs(cfo.fixedDebtInt) < 0.01
    && Math.round(cfo.exportShare * 100) === 15
    && Math.round(cfo.fxHedgeRatio * 100) === 0;
}}

function renderMethodologyNote() {{
  const el = document.getElementById('methodologyNote');
  if (!el) return;
  const prof = getActiveProfile();
  const sec = resolveSectorSeries(prof);
  const models = DATA.stress?.econometric_models || {{}};
  const dsoM = models.dso_model || {{}};
  const diffM = models.dso_first_diff_check || {{}};
  const gmM = models.gross_margin_model || {{}};
  const volM = models.sales_volume_model || {{}};
  const r2Dso = dsoM.r_squared ?? dsoM.r2 ?? 0.93;
  const dwDso = dsoM.durbin_watson ?? 1.69;
  const r2Gm = gmM.r_squared ?? gmM.r2 ?? 0.43;
  const r2Vol = volM.r_squared ?? volM.r2 ?? 0.15;
  const diffCoef = diffM.coefficients?.loan_rate_lag1_diff;
  const diffP = diffM.p_values?.loan_rate_lag1_diff;
  const filteredDso = (dsoM.filtered_out_features || []).join(', ') || 'yok';
  const diffTxt = (diffCoef !== undefined && !isNaN(diffCoef))
    ? ` · 1. Fark sağlaması (ΔDSO/ΔFaiz<sub>t-1</sub>): <strong>+${{fmt(diffCoef, 2)}}</strong> (p=${{fmt(diffP ?? 0, 3)}})`
    : '';
  const tmsNote = ACCOUNTING_BASIS === 'tms29_vuk'
    ? ` <span class="warn"><strong>TMS 29 / VUK Modu:</strong> Çifte enflasyon sayımını önlemek için yerel Yİ-ÜFE/TÜFE şoku sıfırlandı, reel kur şoku (Kur − Yİ-ÜFE) uygulandı ve OLS regresyonlarından enflasyon serileri çıkarıldı.</span>`
    : '';
  let customOlsTxt = '';
  if (CUSTOM_OLS_STATUS?.mode === 'reestimated') {{
    customOlsTxt = ` <span class="pos"><strong>Tarayıcı İçi Canlı OLS Aktif:</strong> Yüklenen ERP verisinden eşleşen ${{CUSTOM_OLS_STATUS.n}} ay üzerinden Newey-West HAC katsayıları (<code>${{sec.ufeMomKey}}</code> / <code>${{sec.sueKey}}</code>) yeniden tahmin edildi.</span>`;
  }} else if (CUSTOM_OLS_STATUS?.mode === 'sector_default') {{
    customOlsTxt = ` <span class="warn"><strong>Uyarı:</strong> Eşleşen ay sayısı (${{CUSTOM_OLS_STATUS.n}} &lt; 12) yetersiz olduğundan sektör bazlı DSO/hacim katsayıları korundu.</span>`;
  }}
  el.innerHTML = `<strong>Ekonometri &amp; Muhasebe Metodolojisi (${{prof.name}} · ${{prof.badge}}):</strong> Katsayılar <strong>Newey-West (HAC) dirençli standart hatalar</strong> ve kesin <strong>Student-t</strong> dağılımıyla tahmin edilir; <strong>p &gt; 0,10</strong> olan anlamsız değişkenler (DSO filtrelenen: <code>${{filteredDso}}</code>) stres simülasyonuna sıfır ağırlıkla alınır. DSO seviye uyumu <strong>R² = ${{fmt(r2Dso, 2)}}</strong> (DW = ${{fmt(dwDso, 2)}})${{diffTxt}}. Brüt marj (<strong>R² = ${{fmt(r2Gm, 2)}}</strong>) ve satış hacmi (KKO/RKGE/${{sec.sueLabel}}, <strong>R² = ${{fmt(r2Vol, 2)}}</strong>) için kara kutu tahmin yerine <strong>yapısal muhasebe kimlikleri</strong> kullanılır.${{customOlsTxt}}${{tmsNote}}<br/><strong>Muhasebe Notları:</strong> (1) Brüt kâr marjı <strong>yenileme maliyeti (replacement cost)</strong> bazlıdır; gerçek bilançoda FIFO stoklar nedeniyle kur şokunun ilk ayında kâğıt üstü stok kârı oluşabilir, ancak marj aşınması stok yenilenirken nakde yansır. (2) <strong>D&amp;A</strong> yalnızca EBIT ve çeyreklik %22 kurumlar vergisi kalkanını etkiler, nakit akışından (OCF) düşülmez. (3) Bilanço kur farkı <strong>tek seferlik stok</strong> etkisidir; aylık EBT akışına eklenmez, <strong>Çeyreklik Net EBT (3 Ay Akış + Kur Farkı)</strong> satırında ayrı izlenir.`;
}}

function renderAgentSection() {{
  const summaryBox = document.getElementById('agentSummaryBox');
  const tbody = document.getElementById('actionPlanBody');
  const pill = document.getElementById('agentModePill');
  if (!summaryBox || !tbody) return;

  const useDynamic = IS_CUSTOM_COMPANY || !isDefaultCfoParams();
  if (!useDynamic) {{
    const commentary = DATA.agent.cfo_commentary || DATA.agent.executive_summary;
    const modeRaw = DATA.agent.cfo_commentary_mode || '';
    const modeLabel = modeRaw.startsWith('gemini_live:')
      ? `Canlı AI Yorumu (${{modeRaw.replace('gemini_live:', '')}})`
      : 'Yapılandırılmış CFO Özeti';
    if (pill) {{
      pill.className = 'pill pill-ORTA';
      pill.textContent = 'Canlı AI · Varsayılan Şirket';
    }}
    summaryBox.innerHTML =
      `<div style="font-size:0.76rem;color:var(--accent);font-weight:700;margin-bottom:8px;text-transform:uppercase;">${{modeLabel}}</div><div>${{commentary}}</div>`;

    tbody.innerHTML = DATA.agent.action_plan_30_60_90.map(a => `
      <tr>
        <td style="white-space:nowrap;font-weight:600;">${{a.horizon}}</td>
        <td><span class="pill ${{a.priority === 'P1' ? 'pill-KRİTİK' : 'pill-ORTA'}}">${{a.priority}}</span></td>
        <td style="white-space:nowrap;">${{a.owner}}</td>
        <td>${{a.action}}</td>
        <td class="pos" style="font-weight:600;">${{a.expected_impact}}</td>
      </tr>
    `).join('');
    renderMethodologyNote();
    return;
  }}

  const cfo = getCfoParams();
  const baseC = computeScenario(20, 10, 6.5, 55, 0, 0);
  const passSim = computeScenario(20, 10, 6.5, 75, 0, 0);
  const dsoSim = computeScenario(20, 10, 6.5, 55, -15, 0);

  const passCashGain = Math.max(passSim.ocf - baseC.ocf, 0);
  const passGmGain = passSim.gmPct - baseC.gmPct;
  const dsoCashGain = Math.max(dsoSim.ocf - baseC.ocf, 0);
  const dsoNwcRelease = Math.max(baseC.nwc - dsoSim.nwc, 0);

  const loanRateC = Math.max(DATA.base_params.base_loan_rate + 10.0, 10.0);
  const scNwcRelease = (baseC.cogs / 30.0) * 12.0; // +7g DPO / -5g DIO = 12 gün COGS NWC rahatlaması
  const scCashGain = (scNwcRelease / cfo.nwcMonths) + scNwcRelease * cfo.creditShare * ((loanRateC / 100.0) / 12.0);
  const hedgeCashGain = (DATA.base_params.base_cogs * cfo.importShare * 0.20 * 0.50) * 0.345; // %50 forward hedge net aylık koruma

  const totalGain = passCashGain + dsoCashGain + scCashGain + hedgeCashGain;
  const postActionOcf = baseC.ocf + totalGain;
  const sevC = getSeverityOf(baseC);

  if (pill) {{
    pill.className = 'pill pill-DÜŞÜK';
    pill.textContent = IS_CUSTOM_COMPANY ? 'Dinamik CFO · Yüklenen ERP' : 'Dinamik CFO · Özel Bilanço';
  }}

  const srcName = (DATA.summary.company_data_source || '').replace(/^tarayici_csv:/, '');
  const dynSummary = `Aktif şirket profili (${{escapeHtml(srcName)}}) ve güncel bilanço varsayımları (%${{Math.round(cfo.importShare * 100)}} ithal girdi, %${{Math.round(cfo.creditShare * 100)}} NWC kredi fonlaması, ${{fmt(cfo.openFxUsd, 1)}} M$ açık FX) altında Kombine Stres (Kur +%20 &amp; Faiz +10 puan) senaryosu <strong>${{sevC}}</strong> risk üretiyor: aylık işletme nakit akışı <strong>${{fmt(baseC.ocf, 2)}} M₺</strong> seviyesine gerilerken DSO <strong>${{fmt(baseC.dso, 1)}} güne</strong>, NWC ise <strong>${{fmt(baseC.nwc, 1)}} M₺</strong>’ye çıkıyor. Aşağıdaki 4 kaldıraçlı 90 günlük paket eşzamanlı uygulandığında aylık <strong>+${{fmt(totalGain, 2)}} M₺</strong> nakit kazanımı sağlanarak stres altındaki nakit akışı <strong>${{fmtSigned(postActionOcf, 2, ' M₺/ay')}}</strong> düzeyine taşınıyor.`;

  summaryBox.innerHTML =
    `<div style="font-size:0.76rem;color:var(--green);font-weight:700;margin-bottom:8px;text-transform:uppercase;">Dinamik CFO Motoru — Yüklenen Şirket &amp; Bilanço Parametrelerine Göre Anlık Hesaplandı</div><div>${{dynSummary}}</div>`;

  const dynPlan = [
    {{
      horizon: '0–30 Gün',
      priority: 'P1',
      owner: 'Satış Direktörü & CFO',
      action: 'B2B sözleşmelerde kur geçişkenliğini %55’ten %75’e çıkarın; haftalık/döviz endeksli fiyat revizyonuna geçin.',
      impact: `+${{fmt(passCashGain, 2)}} M₺/ay nakit · Brüt marj +${{fmt(passGmGain, 1)}} puan`
    }},
    {{
      horizon: '0–30 Gün',
      priority: 'P1',
      owner: 'CFO & Finans',
      action: 'A-OEM hesaplarda DBS geçişi ve %2–3 peşin iskontoyla ortalama DSO vadesini 15 gün kısaltın.',
      impact: `${{fmt(dsoNwcRelease, 1)}} M₺ NWC serbest · +${{fmt(dsoCashGain, 2)}} M₺/ay nakit`
    }},
    {{
      horizon: '31–60 Gün',
      priority: 'P2',
      owner: 'Hazine & CFO',
      action: `İthal hammadde (%${{Math.round(cfo.importShare * 100)}} COGS) ve ${{fmt(cfo.openFxUsd, 1)}} M$ açık döviz pozisyonu için %50 kademeli FX forward hedge kurun.`,
      impact: `+${{fmt(hedgeCashGain, 2)}} M₺/ay maliyet koruması`
    }},
    {{
      horizon: '61–90 Gün',
      priority: 'P2',
      owner: 'Tedarik & Operasyon',
      action: 'Tedarikçi vadesinde +7 gün (DPO) uzama ve yavaş dönen kimyasal stoklarda -5 gün (DIO) optimizasyon sağlayın.',
      impact: `${{fmt(scNwcRelease, 1)}} M₺ NWC serbest · +${{fmt(scCashGain, 2)}} M₺/ay nakit`
    }}
  ];

  tbody.innerHTML = dynPlan.map(a => `
    <tr>
      <td style="white-space:nowrap;font-weight:600;">${{a.horizon}}</td>
      <td><span class="pill ${{a.priority === 'P1' ? 'pill-KRİTİK' : 'pill-ORTA'}}">${{a.priority}}</span></td>
      <td style="white-space:nowrap;">${{a.owner}}</td>
      <td>${{a.action}}</td>
      <td class="pos" style="font-weight:600;">${{a.impact}}</td>
    </tr>
  `).join('');
  renderMethodologyNote();
}}

function renderTickerBar() {{
  const bar = document.getElementById('tvTickerBar');
  if (!bar) return;
  const ts = DATA.timeseries || [];
  const last = ts[ts.length - 1] || DATA.summary.latest_month_snapshot || {{}};
  const prev = ts[ts.length - 2] || last;
  const pctDiff = (a, b) => (b && b !== 0) ? ((a - b) / b) * 100.0 : 0;
  const ppDiff = (a, b) => (a ?? 0) - (b ?? 0);
  const chgBadge = (val, suffix, invertGood=false) => {{
    if (Math.abs(val) < 0.01) return `<span class="tv-tick-chg" style="color:var(--muted);">0,0${{suffix}}</span>`;
    const good = invertGood ? val < 0 : val > 0;
    const cls = good ? 'pos' : 'neg';
    const arrow = val > 0 ? '▲' : '▼';
    return `<span class="tv-tick-chg ${{cls}}">${{arrow}} ${{fmt(Math.abs(val), 1)}}${{suffix}}</span>`;
  }};
  const usd = last.usd_try ?? 0;
  const eur = last.eur_try ?? 0;
  const pol = last.policy_rate ?? 0;
  const loan = last.commercial_loan_rate ?? DATA.base_params.base_loan_rate ?? 0;
  const ufe = last.yi_ufe_yoy_pct ?? DATA.summary.latest_month_snapshot?.yi_ufe_yoy_pct ?? null;
  const kko = last.kko_rate ?? DATA.summary.latest_month_snapshot?.kko_rate ?? null;
  const rkge = last.rkge_index ?? DATA.summary.latest_month_snapshot?.rkge_index ?? null;
  const prof = getActiveProfile();
  const sec = resolveSectorSeries(prof);
  const sueVal = last[sec.sueKey] ?? DATA.summary.latest_month_snapshot?.[sec.sueKey] ?? last.sue_total_index ?? null;
  const prevSueVal = prev[sec.sueKey] ?? sueVal;
  const rawSrc = (DATA.summary.company_data_source || '').replace(/^tarayici_(csv|erp):/, '');
  const srcShort = IS_CUSTOM_COMPANY ? escapeHtml(rawSrc) : `${{prof.name}} (${{prof.badge}})`;
  const extraTicks = [
    ufe !== null ? `<span class="tv-tick-sep">|</span><span class="tv-tick"><span class="tv-tick-sym">Yİ-ÜFE (YoY)</span><span class="tv-tick-val">%${{fmt(ufe, 1)}}</span>${{chgBadge(ppDiff(ufe, prev.yi_ufe_yoy_pct ?? ufe), 'p', true)}}</span>` : '',
    kko !== null ? `<span class="tv-tick-sep">|</span><span class="tv-tick"><span class="tv-tick-sym">KKO</span><span class="tv-tick-val">%${{fmt(kko, 1)}}</span>${{chgBadge(ppDiff(kko, prev.kko_rate ?? kko), 'p', false)}}</span>` : '',
    rkge !== null ? `<span class="tv-tick-sep">|</span><span class="tv-tick"><span class="tv-tick-sym">RKGE</span><span class="tv-tick-val">${{fmt(rkge, 1)}}</span>${{chgBadge(ppDiff(rkge, prev.rkge_index ?? rkge), '', false)}}</span>` : '',
    sueVal !== null ? `<span class="tv-tick-sep">|</span><span class="tv-tick"><span class="tv-tick-sym">${{sec.sueLabel}}</span><span class="tv-tick-val">${{fmt(sueVal, 1)}}</span>${{chgBadge(pctDiff(sueVal, prevSueVal), '%', false)}}</span>` : '',
  ].join('');
  const ticksHtml = `
    <span class="tv-tick"><span class="tv-tick-sym">USD/TRY</span><span class="tv-tick-val">${{fmt(usd, 2)}} ₺</span>${{chgBadge(pctDiff(usd, prev.usd_try), '%', true)}}</span>
    <span class="tv-tick-sep">|</span>
    <span class="tv-tick"><span class="tv-tick-sym">EUR/TRY</span><span class="tv-tick-val">${{fmt(eur, 2)}} ₺</span>${{chgBadge(pctDiff(eur, prev.eur_try), '%', true)}}</span>
    <span class="tv-tick-sep">|</span>
    <span class="tv-tick"><span class="tv-tick-sym">TCMB POLİTİKA</span><span class="tv-tick-val">%${{fmt(pol, 2)}}</span>${{chgBadge(ppDiff(pol, prev.policy_rate), 'p', true)}}</span>
    <span class="tv-tick-sep">|</span>
    <span class="tv-tick"><span class="tv-tick-sym">TİCARİ KREDİ</span><span class="tv-tick-val">%${{fmt(loan, 2)}}</span>${{chgBadge(ppDiff(loan, prev.commercial_loan_rate), 'p', true)}}</span>
    ${{extraTicks}}
    <span class="tv-tick-sep">|</span>
  `;
  bar.innerHTML = `
    <span class="tv-live-pill"><span class="tv-live-dot"></span>EVDS 3 CANLI</span>
    <div class="tv-ticker-viewport" title="Durdurmak için üzerine gelin">
      <div class="tv-ticker-track">
        <div class="tv-ticker-group">${{ticksHtml}}</div>
        <div class="tv-ticker-group" aria-hidden="true">${{ticksHtml}}</div>
      </div>
    </div>
    <span class="tv-tick-src">Aktif Firma: <strong>${{srcShort}}</strong></span>
  `;
}}

function initHeaderAndAgent() {{
  const s = DATA.summary;
  const prof = getActiveProfile();
  const badgeEl = document.getElementById('dataModeBadge');
  if (IS_CUSTOM_COMPANY) {{
    badgeEl.textContent = `● Özel ERP Yüklendi (${{CUSTOM_ROW_COUNT || s.rows}} ay)`;
  }} else {{
    badgeEl.textContent =
      s.data_mode === 'evds3_live' ? '● TCMB EVDS 3 Canlı Veri' : '● Offline Sentetik Mod';
  }}
  const basisTag = ACCOUNTING_BASIS === 'tms29_vuk' ? ' · TMS 29 / VUK' : '';
  document.getElementById('subtitle').textContent = IS_CUSTOM_COMPANY
    ? `${{prof.name}} · Makro Stres Testi, Nakit & Teklif Karar Terminali · Özel ERP Aktif${{basisTag}}`
    : `${{prof.name}} · Makro Stres Testi, Nakit & Teklif Karar Terminali${{basisTag}}`;
  renderTickerBar();
  renderAgentSection();
}}

function getCfoParams() {{
  const prof = getActiveProfile();
  const importShare = Number(document.getElementById('slImportShare')?.value ?? prof.importShare) / 100.0;
  const creditShare = Number(document.getElementById('slCreditShare')?.value ?? prof.creditShare) / 100.0;
  const nwcMonths = Math.max(Number(document.getElementById('slNwcMonths')?.value ?? 3), 1);
  const openFxUsd = Number(document.getElementById('slOpenFx')?.value ?? 5.0);
  const daMonthly = Number(document.getElementById('slDa')?.value ?? ACTIVE_DEFAULT_DA);
  const fixedDebtInt = Number(document.getElementById('slFixedDebtInt')?.value ?? 0.0);
  const exportShare = Number(document.getElementById('slExportShare')?.value ?? prof.exportShare) / 100.0;
  const fxHedgeRatio = Number(document.getElementById('slFxHedge')?.value ?? 0) / 100.0;
  return {{ importShare, creditShare, nwcMonths, openFxUsd, daMonthly, fixedDebtInt, exportShare, fxHedgeRatio }};
}}

function computeScenario(fxPct, ratePp, ppiPct, passPct, dsoCutDays, churnPct=0) {{
  const b = DATA.base_params;
  const cfo = getCfoParams();
  const isTms29 = ACCOUNTING_BASIS === 'tms29_vuk';
  // TMS 29 / VUK modunda yerel enflasyon cift sayilmaz; kur soku reel kur sapmasi (Kur - YI-UFE) olarak uygulanir
  const effPpiPct = isTms29 ? 0.0 : ppiPct;
  const effCpiPct = effPpiPct * 0.75;
  const effFxPct = isTms29 ? (fxPct - ppiPct) : fxPct;

  const safeBaseVol = Math.max(Number(b.base_vol) || 1.0, 1e-6);
  const safeBaseRev = Math.max(Number(b.base_rev) || 0.01, 0.01);
  const safeBaseCogs = Math.max(Number(b.base_cogs) || 0.0, 0.0);
  const safeBaseOpex = Math.max(Number(b.base_opex) || 0.0, 0.0);
  const safeBaseDso = Math.min(Math.max(Number(b.base_dso) || 85.0, 5.0), 365.0);
  const safeBaseDio = Math.min(Math.max(Number(b.base_dio) || 48.0, 0.0), 365.0);
  const safeBaseDpo = Math.min(Math.max(Number(b.base_dpo) || 48.0, 0.0), 365.0);

  const deltaVol = (Number(b.vol_rate_coef) || 0) * ratePp;
  const baseAdjustedVol = Math.max(safeBaseVol + deltaVol, safeBaseVol * 0.70);
  const simVol = Math.max(baseAdjustedVol * (1.0 - (churnPct / 100.0)), safeBaseVol * 0.45);
  const volRatio = simVol / safeBaseVol;

  const localShare = 1.0 - cfo.importShare;
  const domesticRevShare = 1.0 - cfo.exportShare;
  const effectiveFxPass = cfo.exportShare * 1.0 + domesticRevShare * (passPct / 100.0);
  const unitCogsMult = Math.max(1.0 + cfo.importShare * (effFxPct / 100.0) + localShare * (effPpiPct / 100.0), 0.1);
  const unitPriceMult = Math.max(1.0 + effectiveFxPass * (effFxPct / 100.0) + domesticRevShare * 0.15 * (effPpiPct / 100.0), 0.1);

  const rev = Math.max(safeBaseRev * volRatio * unitPriceMult, 0.01);
  const cogs = safeBaseCogs * volRatio * unitCogsMult;
  const gp = rev - cogs;
  const gmPct = (gp / rev) * 100.0;
  const opex = safeBaseOpex * Math.max(1.0 + 0.65 * (effCpiPct / 100.0) + 0.35 * (effPpiPct / 100.0), 0.1);
  const ebitda = gp - opex;
  const ebit = ebitda - cfo.daMonthly;

  const deltaDso = (Number(b.dso_rate_coef) || 0) * ratePp + (Number(b.dso_tufe_coef) || 0) * effCpiPct + (Number(b.dso_fx_coef) || 0) * effFxPct + dsoCutDays;
  const dsoMin = Math.max(5.0, Math.min(35.0, safeBaseDso * 0.4));
  const dsoMax = Math.min(365.0, Math.max(180.0, safeBaseDso + 75.0));
  const dso = Math.min(Math.max(safeBaseDso + deltaDso, dsoMin), dsoMax);
  const dio = Math.min(Math.max(safeBaseDio + 0.12 * Math.max(effFxPct, 0), 0.0), 365.0);
  const dpo = Math.min(Math.max(safeBaseDpo - 0.10 * Math.max(ratePp, 0), 0.0), 365.0);
  const ccc = dso + dio - dpo;

  const nwc = (rev / 30.0) * dso + (cogs / 30.0) * dio - (cogs / 30.0) * dpo;
  const baseNwc = (safeBaseRev / 30.0) * safeBaseDso + (safeBaseCogs / 30.0) * safeBaseDio - (safeBaseCogs / 30.0) * safeBaseDpo;

  const latestUsd = DATA.summary.latest_month_snapshot.usd_try || 50.0;
  const loanRate = Math.max((Number(b.base_loan_rate) || 45.0) + ratePp, 10.0);
  const nwcFinCost = Math.max(nwc, 0) * cfo.creditShare * ((loanRate / 100.0) / 12.0);
  const hedgedFxUsd = cfo.openFxUsd * cfo.fxHedgeRatio;
  const netOpenFxUsd = cfo.openFxUsd * (1.0 - cfo.fxHedgeRatio);
  const hedgeCarryCost = hedgedFxUsd * latestUsd * (0.035 / 12.0);
  const finCost = nwcFinCost + cfo.fixedDebtInt + hedgeCarryCost;
  const ebt = ebit - finCost;
  const nwcShock = (nwc - baseNwc) / cfo.nwcMonths;
  const ocf = ebitda - finCost - nwcShock;

  const fxBalanceImpact = -(netOpenFxUsd * latestUsd * (effFxPct / 100.0));
  const quarterlyEbtAfterFx = 3.0 * ebt + fxBalanceImpact;

  return {{
    vol: simVol, rev, cogs, gp, gmPct, ebitda, da: cfo.daMonthly, ebit,
    dso, ccc, nwc, nwcFinCost, hedgeCarryCost, finCost, ebt, ocf,
    netOpenFxUsd, effectiveFxPassPct: effectiveFxPass * 100.0,
    effFxPct, effPpiPct, isTms29,
    fxBalanceImpact, quarterlyEbtAfterFx, netAfterFx: quarterlyEbtAfterFx
  }};
}}

let BASE_SIM = computeScenario(0, 0, 0, 55, 0, 0);

function onCfoParamChange() {{
  const cfo = getCfoParams();
  const impPct = Math.round(cfo.importShare * 100);
  document.getElementById('valImportShare').textContent = `%${{impPct}}`;
  document.getElementById('valCreditShare').textContent = `%${{Math.round(cfo.creditShare * 100)}}`;
  document.getElementById('valNwcMonths').textContent = `${{cfo.nwcMonths}} ay`;
  document.getElementById('valOpenFx').textContent = `${{fmt(cfo.openFxUsd, 1)}} M$`;
  const valDaEl = document.getElementById('valDa');
  if (valDaEl) valDaEl.textContent = `${{fmt(cfo.daMonthly, 1)}} M₺/ay`;
  const valFixedEl = document.getElementById('valFixedDebtInt');
  if (valFixedEl) valFixedEl.textContent = `${{fmt(cfo.fixedDebtInt, 1)}} M₺/ay`;
  const valExpEl = document.getElementById('valExportShare');
  if (valExpEl) valExpEl.textContent = `%${{Math.round(cfo.exportShare * 100)}}`;
  const valHedgeEl = document.getElementById('valFxHedge');
  if (valHedgeEl) valHedgeEl.textContent = `%${{Math.round(cfo.fxHedgeRatio * 100)}}`;
  const hintImp = document.getElementById('hintImportSharePct');
  if (hintImp) hintImp.textContent = `%${{impPct}}`;
  BASE_SIM = computeScenario(0, 0, 0, 55, 0, 0);
  renderAgentSection();
  recalculate();
}}

function resetCfoParams() {{
  const prof = getActiveProfile();
  document.getElementById('slImportShare').value = prof.importShare;
  document.getElementById('slCreditShare').value = prof.creditShare;
  document.getElementById('slNwcMonths').value = 3;
  document.getElementById('slOpenFx').value = ACTIVE_DEFAULT_OPEN_FX;
  const slDa = document.getElementById('slDa');
  if (slDa) slDa.value = ACTIVE_DEFAULT_DA;
  const slFixed = document.getElementById('slFixedDebtInt');
  if (slFixed) slFixed.value = 0;
  const slExp = document.getElementById('slExportShare');
  if (slExp) slExp.value = prof.exportShare;
  const slHedge = document.getElementById('slFxHedge');
  if (slHedge) slHedge.value = 0;
  onCfoParamChange();
}}

function applyPreset(fx, rate, ppi, pass, dsoCut, btn) {{
  document.getElementById('slFx').value = fx;
  document.getElementById('slRate').value = rate;
  document.getElementById('slPpi').value = ppi;
  document.getElementById('slPass').value = pass;
  document.getElementById('slDsoCut').value = dsoCut;
  document.getElementById('slChurn').value = 0;
  document.querySelectorAll('.preset-btn').forEach(el => el.classList.remove('active'));
  if (btn) {{
    btn.classList.add('active');
    document.getElementById('activeScenarioLabel').textContent = `Aktif: ${{btn.dataset.name}}`;
  }}
  recalculate();
}}

function onManualSlider() {{
  document.querySelectorAll('.preset-btn').forEach(el => el.classList.remove('active'));
  document.getElementById('activeScenarioLabel').textContent = 'Aktif: Özel Simülasyon';
  recalculate();
}}

function formatDeltaText(diff, digits, suffix) {{
  if (Math.abs(diff) < 0.01) return 'Baz durum (şok yok)';
  return `Baz’a göre: ${{fmtSigned(diff, digits, suffix)}}`;
}}

function recalculate() {{
  const fx = Number(document.getElementById('slFx').value);
  const rate = Number(document.getElementById('slRate').value);
  const ppi = Number(document.getElementById('slPpi').value);
  const pass = Number(document.getElementById('slPass').value);
  const dsoCut = Number(document.getElementById('slDsoCut').value);
  const churn = Number(document.getElementById('slChurn').value);

  document.getElementById('valFx').textContent = fx === 0 ? 'Şok yok (0%)' : `${{fx > 0 ? '+' : ''}}${{fx}}%`;
  document.getElementById('valRate').textContent = rate === 0 ? 'Şok yok (0 puan)' : `${{rate > 0 ? '+' : ''}}${{rate}} puan`;
  document.getElementById('valPpi').textContent = ppi === 0 ? 'Şok yok (0%)' : `+${{ppi.toFixed(1)}}%`;
  document.getElementById('valPass').textContent = `%${{pass}}`;
  document.getElementById('valDsoCut').textContent = dsoCut === 0 ? 'Değişiklik yok' : `${{dsoCut}} gün`;
  document.getElementById('valChurn').textContent = churn === 0 ? 'Kayıp yok (%0)' : `-%${{churn}} tonaj`;

  const sim = computeScenario(fx, rate, ppi, pass, dsoCut, churn);
  const noActionSim = computeScenario(fx, rate, ppi, 55, 0, 0);
  const actionCashGain = sim.ocf - noActionSim.ocf;
  const actionBox = document.getElementById('actionImpactBox');
  if (pass > 55 || dsoCut < 0 || churn > 0) {{
    let breakEvenChurn = 0;
    for (let c = 0; c <= 40; c++) {{
      const testSim = computeScenario(fx, rate, ppi, pass, dsoCut, c);
      if (testSim.ebitda >= noActionSim.ebitda) breakEvenChurn = c;
    }}
    actionBox.style.display = 'block';
    const churnTxt = churn > 0 ? ` (-%${{churn}} hacim kaybı dahil)` : '';
    const beTxt = (pass > 55 || dsoCut < 0) ? ` <br/><span>FAVÖK başabaş hacim kaybı toleransı: <strong>%${{breakEvenChurn}}</strong>.</span>` : '';
    actionBox.innerHTML = `<strong>Karşı Aksiyon Kazanımı${{churnTxt}}:</strong> Seçtiğiniz fiyatlama (%${{pass}}) ve DSO (${{dsoCut}} gün) aksiyonları, aynı stres şoku altında aylık nakit akışını <strong>${{fmtSigned(actionCashGain, 2, ' M₺')}}</strong> etkiliyor.${{beTxt}}`;
  }} else {{
    actionBox.style.display = 'none';
  }}

  const latest = DATA.summary.latest_month_snapshot;
  const cfo = getCfoParams();
  const sev = getSeverityOf(sim);
  const badge = document.getElementById('liveSeverityBadge');
  badge.className = `pill pill-${{sev}}`;
  badge.textContent = sev;

  const cfoStrip = document.getElementById('cfoLiveImpactStrip');
  if (cfoStrip) {{
    const nwcMonthly = (sim.nwc - BASE_SIM.nwc) / cfo.nwcMonths;
    const zeroShockNote = (fx === 0 && rate === 0 && ppi === 0)
      ? ' · <em>Baz Senaryo (0 şok) seçili — kur ve NWC şok etkisini görmek için A, B veya C stres senaryosunu seçin.</em>'
      : '';
    const fixedNote = cfo.fixedDebtInt > 0 ? ` (+${{fmt(cfo.fixedDebtInt, 1)}} sabit borç)` : '';
    const tmsTag = sim.isTms29 ? ` · <span class="warn"><strong>TMS 29:</strong> Reel Kur ${{fmtSigned(sim.effFxPct, 1, '%')}} (Yİ-ÜFE çifte sayımı kapalı)</span>` : '';
    cfoStrip.innerHTML = `<strong>Aktif Bilanço Etkisi:</strong> İthal Girdi <strong>%${{Math.round(cfo.importShare * 100)}}</strong> · D&amp;A <strong>${{fmt(cfo.daMonthly, 1)}} M₺/ay</strong> · Toplam Fin. Maliyeti <strong>${{fmt(sim.finCost, 2)}} M₺/ay</strong>${{fixedNote}} · NWC Yayılımı <strong>${{fmtSigned(-nwcMonthly, 2, ' M₺/ay')}}</strong> (${{cfo.nwcMonths}} ay) · Bilanço FX Stok Etkisi <strong class="${{sim.fxBalanceImpact < 0 ? 'neg' : 'pos'}}">${{fmtSigned(sim.fxBalanceImpact, 1, ' M₺')}}</strong>${{tmsTag}}${{zeroShockNote}}`;
  }}

  const kpis = [
    {{ label: 'Güncel USD / TRY', value: fmt(latest.usd_try, 2) + ' ₺', delta: 'EUR/TRY: ' + fmt(latest.eur_try, 2) + ' ₺', cls: '' }},
    {{ label: 'Brüt Marj (Yenileme)', value: '%' + fmt(sim.gmPct, 1), delta: formatDeltaText(sim.gmPct - BASE_SIM.gmPct, 1, ' puan'), cls: Math.abs(sim.gmPct - BASE_SIM.gmPct) < 0.01 ? '' : (sim.gmPct >= BASE_SIM.gmPct ? 'pos' : 'neg') }},
    {{ label: 'Simüle Aylık FAVÖK', value: fmt(sim.ebitda, 2) + ' M₺', delta: 'EBIT (FAVÖK−D&A): ' + fmt(sim.ebit, 2) + ' M₺', cls: Math.abs(sim.ebitda - BASE_SIM.ebitda) < 0.01 ? '' : (sim.ebitda >= BASE_SIM.ebitda ? 'pos' : 'neg') }},
    {{ label: 'Simüle DSO Vadesi', value: fmt(sim.dso, 1) + ' gün', delta: formatDeltaText(sim.dso - BASE_SIM.dso, 1, ' gün'), cls: Math.abs(sim.dso - BASE_SIM.dso) < 0.01 ? '' : (sim.dso <= BASE_SIM.dso ? 'pos' : 'neg') }},
    {{ label: 'Aylık Fin. Maliyeti', value: fmt(sim.finCost, 2) + ' M₺', delta: formatDeltaText(sim.finCost - BASE_SIM.finCost, 2, ' M₺'), cls: Math.abs(sim.finCost - BASE_SIM.finCost) < 0.01 ? '' : (sim.finCost <= BASE_SIM.finCost ? 'pos' : 'neg') }},
    {{ label: 'İşletme Nakit Akışı', value: fmt(sim.ocf, 2) + ' M₺', delta: formatDeltaText(sim.ocf - BASE_SIM.ocf, 2, ' M₺'), cls: sim.ocf >= 0 ? 'pos' : 'neg' }},
  ];
  document.getElementById('kpiGrid').innerHTML = kpis.map(k => {{
    const accentCls = k.cls === 'pos' ? 'kpi-pos' : (k.cls === 'neg' ? 'kpi-neg' : 'kpi-accent');
    return `
    <div class="kpi-card ${{accentCls}}">
      <div class="kpi-label">${{k.label}}</div>
      <div class="kpi-value ${{k.cls}}">${{k.value}}</div>
      <div class="kpi-delta">${{k.delta}}</div>
    </div>`;
  }}).join('');

  const rows = [
    ['Satış Hacmi (Ton)', BASE_SIM.vol, sim.vol, true],
    ['Aylık Ciro (M TL)', BASE_SIM.rev, sim.rev, true],
    ['Brüt Kâr Marjı — Yenileme Maliyeti (%)', BASE_SIM.gmPct, sim.gmPct, true],
    ['Aylık FAVÖK (M TL)', BASE_SIM.ebitda, sim.ebitda, true],
    ['Aylık Faaliyet Kârı — EBIT (FAVÖK − D&A)', BASE_SIM.ebit, sim.ebit, true],
    ['Tahsilat Vadesi — DSO (Gün)', BASE_SIM.dso, sim.dso, false],
    ['Net İşletme Sermayesi (M TL)', BASE_SIM.nwc, sim.nwc, false],
    ['Toplam Aylık Finansman Maliyeti (NWC + Sabit Borç)', BASE_SIM.finCost, sim.finCost, false],
    ['Aylık Vergi Öncesi Kâr — EBT (Saf Akış)', BASE_SIM.ebt, sim.ebt, true],
    ['İşletme Nakit Akışı — OCF (M TL)', BASE_SIM.ocf, sim.ocf, true],
    ['Bilanço Kur Farkı — Tek Seferlik Stok (M TL)', BASE_SIM.fxBalanceImpact, sim.fxBalanceImpact, true],
    ['Çeyreklik Net EBT (3 Ay Akış + Kur Farkı)', BASE_SIM.quarterlyEbtAfterFx, sim.quarterlyEbtAfterFx, true],
  ];
  document.getElementById('simTableBody').innerHTML = rows.map(([label, bVal, sVal, higherBetter]) => {{
    const diff = sVal - bVal;
    const isZero = Math.abs(diff) < 0.01;
    const good = higherBetter ? diff >= -0.01 : diff <= 0.01;
    const cls = isZero ? '' : (good ? 'pos' : 'neg');
    const diffTxt = isZero ? '—' : fmtSigned(diff, 2);
    return `
      <tr>
        <td>${{label}}</td>
        <td class="num">${{fmt(bVal, 2)}}</td>
        <td class="num" style="font-weight:700;">${{fmt(sVal, 2)}}</td>
        <td class="num ${{cls}}" style="font-weight:700;">${{diffTxt}}</td>
      </tr>
    `;
  }}).join('');

  renderBarChart(sim);
  renderSegments(sim, fx, rate, ppi, pass, dsoCut);
  renderCashProjection(sim);
}}

const SEASONALITY_12M = [0.92, 0.95, 1.00, 1.04, 1.08, 1.10, 1.06, 1.03, 1.05, 1.01, 0.96, 0.90];

function renderCashProjection(sim) {{
  const svg = document.getElementById('cashProjChart');
  const kpiWrap = document.getElementById('cashProjKpis');
  const alertBox = document.getElementById('cashProjAlert');
  const pill = document.getElementById('creditLimitPill');
  if (!svg || !kpiWrap || !alertBox) return;

  const creditLimit = Number(document.getElementById('slCreditLimit')?.value ?? 450);
  const initCash = Number(document.getElementById('slInitCash')?.value ?? 50);
  const debtRepay = Number(document.getElementById('slDebtRepay')?.value ?? 8);
  const cfo = getCfoParams();

  const lblLim = document.getElementById('valCreditLimit');
  const lblCash = document.getElementById('valInitCash');
  const lblDebt = document.getElementById('valDebtRepay');
  if (lblLim) lblLim.textContent = `${{fmt(creditLimit, 0)}} M₺`;
  if (lblCash) lblCash.textContent = `${{fmt(initCash, 0)}} M₺`;
  if (lblDebt) lblDebt.textContent = `${{fmt(debtRepay, 0)}} M₺/ay`;

  const nwcDeltaTotal = sim.nwc - BASE_SIM.nwc;
  const nwcMonthlyShock = nwcDeltaTotal / cfo.nwcMonths;
  let cumCash = initCash;
  let qtrEbtAcc = 0;
  const points = [];
  let maxCreditNeed = 0;
  let firstBreachMonth = null;
  let minCumCash = initCash;

  for (let m = 1; m <= 12; m++) {{
    const seas = SEASONALITY_12M[m - 1];
    const mEbitda = sim.ebitda * seas;
    const mFinCost = sim.nwcFinCost * (0.85 + 0.15 * seas) + cfo.fixedDebtInt;
    const mEbt = (mEbitda - cfo.daMonthly) - mFinCost;
    qtrEbtAcc += mEbt;
    // Çeyreklik geçici kurumlar vergisi (D&A vergi kalkanı sonrası gerçek EBT üzerinden %22)
    let taxOutflow = 0;
    if (m % 3 === 0) {{
      taxOutflow = qtrEbtAcc > 0 ? qtrEbtAcc * 0.22 : 0;
      qtrEbtAcc = 0;
    }}
    const shockThisMonth = m <= cfo.nwcMonths ? nwcMonthlyShock : 0;
    const mOcf = mEbitda - mFinCost - shockThisMonth;
    const netCf = mOcf - debtRepay - taxOutflow;
    cumCash += netCf;
    const activeNwc = BASE_SIM.nwc + (Math.min(m, cfo.nwcMonths) / cfo.nwcMonths) * nwcDeltaTotal;
    const creditNeed = activeNwc * cfo.creditShare + Math.max(-cumCash, 0);
    if (creditNeed > maxCreditNeed) maxCreditNeed = creditNeed;
    if (cumCash < minCumCash) minCumCash = cumCash;
    if (firstBreachMonth === null && creditNeed > creditLimit) firstBreachMonth = m;
    points.push({{ m, netCf, cumCash, creditNeed, taxOutflow }});
  }}

  const utilPct = (maxCreditNeed / Math.max(creditLimit, 1)) * 100.0;
  const finalCash = points[11].cumCash;
  const breachAmt = Math.max(maxCreditNeed - creditLimit, 0);

  if (pill) {{
    if (firstBreachMonth !== null) {{
      pill.className = 'pill pill-KRİTİK';
      pill.textContent = `LİMİT AŞIMI (AY ${{firstBreachMonth}})`;
    }} else if (utilPct >= 85) {{
      pill.className = 'pill pill-YÜKSEK';
      pill.textContent = `LİMİT SINIRDA (%${{fmt(utilPct, 0)}})`;
    }} else {{
      pill.className = 'pill pill-DÜŞÜK';
      pill.textContent = `LİMİT GÜVENLİ (%${{fmt(utilPct, 0)}})`;
    }}
  }}

  kpiWrap.innerHTML = [
    {{ label: '12. Ay Kümülatif Nakit', value: `${{fmt(finalCash, 1)}} M₺`, delta: `En düşük bakiye: ${{fmt(minCumCash, 1)}} M₺`, cls: finalCash >= 0 ? 'pos' : 'neg' }},
    {{ label: 'Pik Kredi İhtiyacı', value: `${{fmt(maxCreditNeed, 1)}} M₺`, delta: `Banka limiti: ${{fmt(creditLimit, 0)}} M₺`, cls: breachAmt > 0 ? 'neg' : 'pos' }},
    {{ label: 'Maks. Limit Doluluğu', value: `%${{fmt(utilPct, 0)}}`, delta: breachAmt > 0 ? `+${{fmt(breachAmt, 1)}} M₺ ek limit gerekli` : `${{fmt(creditLimit - maxCreditNeed, 1)}} M₺ boş kapasite`, cls: utilPct > 100 ? 'neg' : (utilPct >= 85 ? 'warn' : 'pos') }},
    {{ label: 'İlk Limit Aşımı', value: firstBreachMonth ? `${{firstBreachMonth}}. Ay` : 'Aşım Yok', delta: 'Mevsimsellik + D&A vergi kalkanı + itfa', cls: firstBreachMonth ? 'neg' : 'pos' }},
  ].map(k => `
    <div class="deal-kpi">
      <div class="kpi-label">${{k.label}}</div>
      <div class="kpi-value ${{k.cls}}">${{k.value}}</div>
      <div class="kpi-delta">${{k.delta}}</div>
    </div>
  `).join('');

  // Render 12-month SVG: Credit Need bars vs Credit Limit dashed line + Cumulative Cash line
  const W = 1160, H = 240, padL = 52, padR = 24, padT = 22, padB = 34;
  const plotW = W - padL - padR, plotH = H - padT - padB;
  const allVals = [...points.map(p => p.creditNeed), ...points.map(p => p.cumCash), creditLimit, 0];
  const minV = Math.min(...allVals, -50);
  const maxV = Math.max(...allVals, creditLimit * 1.12);
  const yOf = v => padT + ((maxV - v) / Math.max(maxV - minV, 1)) * plotH;
  const y0 = yOf(0);
  const yLim = yOf(creditLimit);
  const colW = plotW / 12;

  let html = '';
  for (let g = 0; g <= 4; g++) {{
    const v = minV + (g / 4) * (maxV - minV);
    const y = yOf(v);
    html += `<line x1="${{padL}}" y1="${{y.toFixed(1)}}" x2="${{W - padR}}" y2="${{y.toFixed(1)}}" stroke="#2a2e39" />`;
    html += `<text x="${{padL - 8}}" y="${{(y + 4).toFixed(1)}}" text-anchor="end" fill="#787b86" font-size="10">${{fmt(v, 0)}}</text>`;
  }}
  html += `<line x1="${{padL}}" y1="${{y0.toFixed(1)}}" x2="${{W - padR}}" y2="${{y0.toFixed(1)}}" stroke="#434651" stroke-width="1.2" />`;

  const cashPts = [];
  points.forEach((p, i) => {{
    const cx = padL + i * colW + colW / 2;
    const barW = Math.min(colW * 0.42, 34);
    const by = Math.min(yOf(p.creditNeed), y0);
    const bh = Math.max(Math.abs(yOf(p.creditNeed) - y0), 2);
    const barColor = p.creditNeed > creditLimit ? '#f23645' : '#2962ff';
    html += `<rect x="${{(cx - barW / 2).toFixed(1)}}" y="${{by.toFixed(1)}}" width="${{barW.toFixed(1)}}" height="${{bh.toFixed(1)}}" rx="3" fill="${{barColor}}" opacity="0.78" />`;
    html += `<text x="${{cx.toFixed(1)}}" y="${{H - 10}}" text-anchor="middle" fill="#787b86" font-size="11">Ay ${{p.m}}</text>`;
    cashPts.push(`${{cx.toFixed(1)}},${{yOf(p.cumCash).toFixed(1)}}`);
  }});

  html += `<line x1="${{padL}}" y1="${{yLim.toFixed(1)}}" x2="${{W - padR}}" y2="${{yLim.toFixed(1)}}" stroke="#f23645" stroke-width="1.8" stroke-dasharray="6,4" />`;
  html += `<text x="${{W - padR - 4}}" y="${{(yLim - 6).toFixed(1)}}" text-anchor="end" fill="#f23645" font-size="11" font-weight="700">Banka Kredi Limiti: ${{fmt(creditLimit, 0)}} M₺</text>`;
  html += `<polyline fill="none" stroke="#089981" stroke-width="2.6" points="${{cashPts.join(' ')}}" />`;
  points.forEach((p, i) => {{
    const cx = padL + i * colW + colW / 2;
    html += `<circle cx="${{cx.toFixed(1)}}" cy="${{yOf(p.cumCash).toFixed(1)}}" r="3.5" fill="#089981" />`;
  }});
  svg.innerHTML = html;

  if (firstBreachMonth !== null) {{
    alertBox.className = 'verdict-box verdict-bad';
    alertBox.innerHTML = `<strong>Banka Kredi Limiti Uyarısı:</strong> Mevcut stres ve mevsimsellik altında <strong>${{firstBreachMonth}}. ayda</strong> toplam kredi ihtiyacı <strong>${{fmt(creditLimit, 0)}} M₺</strong> banka limitini aşıyor (12 aylık pik: <strong>${{fmt(maxCreditNeed, 1)}} M₺</strong>, açık: <strong>+${{fmt(breachAmt, 1)}} M₺</strong>). Limit aşımını önlemek için <strong>DSO vadesini kısaltın</strong> veya en geç ${{Math.max(firstBreachMonth - 1, 1)}}. ay sonunda ek kredi/DBS limiti tanımlayın.`;
  }} else if (utilPct >= 85) {{
    alertBox.className = 'verdict-box verdict-warn';
    alertBox.innerHTML = `<strong>Likidite Tamponu Daralıyor:</strong> 12 ay boyunca limit aşımı yok ancak pik kredi kullanımı <strong>%${{fmt(utilPct, 0)}}</strong> (${{fmt(maxCreditNeed, 1)}} M₺) seviyesine ulaşıyor. Beklenmeyen bir kur/tahsilat gecikmesine karşı en az <strong>${{fmt(creditLimit * 0.15, 0)}} M₺</strong> yedek DBS/rotatif kredi hattı hazır tutulmalı.`;
  }} else {{
    alertBox.className = 'verdict-box verdict-ok';
    alertBox.innerHTML = `<strong>12 Aylık Likidite Dengesi Sağlıklı:</strong> Mevsimsellik, çeyreklik vergi çıkışı ve aylık ${{fmt(debtRepay, 0)}} M₺ anapara itfası dahil edildiğinde pik kredi kullanımı <strong>${{fmt(maxCreditNeed, 1)}} M₺</strong> (%${{fmt(utilPct, 0)}} doluluk) ile güvenli sınırlar içinde kalıyor.`;
  }}
}}

function renderBarChart(sim) {{
  const svg = document.getElementById('barChart');
  if (!svg) return;
  const safeN = v => Number.isFinite(v) ? v : 0;
  const metrics = [
    {{ name: 'FAVÖK (Akış)', base: safeN(BASE_SIM.ebitda), sim: safeN(sim.ebitda) }},
    {{ name: 'Aylık EBT (Akış)', base: safeN(BASE_SIM.ebt), sim: safeN(sim.ebt) }},
    {{ name: 'Nakit Akışı (OCF)', base: safeN(BASE_SIM.ocf), sim: safeN(sim.ocf) }},
    {{ name: 'Kur Farkı (Stok)', base: safeN(BASE_SIM.fxBalanceImpact), sim: safeN(sim.fxBalanceImpact) }},
  ];
  const allVals = metrics.flatMap(m => [m.base, m.sim, 0]);
  const minV = Math.min(...allVals, -20);
  const maxV = Math.max(...allVals, 20);
  const span = Math.max(maxV - minV, 1e-6);
  const padT = 22, padB = 30, h = 190 - padT - padB;
  const yScale = v => padT + ((maxV - v) / span) * h;
  const y0 = yScale(0);

  let html = `<line x1="24" y1="${{y0.toFixed(1)}}" x2="620" y2="${{y0.toFixed(1)}}" stroke="#434651" stroke-dasharray="4,4" />`;
  metrics.forEach((m, i) => {{
    const gx = 52 + i * 148;
    const bY = Math.min(yScale(m.base), y0), bH = Math.abs(yScale(m.base) - y0);
    const sY = Math.min(yScale(m.sim), y0), sH = Math.abs(yScale(m.sim) - y0);
    const sColor = m.sim >= 0 ? '#089981' : '#f23645';
    const bLblY = Math.min(Math.max(m.base >= 0 ? bY - 5 : bY + bH + 12, 12), 166);
    const sLblY = Math.min(Math.max(m.sim >= 0 ? sY - 5 : sY + sH + 12, 12), 166);
    html += `
      <rect x="${{gx}}" y="${{bY.toFixed(1)}}" width="32" height="${{Math.max(bH, 2).toFixed(1)}}" rx="3" fill="#434651" />
      <rect x="${{gx + 38}}" y="${{sY.toFixed(1)}}" width="32" height="${{Math.max(sH, 2).toFixed(1)}}" rx="3" fill="${{sColor}}" />
      <text x="${{gx + 16}}" y="${{bLblY.toFixed(1)}}" text-anchor="middle" fill="#787b86" font-size="10">${{fmt(m.base, 1)}}</text>
      <text x="${{gx + 54}}" y="${{sLblY.toFixed(1)}}" text-anchor="middle" fill="#f0f3fa" font-size="11" font-weight="700">${{fmt(m.sim, 1)}}</text>
      <text x="${{gx + 35}}" y="180" text-anchor="middle" fill="#d1d4dc" font-size="11" font-weight="600">${{m.name}}</text>
    `;
  }});
  svg.innerHTML = html;
}}

function renderLegend() {{
  const el = document.getElementById('trendLegend');
  el.innerHTML = SERIES_META.map((m, idx) => `
    <button class="legend-btn ${{m.visible ? '' : 'off'}}" onclick="toggleSeries(${{idx}})">
      <span class="legend-dot" style="background:${{m.color}}"></span>${{m.label}}
    </button>
  `).join('');
}}

function toggleSeries(idx) {{
  SERIES_META[idx].visible = !SERIES_META[idx].visible;
  renderLegend();
  renderTrendChart();
}}

function renderTrendChart() {{
  const svg = document.getElementById('trendChart');
  const ts = DATA.timeseries;
  const W = 1200, H = 270, padL = 45, padR = 45, padT = 20, padB = 34;
  const plotW = W - padL - padR, plotH = H - padT - padB;
  const xOf = i => padL + (i / Math.max(ts.length - 1, 1)) * plotW;

  const ranges = {{}};
  SERIES_META.forEach(m => {{
    const vals = ts.map(r => Number(r[m.key])).filter(v => !isNaN(v));
    if (!vals.length) {{ ranges[m.key] = [0, 100]; return; }}
    const lo = m.min !== undefined ? Math.min(m.min, ...vals) : Math.min(...vals) * 0.94;
    const hi = m.key === 'gross_margin_pct' ? Math.max(32, ...vals) : Math.max(...vals) * 1.06;
    ranges[m.key] = [lo, Math.max(hi, lo + 1)];
  }});

  const makePath = (key, color) => {{
    const [minV, maxV] = ranges[key] || [0, 100];
    const pts = ts.map((r, i) => {{
      const v = Number(r[key]);
      if (isNaN(v)) return null;
      const y = padT + ((maxV - v) / Math.max(maxV - minV, 1e-6)) * plotH;
      return `${{xOf(i).toFixed(1)}},${{y.toFixed(1)}}`;
    }}).filter(Boolean).join(' ');
    return pts ? `<polyline fill="none" stroke="${{color}}" stroke-width="2.5" points="${{pts}}" />` : '';
  }};

  let html = '';
  for (let g = 0; g <= 4; g++) {{
    const y = padT + (g / 4) * plotH;
    html += `<line x1="${{padL}}" y1="${{y}}" x2="${{W - padR}}" y2="${{y}}" stroke="#2a2e39" />`;
  }}
  ts.forEach((r, i) => {{
    if (i % 6 === 0 || i === ts.length - 1) {{
      html += `<text x="${{xOf(i)}}" y="${{H - 10}}" text-anchor="middle" fill="#787b86" font-size="11">${{r.date.slice(0, 7)}}</text>`;
    }}
  }});

  SERIES_META.forEach(m => {{
    if (m.visible) html += makePath(m.key, m.color);
  }});

  html += `<line id="hoverLine" x1="0" y1="${{padT}}" x2="0" y2="${{H - padB}}" stroke="#787b86" stroke-dasharray="3,3" visibility="hidden" />`;
  html += `<rect id="hoverOverlay" x="${{padL}}" y="${{padT}}" width="${{plotW}}" height="${{plotH}}" fill="transparent" style="cursor:crosshair;" />`;
  svg.innerHTML = html;

  const overlay = document.getElementById('hoverOverlay');
  const hoverLine = document.getElementById('hoverLine');
  const tooltip = document.getElementById('trendTooltip');
  const wrap = document.getElementById('trendWrap');

  const showTrendAt = (clientX) => {{
    const rect = svg.getBoundingClientRect();
    const relX = ((clientX - rect.left) / rect.width) * W;
    const ratio = Math.min(Math.max((relX - padL) / plotW, 0), 1);
    const idx = Math.round(ratio * (ts.length - 1));
    const row = ts[idx];
    const cx = xOf(idx);

    hoverLine.setAttribute('x1', cx);
    hoverLine.setAttribute('x2', cx);
    hoverLine.setAttribute('visibility', 'visible');

    tooltip.innerHTML = `
      <div class="tooltip-title">${{row.date.slice(0, 7)}}</div>
      ${{SERIES_META.map(m => `
        <div class="tooltip-row">
          <span style="color:${{m.color}};">${{m.label}}</span>
          <strong>${{fmt(row[m.key], m.key === 'dso_days' ? 1 : 2)}}${{m.suffix}}</strong>
        </div>
      `).join('')}}
    `;
    tooltip.style.display = 'block';
    const wrapRect = wrap.getBoundingClientRect();
    let leftPx = clientX - wrapRect.left + 14;
    if (leftPx + 220 > wrapRect.width) leftPx = clientX - wrapRect.left - 220;
    tooltip.style.left = `${{Math.max(leftPx, 8)}}px`;
    tooltip.style.top = '12px';
  }};
  const hideTrend = () => {{
    hoverLine.setAttribute('visibility', 'hidden');
    tooltip.style.display = 'none';
  }};
  overlay.addEventListener('mousemove', (evt) => showTrendAt(evt.clientX));
  overlay.addEventListener('mouseleave', hideTrend);
  overlay.addEventListener('touchstart', (evt) => {{
    if (evt.touches && evt.touches[0]) showTrendAt(evt.touches[0].clientX);
  }}, {{ passive: true }});
  overlay.addEventListener('touchmove', (evt) => {{
    if (evt.touches && evt.touches[0]) showTrendAt(evt.touches[0].clientX);
  }}, {{ passive: true }});
}}

let DEAL_CURRENCY = 'TRY';

function setDealCurrency(cur) {{
  DEAL_CURRENCY = cur;
  ['TRY', 'USD', 'EUR'].forEach(c => {{
    const btn = document.getElementById('btnCur' + c);
    if (btn) btn.classList.toggle('active', c === cur);
  }});
  const rateSlider = document.getElementById('slDealRate');
  if (rateSlider) {{
    if (cur === 'TRY') {{
      rateSlider.min = 20; rateSlider.max = 75;
      rateSlider.value = Math.min(Math.max(Math.round(DATA.base_params.base_loan_rate * 2) / 2, 20), 75);
    }} else if (cur === 'USD') {{
      rateSlider.min = 4; rateSlider.max = 20;
      rateSlider.value = 9.5;
    }} else {{
      rateSlider.min = 4; rateSlider.max = 20;
      rateSlider.value = 8.5;
    }}
  }}
  recalcDeal();
}}

function initDealDefaults() {{
  const b = DATA.base_params;
  const gmVal = Number.isFinite(b.base_gm_pct) ? b.base_gm_pct : 24.0;
  document.getElementById('slDealGm').value = Math.min(Math.max(Math.round(gmVal * 2) / 2, -20), 65);
  document.getElementById('slDealRate').value = Math.min(Math.max(Math.round((b.base_loan_rate || 45) * 2) / 2, 20), 75);
}}

function recalcDeal() {{
  const amt = Number(document.getElementById('slDealAmt').value);
  const gmPct = Number(document.getElementById('slDealGm').value);
  const stdDays = Number(document.getElementById('slDealStd').value);
  const reqDays = Number(document.getElementById('slDealReq').value);
  const upfrontPct = Number(document.getElementById('slDealUpfront')?.value ?? 0);
  const ratePct = Number(document.getElementById('slDealRate').value);
  const discPct = Number(document.getElementById('slDealDisc').value);

  const latest = DATA.summary.latest_month_snapshot || {{ usd_try: 51.0, eur_try: 55.0 }};
  let curInfo = `${{fmt(amt, 1)}} M₺`;
  if (DEAL_CURRENCY === 'USD') {{
    const fxAmt = (amt * 1000) / (latest.usd_try || 51.0);
    curInfo = `${{fmt(amt, 1)}} M₺ (≈ ${{fmt(fxAmt, 1)}} bin $)`;
  }} else if (DEAL_CURRENCY === 'EUR') {{
    const fxAmt = (amt * 1000) / (latest.eur_try || 55.0);
    curInfo = `${{fmt(amt, 1)}} M₺ (≈ ${{fmt(fxAmt, 1)}} bin €)`;
  }}

  document.getElementById('valDealAmt').textContent = curInfo;
  document.getElementById('valDealGm').textContent = `%${{fmt(gmPct, 1)}}`;
  document.getElementById('valDealStd').textContent = `${{stdDays}} gün`;
  document.getElementById('valDealReq').textContent = `${{reqDays}} gün`;
  const upEl = document.getElementById('valDealUpfront');
  if (upEl) {{
    const effPreview = reqDays * (1.0 - upfrontPct / 100.0);
    upEl.textContent = upfrontPct === 0 ? `%0 (Efektif: ${{reqDays}} gün)` : `%${{upfrontPct}} peşin (Efektif: ${{fmt(effPreview, 0)}} gün)`;
  }}
  const rateLabelEl = document.getElementById('lblDealRate');
  if (rateLabelEl) {{
    rateLabelEl.textContent = DEAL_CURRENCY === 'TRY'
      ? 'Yıllık TL Ticari Kredi Faizi (Canlı EVDS 3 Bazlı)'
      : `Yıllık ${{DEAL_CURRENCY}} Döviz Kredi / Fonlama Maliyeti`;
  }}
  document.getElementById('valDealRate').textContent = `%${{fmt(ratePct, 1)}}`;
  document.getElementById('valDealDisc').textContent = `%${{fmt(discPct, 1)}}`;

  // Parçalı ödeme sonrası efektif ortalama vade
  const effectiveDays = reqDays * (1.0 - upfrontPct / 100.0);
  const extraDays = effectiveDays - stdDays;
  const extraFinPct = (ratePct / 100.0) * (extraDays / 365.0) * 100.0;
  const extraFinAmt = amt * (extraFinPct / 100.0);
  const realNetGmPct = gmPct - extraFinPct;

  // 0 gün tam peşin vs. mevcut parçalı/vadeli teklif karşılaştırması
  const fullTermRate = (ratePct / 100.0) * (effectiveDays / 365.0);
  const breakEvenDiscPct = (fullTermRate / (1.0 + fullTermRate)) * 100.0;
  const cashFinSavingAmt = amt * fullTermRate;
  const cashDiscCostAmt = amt * (discPct / 100.0);
  const cashNetBenefitAmt = cashFinSavingAmt - cashDiscCostAmt;

  // Döviz endeksli fatura ise TL vadeliye kıyasla kur/faiz koruma avantajı
  const tlRefRate = DATA.base_params.base_loan_rate || 48.0;
  const fxIndexingAdvantageAmt = DEAL_CURRENCY === 'TRY'
    ? 0
    : amt * Math.max((tlRefRate - ratePct) / 100.0, 0) * (effectiveDays / 365.0);

  const dealKpis = [
    {{
      label: 'Ek Vade Finansman Maliyeti',
      value: `${{extraDays >= 0 ? '' : '-'}}${{fmt(Math.abs(extraFinAmt), 2)}} M₺`,
      delta: `Efektif ${{fmt(effectiveDays, 0)}}g (${{extraDays >= 0 ? '+' : ''}}${{fmt(extraDays, 0)}}g) = ${{fmtSigned(-extraFinPct, 1, ' puan')}}`,
      cls: extraDays > 0 ? 'neg' : 'pos'
    }},
    {{
      label: 'Vade Sonrası Gerçek Marj',
      value: `%${{fmt(realNetGmPct, 1)}}`,
      delta: DEAL_CURRENCY === 'TRY'
        ? `Liste marjı: %${{fmt(gmPct, 1)}}`
        : `${{DEAL_CURRENCY}} endeksli koruma: +${{fmt(fxIndexingAdvantageAmt, 2)}} M₺`,
      cls: realNetGmPct >= 20 ? 'pos' : (realNetGmPct >= 15 ? 'warn' : 'neg')
    }},
    {{
      label: 'Başabaş Maks. Peşin İskonto',
      value: `%${{fmt(breakEvenDiscPct, 1)}}`,
      delta: `${{fmt(effectiveDays, 0)}} gün efektif vade için tavan`,
      cls: 'pos'
    }},
    {{
      label: 'Tam Peşin Ödeme Net Kazanımı',
      value: `${{fmtSigned(cashNetBenefitAmt, 2, ' M₺')}}`,
      delta: `%${{fmt(discPct, 1)}} iskonto ile mevcut vadeye kıyasla`,
      cls: cashNetBenefitAmt >= 0 ? 'pos' : 'neg'
    }}
  ];

  document.getElementById('dealKpiGrid').innerHTML = dealKpis.map(k => `
    <div class="deal-kpi">
      <div class="kpi-label">${{k.label}}</div>
      <div class="kpi-value ${{k.cls}}">${{k.value}}</div>
      <div class="kpi-delta">${{k.delta}}</div>
    </div>
  `).join('');

  const splitNote = upfrontPct > 0
    ? ` (%${{upfrontPct}} peşinat efektif vadeyi ${{reqDays}} günden <strong>${{fmt(effectiveDays, 0)}} güne</strong> düşürüyor)`
    : '';
  const fxNote = DEAL_CURRENCY !== 'TRY'
    ? ` <strong>${{DEAL_CURRENCY}} endeksli fatura</strong> sayesinde TL vadeliye kıyasla <strong>+${{fmt(fxIndexingAdvantageAmt, 2)}} M₺</strong> finansman/kur koruması sağlanıyor.`
    : '';

  const badge = document.getElementById('dealVerdictBadge');
  const box = document.getElementById('dealVerdictBox');
  if (discPct > breakEvenDiscPct && effectiveDays > 0) {{
    badge.className = 'pill pill-KRİTİK';
    badge.textContent = 'İSKONTO FAZLA';
    box.className = 'verdict-box verdict-bad';
    box.innerHTML = `<strong>Satış Masası Kararı — İskontoyu Düşürün:</strong> Önerilen <strong>%${{fmt(discPct, 1)}}</strong> peşin iskonto, ${{fmt(effectiveDays, 0)}} günlük efektif vadenin <strong>%${{fmt(breakEvenDiscPct, 1)}}</strong> başabaş tavanını aşıyor. Bu oran şirkete <strong>${{fmt(cashNetBenefitAmt, 2)}} M₺</strong> net kayıp yazar.${{fxNote}}`;
  }} else if (realNetGmPct < 15.0) {{
    badge.className = 'pill pill-KRİTİK';
    badge.textContent = 'MARJ KRİTİK';
    box.className = 'verdict-box verdict-bad';
    box.innerHTML = `<strong>Satış Masası Kararı — Fiyat Artışı, Peşinat veya Dövizli Fatura Şart:</strong> Ek ${{fmt(extraDays, 0)}} gün vade${{splitNote}} gerçek brüt marjı <strong>%${{fmt(realNetGmPct, 1)}}</strong> seviyesine eritiyor. Onay için fiyatı en az <strong>+%${{fmt(Math.max(extraFinPct, 0), 1)}}</strong> artırın, peşinatı yükseltin veya <strong>%${{fmt(discPct, 1)}}</strong> peşin iskonto teklif ederek <strong>+${{fmt(cashNetBenefitAmt, 2)}} M₺</strong> kazanın.${{fxNote}}`;
  }} else if (extraDays > 30) {{
    badge.className = 'pill pill-YÜKSEK';
    badge.textContent = 'KOŞULLU ONAY';
    box.className = 'verdict-box verdict-warn';
    box.innerHTML = `<strong>Satış Masası Kararı — Peşinat / DBS / Döviz Endeksi Önerin:</strong> ${{fmt(effectiveDays, 0)}} gün efektif vade${{splitNote}} marjdan <strong>${{fmt(extraFinPct, 1)}} puan</strong> yiyor. Müşteriyi <strong>%${{fmt(discPct, 1)}}</strong> peşin iskontoya (tavan %${{fmt(breakEvenDiscPct, 1)}}) veya %30 peşinatlı parçalı ödemeye ikna edin.${{fxNote}}`;
  }} else {{
    badge.className = 'pill pill-DÜŞÜK';
    badge.textContent = 'ONAY';
    box.className = 'verdict-box verdict-ok';
    box.innerHTML = `<strong>Satış Masası Kararı — Sağlıklı Teklif:</strong> Vade sonrası gerçek brüt marj <strong>%${{fmt(realNetGmPct, 1)}}</strong> ile güvenli bölgede${{splitNote}}.${{fxNote}} Tam peşin seçenekte <strong>%${{fmt(discPct, 1)}}</strong> iskonto ile ek <strong>+${{fmt(cashNetBenefitAmt, 2)}} M₺</strong> nakit avantajı elde edilir.`;
  }}
}}

function downloadSampleCsv() {{
  const headers = ['Tarih', 'Satis_Hacmi_Ton', 'Ciro_TL', 'SMM_COGS_TL', 'Faaliyet_Giderleri_OPEX_TL', 'Ticari_Alacaklar_TL', 'Stoklar_TL', 'Ticari_Borclar_TL'];
  const lines = [headers.join(';')];
  DATA.timeseries.forEach(r => {{
    const rev = Math.round((r.revenue_mn_try || 150) * 1e6);
    const cogs = Math.round(rev * (1 - (r.gross_margin_pct || 23) / 100));
    const opex = Math.round(rev * Math.max(((r.gross_margin_pct || 23) - (r.ebitda_margin_pct || 8)) / 100, 0.08));
    const rec = Math.round((rev / 30) * (r.dso_days || 95));
    const inv = Math.round((cogs / 30) * 48);
    const pay = Math.round((cogs / 30) * 48);
    const vol = Math.round(rev / 110000);
    lines.push([r.date.slice(0, 10), vol, rev, cogs, opex, rec, inv, pay].join(';'));
  }});
  const blob = new Blob(['\\uFEFF' + lines.join('\\n')], {{ type: 'text/csv;charset=utf-8;' }});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'ornek_b2b_kimya_erp.csv';
  a.click();
  URL.revokeObjectURL(url);
}}

let PENDING_UPLOAD_TABLE = null;

const ERP_FIELD_DEFS = [
  {{ key: 'date', label: 'Tarih / Dönem', required: true, aliases: ['tarih', 'date', 'donem', 'ay', 'period', 'yil_ay', 'month'] }},
  {{ key: 'rev', label: 'Aylık Ciro / Net Satışlar (TL)', required: true, aliases: ['ciro_tl', 'ciro', 'revenue_try', 'revenue', 'net_satislar_tl', 'net_satislar', 'hasilat', 'satis_geliri', 'brut_satislar'] }},
  {{ key: 'cogs', label: 'SMM / COGS (TL)', required: true, aliases: ['smm_cogs_tl', 'cogs_try', 'smm_tl', 'smm', 'cogs', 'satilan_mal_maliyeti', 'satislarin_maliyeti', 'maliyet'] }},
  {{ key: 'opex', label: 'Faaliyet Giderleri / OPEX (TL)', required: true, aliases: ['faaliyet_giderleri_opex_tl', 'opex_try', 'opex_tl', 'opex', 'faaliyet_giderleri', 'genel_yonetim_pazarlama'] }},
  {{ key: 'vol', label: 'Satış Hacmi / Tonaj (Opsiyonel)', required: false, aliases: ['satis_hacmi_ton', 'sales_volume_ton', 'hacim_ton', 'tonaj', 'miktar', 'hacim', 'volume'] }},
  {{ key: 'rec', label: 'Ticari Alacaklar (TL, Opsiyonel)', required: false, aliases: ['ticari_alacaklar_tl', 'receivables_try', 'alacaklar_tl', 'ticari_alacaklar', 'alacaklar', 'receivables'] }},
  {{ key: 'inv', label: 'Stoklar (TL, Opsiyonel)', required: false, aliases: ['stoklar_tl', 'inventory_try', 'stok_tl', 'stoklar', 'stok', 'inventory'] }},
  {{ key: 'pay', label: 'Ticari Borçlar (TL, Opsiyonel)', required: false, aliases: ['ticari_borclar_tl', 'payables_try', 'borclar_tl', 'ticari_borclar', 'borclar', 'payables'] }},
];

function _normHeader(s) {{
  return String(s ?? '').trim().toLowerCase()
    .replace(/ğ/g, 'g').replace(/ü/g, 'u').replace(/ş/g, 's')
    .replace(/ı/g, 'i').replace(/İ/g, 'i').replace(/ö/g, 'o').replace(/ç/g, 'c')
    .replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '');
}}

function _parseSmartNumber(v) {{
  if (typeof v === 'number') return isFinite(v) ? v : NaN;
  if (v === undefined || v === null) return NaN;
  let s = String(v).trim().replace(/^"|"$/g, '').replace(/[₺$€\\s]/g, '');
  if (!s) return NaN;
  const hasComma = s.includes(',');
  const hasDot = s.includes('.');
  if (hasComma && hasDot) {{
    // Son ayraç ondalık ayracıdır (1.234.567,89 -> TR; 1,234,567.89 -> US)
    if (s.lastIndexOf(',') > s.lastIndexOf('.')) {{
      s = s.replace(/\\./g, '').replace(',', '.');
    }} else {{
      s = s.replace(/,/g, '');
    }}
  }} else if (hasComma) {{
    const parts = s.split(',');
    if (parts.length === 2 && parts[1].length <= 2) s = s.replace(',', '.');
    else s = s.replace(/,/g, '');
  }} else if (hasDot) {{
    const parts = s.split('.');
    if (parts.length > 2 || (parts.length === 2 && parts[1].length === 3 && parts[0].length <= 3)) {{
      s = s.replace(/\\./g, '');
    }}
  }}
  return Number(s);
}}

function _parseSmartDate(v) {{
  if (v instanceof Date && !isNaN(v.getTime())) {{
    const y = v.getFullYear();
    const m = String(v.getMonth() + 1).padStart(2, '0');
    const d = String(v.getDate()).padStart(2, '0');
    return `${{y}}-${{m}}-${{d}}`;
  }}
  if (typeof v === 'number' && v > 20000 && v < 80000) {{
    // Excel seri tarihi (1899-12-30 baz)
    const dt = new Date(Math.round((v - 25569) * 86400 * 1000));
    if (!isNaN(dt.getTime())) {{
      return `${{dt.getUTCFullYear()}}-${{String(dt.getUTCMonth() + 1).padStart(2, '0')}}-01`;
    }}
  }}
  const s = String(v ?? '').trim().replace(/^"|"$/g, '');
  if (!s) return '';
  let m = s.match(/^(\\d{{4}})[-./](\\d{{1,2}})(?:[-./](\\d{{1,2}}))?$/);
  if (m) return `${{m[1]}}-${{m[2].padStart(2, '0')}}-${{(m[3] || '01').padStart(2, '0')}}`;
  m = s.match(/^(\\d{{1,2}})[-./](\\d{{1,2}})[-./](\\d{{4}})$/);
  if (m) return `${{m[3]}}-${{m[2].padStart(2, '0')}}-${{m[1].padStart(2, '0')}}`;
  m = s.match(/^(\\d{{1,2}})[-./](\\d{{4}})$/);
  if (m) return `${{m[2]}}-${{m[1].padStart(2, '0')}}-01`;
  // Türkçe ay adları ("Ocak 2025", "Şub 2025" vb.)
  const trMonths = {{ oca: '01', sub: '02', mar: '03', nis: '04', may: '05', haz: '06', tem: '07', agu: '08', eyl: '09', eki: '10', kas: '11', ara: '12' }};
  const norm = _normHeader(s);
  const ymMatch = norm.match(/([a-z]{{3}})[a-z]*_?(\\d{{4}})/) || norm.match(/(\\d{{4}})_?([a-z]{{3}})/);
  if (ymMatch) {{
    const monKey = isNaN(Number(ymMatch[1])) ? ymMatch[1] : ymMatch[2];
    const yr = isNaN(Number(ymMatch[1])) ? ymMatch[2] : ymMatch[1];
    if (trMonths[monKey]) return `${{yr}}-${{trMonths[monKey]}}-01`;
  }}
  return s;
}}

function autoDetectColumns(headers) {{
  const normHeaders = headers.map(_normHeader);
  const map = {{}};
  ERP_FIELD_DEFS.forEach(def => {{
    let idx = normHeaders.findIndex(h => def.aliases.includes(h));
    if (idx < 0) {{
      idx = normHeaders.findIndex(h => def.aliases.some(a => a.length >= 3 && (h.includes(a) || a.includes(h))));
    }}
    map[def.key] = idx;
  }});
  return map;
}}

function parseRowsWithMapping(rawRows, colMap) {{
  if (colMap.date < 0 || colMap.rev < 0 || colMap.cogs < 0 || colMap.opex < 0) {{
    throw new Error('Zorunlu kolonlar eşleşmedi: Tarih, Ciro, SMM/COGS ve OPEX kolonlarını seçin.');
  }}
  const parsed = [];
  for (let i = 0; i < rawRows.length; i++) {{
    const parts = rawRows[i];
    if (!parts || parts.length === 0) continue;
    const dStr = _parseSmartDate(parts[colMap.date]);
    const rev = _parseSmartNumber(parts[colMap.rev]);
    const cogs = _parseSmartNumber(parts[colMap.cogs]);
    const opex = _parseSmartNumber(parts[colMap.opex]);
    if (!dStr || isNaN(rev) || rev <= 0 || isNaN(cogs) || isNaN(opex)) continue;
    const volRaw = colMap.vol >= 0 ? _parseSmartNumber(parts[colMap.vol]) : NaN;
    const recRaw = colMap.rec >= 0 ? _parseSmartNumber(parts[colMap.rec]) : NaN;
    const invRaw = colMap.inv >= 0 ? _parseSmartNumber(parts[colMap.inv]) : NaN;
    const payRaw = colMap.pay >= 0 ? _parseSmartNumber(parts[colMap.pay]) : NaN;
    const vol = !isNaN(volRaw) && volRaw > 0 ? volRaw : rev / 50000;
    const rec = !isNaN(recRaw) && recRaw >= 0 ? recRaw : (rev / 30) * 90;
    const inv = !isNaN(invRaw) && invRaw >= 0 ? invRaw : (cogs / 30) * 48;
    const pay = !isNaN(payRaw) && payRaw >= 0 ? payRaw : (cogs / 30) * 52;
    const gp = rev - cogs;
    const ebitda = gp - opex;
    parsed.push({{
      date: dStr, rev, cogs, opex, vol, rec, inv, pay,
      gmPct: (gp / rev) * 100,
      ebitdaPct: (ebitda / rev) * 100,
      dso: Math.min(Math.max((rec / rev) * 30, 5), 365),
      dio: Math.min(Math.max((inv / Math.max(cogs, 1)) * 30, 0), 365),
      dpo: Math.min(Math.max((pay / Math.max(cogs, 1)) * 30, 0), 365),
    }});
  }}
  if (parsed.length < 3) throw new Error('Geçerli en az 3 aylık veri satırı bulunamadı. Kolon eşleştirmesini kontrol edin.');
  return parsed;
}}

function extractCsvTable(text, fileName) {{
  const clean = text.replace(/^\\uFEFF/, '').trim();
  const rawLines = clean.split(/\\r?\\n/).filter(l => l.trim().length > 0);
  if (rawLines.length < 4) throw new Error('CSV dosyasında en az 3 aylık veri satırı olmalıdır.');
  const sep = (rawLines[0].split(';').length > rawLines[0].split(',').length) ? ';' : ',';
  const headers = rawLines[0].split(sep).map(h => h.trim().replace(/^"|"$/g, ''));
  const rows = rawLines.slice(1).map(l => l.split(sep).map(c => c.trim().replace(/^"|"$/g, '')));
  return {{ headers, rows, fileName, sheetName: null }};
}}

function extractExcelTable(arrayBuffer, fileName) {{
  if (typeof XLSX === 'undefined') {{
    throw new Error('Excel okuyucu (SheetJS) yüklenemedi. İnternet bağlantınızı kontrol edin veya dosyanızı CSV olarak yükleyin.');
  }}
  const wb = XLSX.read(arrayBuffer, {{ type: 'array', cellDates: true }});
  if (!wb.SheetNames || wb.SheetNames.length === 0) throw new Error('Excel dosyasında sayfa bulunamadı.');
  let bestSheet = wb.SheetNames[0];
  let bestAoA = [];
  for (const sn of wb.SheetNames) {{
    const aoa = XLSX.utils.sheet_to_json(wb.Sheets[sn], {{ header: 1, raw: true, defval: '' }});
    const nonEmpty = aoa.filter(r => r.some(c => String(c ?? '').trim() !== ''));
    if (nonEmpty.length > bestAoA.length) {{
      bestSheet = sn;
      bestAoA = nonEmpty;
    }}
  }}
  if (bestAoA.length < 4) throw new Error('Excel sayfasında en az 3 aylık veri satırı bulunamadı.');
  // Başlık satırını bul (en az 3 metin hücresi içeren ilk satır)
  let headerRowIdx = 0;
  for (let i = 0; i < Math.min(bestAoA.length, 10); i++) {{
    const strCount = bestAoA[i].filter(c => typeof c === 'string' && c.trim().length > 0).length;
    if (strCount >= 3) {{ headerRowIdx = i; break; }}
  }}
  const headers = bestAoA[headerRowIdx].map((h, idx) => String(h ?? '').trim() || `Kolon_${{idx + 1}}`);
  const rows = bestAoA.slice(headerRowIdx + 1).filter(r => r.some(c => String(c ?? '').trim() !== ''));
  return {{ headers, rows, fileName, sheetName: bestSheet }};
}}

function openColMapper(tableObj, detectedMap, reasonText = '') {{
  PENDING_UPLOAD_TABLE = tableObj;
  const box = document.getElementById('colMapperBox');
  const titleEl = document.getElementById('colMapperTitle');
  const subEl = document.getElementById('colMapperSub');
  const gridEl = document.getElementById('colMapperGrid');
  const prevEl = document.getElementById('colMapperPreview');
  const btnEl = document.getElementById('btnToggleMapper');
  if (btnEl) btnEl.style.display = 'inline-block';
  if (!box || !gridEl || !prevEl) return;

  const sheetInfo = tableObj.sheetName ? ` · Sayfa: ${{tableObj.sheetName}}` : '';
  if (titleEl) titleEl.textContent = `Kolon Eşleştirme — ${{tableObj.fileName}}${{sheetInfo}} (${{tableObj.rows.length}} satır)`;
  if (subEl) subEl.textContent = reasonText || 'Otomatik eşleştirilen kolonları kontrol edin veya Logo/Mikro/SAP başlıklarınıza göre güncelleyin.';

  const optionsHtml = (selectedIdx) => {{
    let opts = `<option value="-1" ${{selectedIdx < 0 ? 'selected' : ''}}>— Eşleştirilmedi —</option>`;
    tableObj.headers.forEach((h, idx) => {{
      opts += `<option value="${{idx}}" ${{idx === selectedIdx ? 'selected' : ''}}>${{escapeHtml(h)}}</option>`;
    }});
    return opts;
  }};

  gridEl.innerHTML = ERP_FIELD_DEFS.map(def => `
    <div class="col-mapper-field">
      <label>${{def.label}} ${{def.required ? '<span class="req">*</span>' : ''}}</label>
      <select id="mapCol_${{def.key}}">${{optionsHtml(detectedMap[def.key] ?? -1)}}</select>
    </div>
  `).join('');

  const sampleRows = tableObj.rows.slice(0, 3);
  const headHtml = tableObj.headers.slice(0, 10).map(h => `<th>${{escapeHtml(h)}}</th>`).join('');
  const bodyHtml = sampleRows.map(r => `<tr>${{tableObj.headers.slice(0, 10).map((_, idx) => `<td>${{escapeHtml(String(r[idx] ?? '').slice(0, 24))}}</td>`).join('')}}</tr>`).join('');
  prevEl.innerHTML = `<table><thead><tr>${{headHtml}}</tr></thead><tbody>${{bodyHtml}}</tbody></table>`;
  box.classList.add('open');
}}

function closeColMapper() {{
  document.getElementById('colMapperBox')?.classList.remove('open');
}}

function toggleColMapper() {{
  if (!PENDING_UPLOAD_TABLE) return;
  const box = document.getElementById('colMapperBox');
  if (!box) return;
  if (box.classList.contains('open')) box.classList.remove('open');
  else box.classList.add('open');
}}

function applyMappedTable() {{
  const statusEl = document.getElementById('csvUploadStatus');
  if (!PENDING_UPLOAD_TABLE) return;
  try {{
    const colMap = {{}};
    ERP_FIELD_DEFS.forEach(def => {{
      colMap[def.key] = Number(document.getElementById(`mapCol_${{def.key}}`)?.value ?? -1);
    }});
    const parsedRows = parseRowsWithMapping(PENDING_UPLOAD_TABLE.rows, colMap);
    applyParsedErpRows(parsedRows, PENDING_UPLOAD_TABLE.fileName, PENDING_UPLOAD_TABLE.sheetName);
    closeColMapper();
  }} catch (err) {{
    if (statusEl) statusEl.innerHTML = `<span class="neg"><strong>Hata:</strong> ${{err.message}}</span>`;
  }}
}}

function parseCsvText(text) {{
  const tbl = extractCsvTable(text, 'csv');
  const map = autoDetectColumns(tbl.headers);
  return parseRowsWithMapping(tbl.rows, map);
}}

// --- Tarayıcı İçi Saf JS OLS + Newey-West (HAC) + Kesin Student-t ---
function _logGammaJs(z) {{
  const g = 7;
  const p = [
    0.99999999999980993, 676.5203681218851, -1259.1392167224028,
    771.32342877765313, -176.61502916214059, 12.507343278686905,
    -0.13857109526572012, 9.9843695780195716e-6, 1.5056327351493116e-7
  ];
  if (z < 0.5) return Math.log(Math.PI / Math.sin(Math.PI * z)) - _logGammaJs(1 - z);
  z -= 1;
  let x = p[0];
  for (let i = 1; i < g + 2; i++) x += p[i] / (z + i);
  const t = z + g + 0.5;
  return 0.5 * Math.log(2 * Math.PI) + (z + 0.5) * Math.log(t) - t + Math.log(x);
}}

function _betacfJs(a, b, x) {{
  const maxIter = 200, eps = 3e-12, fpmin = 1e-30;
  let qab = a + b, qap = a + 1, qam = a - 1;
  let c = 1, d = 1 - qab * x / qap;
  if (Math.abs(d) < fpmin) d = fpmin;
  d = 1 / d;
  let h = d;
  for (let m = 1; m <= maxIter; m++) {{
    const m2 = 2 * m;
    let aa = m * (b - m) * x / ((qam + m2) * (a + m2));
    d = 1 + aa * d; if (Math.abs(d) < fpmin) d = fpmin;
    c = 1 + aa / c; if (Math.abs(c) < fpmin) c = fpmin;
    d = 1 / d;
    h *= d * c;
    aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2));
    d = 1 + aa * d; if (Math.abs(d) < fpmin) d = fpmin;
    c = 1 + aa / c; if (Math.abs(c) < fpmin) c = fpmin;
    d = 1 / d;
    const del = d * c;
    h *= del;
    if (Math.abs(del - 1) < eps) break;
  }}
  return h;
}}

function _regIncBetaJs(x, a, b) {{
  if (x <= 0) return 0;
  if (x >= 1) return 1;
  const bt = Math.exp(_logGammaJs(a + b) - _logGammaJs(a) - _logGammaJs(b) + a * Math.log(x) + b * Math.log(1 - x));
  if (x < (a + 1) / (a + b + 2)) return bt * _betacfJs(a, b, x) / a;
  return 1 - bt * _betacfJs(b, a, 1 - x) / b;
}}

function _twoSidedTPJs(tStat, df) {{
  if (!isFinite(tStat) || df <= 0) return 1.0;
  const x = df / (df + tStat * tStat);
  return Math.min(1.0, Math.max(0.0, _regIncBetaJs(x, df / 2, 0.5)));
}}

function _invertMatrixJs(M) {{
  const n = M.length;
  const A = M.map((row, i) => [...row, ...Array.from({{ length: n }}, (_, j) => (i === j ? 1 : 0))]);
  for (let col = 0; col < n; col++) {{
    let pivot = col;
    for (let r = col + 1; r < n; r++) {{
      if (Math.abs(A[r][col]) > Math.abs(A[pivot][col])) pivot = r;
    }}
    if (Math.abs(A[pivot][col]) < 1e-12) return null;
    [A[col], A[pivot]] = [A[pivot], A[col]];
    const div = A[col][col];
    for (let j = 0; j < 2 * n; j++) A[col][j] /= div;
    for (let r = 0; r < n; r++) {{
      if (r === col) continue;
      const f = A[r][col];
      for (let j = 0; j < 2 * n; j++) A[r][j] -= f * A[col][j];
    }}
  }}
  return A.map(row => row.slice(n));
}}

function fitBrowserOlsHac(yArr, XRows, featureNames, alpha = 0.10, maxlags = 3) {{
  const n = yArr.length;
  const k = featureNames.length + 1;
  if (n <= k + 2) return null;
  const X = XRows.map(r => [1, ...r]);

  // XtX ve Xty
  const XtX = Array.from({{ length: k }}, () => Array(k).fill(0));
  const Xty = Array(k).fill(0);
  for (let i = 0; i < n; i++) {{
    for (let a = 0; a < k; a++) {{
      Xty[a] += X[i][a] * yArr[i];
      for (let b = 0; b < k; b++) XtX[a][b] += X[i][a] * X[i][b];
    }}
  }}
  const XtXInv = _invertMatrixJs(XtX);
  if (!XtXInv) return null;

  const beta = Array(k).fill(0);
  for (let a = 0; a < k; a++) {{
    for (let b = 0; b < k; b++) beta[a] += XtXInv[a][b] * Xty[b];
  }}

  const yMean = yArr.reduce((s, v) => s + v, 0) / n;
  let ssRes = 0, ssTot = 0, dwNum = 0;
  const resid = Array(n).fill(0);
  for (let i = 0; i < n; i++) {{
    let yHat = 0;
    for (let a = 0; a < k; a++) yHat += X[i][a] * beta[a];
    resid[i] = yArr[i] - yHat;
    ssRes += resid[i] * resid[i];
    ssTot += (yArr[i] - yMean) ** 2;
    if (i > 0) dwNum += (resid[i] - resid[i - 1]) ** 2;
  }}
  const r2 = ssTot > 0 ? 1 - ssRes / ssTot : 0;
  const dw = ssRes > 0 ? dwNum / ssRes : 2.0;

  // Newey-West (HAC) Bartlett çekirdekli kovaryans matrisi
  const L = Math.min(maxlags, Math.max(1, Math.floor(n / 4)));
  const S = Array.from({{ length: k }}, () => Array(k).fill(0));
  for (let i = 0; i < n; i++) {{
    const e2 = resid[i] * resid[i];
    for (let a = 0; a < k; a++) {{
      for (let b = 0; b < k; b++) S[a][b] += e2 * X[i][a] * X[i][b];
    }}
  }}
  for (let lag = 1; lag <= L; lag++) {{
    const w = 1 - lag / (L + 1);
    for (let i = lag; i < n; i++) {{
      const ee = resid[i] * resid[i - lag];
      for (let a = 0; a < k; a++) {{
        for (let b = 0; b < k; b++) {{
          S[a][b] += w * ee * (X[i][a] * X[i - lag][b] + X[i - lag][a] * X[i][b]);
        }}
      }}
    }}
  }}
  const dofScale = n / Math.max(n - k, 1);
  // cov = dofScale * XtXInv * S * XtXInv
  const tmp = Array.from({{ length: k }}, () => Array(k).fill(0));
  for (let a = 0; a < k; a++) {{
    for (let b = 0; b < k; b++) {{
      for (let c = 0; c < k; c++) tmp[a][b] += XtXInv[a][c] * S[c][b];
    }}
  }}
  const cov = Array.from({{ length: k }}, () => Array(k).fill(0));
  for (let a = 0; a < k; a++) {{
    for (let b = 0; b < k; b++) {{
      for (let c = 0; c < k; c++) cov[a][b] += tmp[a][c] * XtXInv[c][b];
      cov[a][b] *= dofScale;
    }}
  }}

  const df = n - k;
  const coefficients = {{ intercept: Number(beta[0].toFixed(4)) }};
  const significant_coefficients = {{ intercept: Number(beta[0].toFixed(4)) }};
  const p_values = {{}};
  const filtered_out_features = [];
  const p0 = _twoSidedTPJs(beta[0] / Math.sqrt(Math.max(cov[0][0], 1e-18)), df);
  p_values.intercept = Number(p0.toFixed(4));

  featureNames.forEach((name, idx) => {{
    const cVal = beta[idx + 1];
    const se = Math.sqrt(Math.max(cov[idx + 1][idx + 1], 1e-18));
    const pVal = _twoSidedTPJs(cVal / se, df);
    coefficients[name] = Number(cVal.toFixed(4));
    p_values[name] = Number(pVal.toFixed(4));
    if (pVal <= alpha) {{
      significant_coefficients[name] = Number(cVal.toFixed(4));
    }} else {{
      significant_coefficients[name] = 0.0;
      filtered_out_features.push(name);
    }}
  }});

  return {{
    n_obs: n,
    r_squared: Number(r2.toFixed(4)),
    r2: Number(r2.toFixed(4)),
    durbin_watson: Number(dw.toFixed(3)),
    hac_maxlags: L,
    coefficients,
    significant_coefficients,
    p_values,
    filtered_out_features,
  }};
}}

function reestimateCustomOls(rows) {{
  if (!rows || !rows.length) return '';
  const byYm = new Map(rows.map(r => [r.date.slice(0, 7), r]));
  const matchedPairs = [];
  DATA.timeseries.forEach(tsRow => {{
    const match = byYm.get(tsRow.date.slice(0, 7));
    if (match) matchedPairs.push({{ ts: tsRow, erp: match }});
  }});

  const sec = resolveSectorSeries(getActiveProfile());
  const isTms = ACCOUNTING_BASIS === 'tms29_vuk';

  if (matchedPairs.length >= 12) {{
    const validDso = matchedPairs.filter(p =>
      isFinite(p.erp.dso) && isFinite(p.ts.commercial_loan_rate_lag1) &&
      isFinite(p.ts.fx_basket_mom_pct) && (isTms || isFinite(p.ts.tufe_mom_pct))
    );
    const dsoRes = validDso.length >= 12 ? (isTms ? fitBrowserOlsHac(
      validDso.map(p => p.erp.dso),
      validDso.map(p => [p.ts.commercial_loan_rate_lag1, p.ts.fx_basket_mom_pct]),
      ['commercial_loan_rate_lag1', 'fx_basket_mom_pct']
    ) : fitBrowserOlsHac(
      validDso.map(p => p.erp.dso),
      validDso.map(p => [p.ts.commercial_loan_rate_lag1, p.ts.tufe_mom_pct, p.ts.fx_basket_mom_pct]),
      ['commercial_loan_rate_lag1', 'tufe_mom_pct', 'fx_basket_mom_pct']
    )) : null;

    const diffY = [], diffX = [];
    for (let i = 1; i < validDso.length; i++) {{
      diffY.push(validDso[i].erp.dso - validDso[i - 1].erp.dso);
      diffX.push([
        validDso[i].ts.commercial_loan_rate_lag1 - validDso[i - 1].ts.commercial_loan_rate_lag1,
        validDso[i].ts.fx_basket_mom_pct - validDso[i - 1].ts.fx_basket_mom_pct,
      ]);
    }}
    const diffRes = diffY.length >= 10 ? fitBrowserOlsHac(diffY, diffX, ['loan_rate_lag1_diff', 'fx_basket_diff']) : null;

    const validVol = matchedPairs.filter(p =>
      isFinite(p.erp.vol) && isFinite(p.ts.commercial_loan_rate_lag1) &&
      isFinite(p.ts[sec.sueKey]) && isFinite(p.ts.kko_rate) && isFinite(p.ts.rkge_index)
    );
    const volRes = validVol.length >= 12 ? fitBrowserOlsHac(
      validVol.map(p => p.erp.vol),
      validVol.map(p => [p.ts.commercial_loan_rate_lag1, p.ts[sec.sueKey], p.ts.kko_rate, p.ts.rkge_index]),
      ['commercial_loan_rate_lag1', sec.sueKey, 'kko_rate', 'rkge_index']
    ) : null;

    const validGm = matchedPairs.filter(p =>
      isFinite(p.erp.gmPct) && isFinite(p.ts.fx_basket_mom_pct) &&
      (isTms || (isFinite(p.ts[sec.ufeMomKey]) && isFinite(p.ts.tufe_mom_pct)))
    );
    const gmRes = validGm.length >= 12 ? (isTms ? fitBrowserOlsHac(
      validGm.map(p => p.erp.gmPct),
      validGm.map(p => [p.ts.fx_basket_mom_pct]),
      ['fx_basket_mom_pct']
    ) : fitBrowserOlsHac(
      validGm.map(p => p.erp.gmPct),
      validGm.map(p => [p.ts[sec.ufeMomKey], p.ts.fx_basket_mom_pct, p.ts.tufe_mom_pct]),
      [sec.ufeMomKey, 'fx_basket_mom_pct', 'tufe_mom_pct']
    )) : null;

    if (dsoRes) {{
      DATA.base_params.dso_rate_coef = dsoRes.significant_coefficients.commercial_loan_rate_lag1 ?? 0;
      DATA.base_params.dso_tufe_coef = isTms ? 0 : (dsoRes.significant_coefficients.tufe_mom_pct ?? 0);
      DATA.base_params.dso_fx_coef = dsoRes.significant_coefficients.fx_basket_mom_pct ?? 0;
      if (!DATA.stress.econometric_models) DATA.stress.econometric_models = {{}};
      DATA.stress.econometric_models.dso_model = dsoRes;
    }}
    if (diffRes && DATA.stress.econometric_models) {{
      DATA.stress.econometric_models.dso_first_diff_check = diffRes;
    }}
    if (volRes) {{
      DATA.base_params.vol_rate_coef = volRes.significant_coefficients.commercial_loan_rate_lag1 ?? 0;
      if (DATA.stress.econometric_models) DATA.stress.econometric_models.sales_volume_model = volRes;
    }}
    if (gmRes && DATA.stress.econometric_models) {{
      DATA.stress.econometric_models.gross_margin_model = gmRes;
    }}
    CUSTOM_OLS_STATUS = {{ mode: 'reestimated', n: matchedPairs.length }};
    return ` · Canlı Newey-West OLS (${{matchedPairs.length}} eşleşen ay${{isTms ? ', TMS 29 enflasyon arındırmalı' : ''}}) yenilendi`;
  }} else {{
    CUSTOM_OLS_STATUS = {{ mode: 'sector_default', n: matchedPairs.length }};
    return ` · Eşleşen ay (${{matchedPairs.length}} &lt; 12) az olduğu için sektör OLS katsayıları korundu`;
  }}
}}

function applyParsedErpRows(rows, fileName, sheetName = null) {{
  const statusEl = document.getElementById('csvUploadStatus');
  LAST_PARSED_ERP_ROWS = rows;
  LAST_PARSED_ERP_META = {{ fileName, sheetName }};
  const recent = rows.slice(-3);
  const avg = (arr, fn) => arr.reduce((s, r) => s + fn(r), 0) / arr.length;
  DATA.base_params.base_rev = avg(recent, r => r.rev) / 1e6;
  DATA.base_params.base_cogs = avg(recent, r => r.cogs) / 1e6;
  DATA.base_params.base_opex = avg(recent, r => r.opex) / 1e6;
  DATA.base_params.base_gm_pct = avg(recent, r => r.gmPct);
  DATA.base_params.base_dso = avg(recent, r => r.dso);
  DATA.base_params.base_dio = avg(recent, r => r.dio);
  DATA.base_params.base_dpo = avg(recent, r => r.dpo);
  DATA.base_params.base_vol = avg(recent, r => r.vol);

  const byYm = new Map(rows.map(r => [r.date.slice(0, 7), r]));
  DATA.timeseries.forEach(tsRow => {{
    const match = byYm.get(tsRow.date.slice(0, 7));
    if (match) {{
      tsRow.gross_margin_pct = Number(match.gmPct.toFixed(2));
      tsRow.ebitda_margin_pct = Number(match.ebitdaPct.toFixed(2));
      tsRow.dso_days = Number(match.dso.toFixed(1));
      tsRow.revenue_mn_try = Number((match.rev / 1e6).toFixed(2));
    }}
  }});

  DATA.summary.company_data_source = `tarayici_erp:${{fileName}}`;
  IS_CUSTOM_COMPANY = true;
  CUSTOM_ROW_COUNT = rows.length;

  // Şirket ciro ölçeğine göre bilanço, D&A, kredi limiti ve teklif parametre çubuklarını uyarla
  const revScale = Math.max(DATA.base_params.base_rev / DEFAULT_BASE_REV, 0.15);
  const scaledOpenFx = Math.min(Math.max(Math.round((5.0 * revScale) * 2) / 2, 0.5), 25);
  const scaledDa = Math.min(Math.max(Math.round((DATA.base_params.base_rev * 0.02) * 2) / 2, 0.5), 20);
  const scaledCreditLim = Math.min(Math.max(Math.round((450 * revScale) / 25) * 25, 100), 1200);
  const scaledInitCash = Math.min(Math.max(Math.round((50 * revScale) / 5) * 5, 5), 300);
  const scaledDebtRepay = Math.min(Math.max(Math.round(8 * revScale), 1), 50);
  const scaledDealAmt = Math.min(Math.max(Math.round((10 * revScale) * 2) / 2, 1), 50);
  ACTIVE_DEFAULT_OPEN_FX = scaledOpenFx;
  ACTIVE_DEFAULT_DA = scaledDa;
  DATA.base_params.base_da = scaledDa;
  document.getElementById('slOpenFx').value = scaledOpenFx;
  document.getElementById('slDa').value = scaledDa;
  document.getElementById('slCreditLimit').value = scaledCreditLim;
  document.getElementById('slInitCash').value = scaledInitCash;
  document.getElementById('slDebtRepay').value = scaledDebtRepay;
  document.getElementById('slDealAmt').value = scaledDealAmt;

  const olsNote = reestimateCustomOls(rows);
  const sheetTxt = sheetName ? ` [${{sheetName}}]` : '';
  if (statusEl) {{
    statusEl.innerHTML = `<span class="pos"><strong>Yüklendi:</strong> ${{escapeHtml(fileName)}}${{escapeHtml(sheetTxt)}} (${{rows.length}} ay · Son 3 ay ort. Ciro ${{fmt(DATA.base_params.base_rev, 1)}} M₺ · Brüt Marj %${{fmt(DATA.base_params.base_gm_pct, 1)}} · DSO ${{fmt(DATA.base_params.base_dso, 1)}} gün · D&amp;A ${{fmt(scaledDa, 1)}} M₺, kredi limiti ${{scaledCreditLim}} M₺, açık FX ${{fmt(scaledOpenFx, 1)}} M$${{olsNote}})</span>`;
  }}

  initHeaderAndAgent();
  initDealDefaults();
  renderTrendChart();
  onCfoParamChange();
  recalcDeal();
}}

function applyUploadedCsv(file) {{
  const statusEl = document.getElementById('csvUploadStatus');
  const isExcel = /\\.(xlsx|xls)$/i.test(file.name);
  const reader = new FileReader();
  reader.onload = (e) => {{
    try {{
      const tableObj = isExcel
        ? extractExcelTable(e.target.result, file.name)
        : extractCsvTable(e.target.result, file.name);
      const detected = autoDetectColumns(tableObj.headers);
      PENDING_UPLOAD_TABLE = tableObj;
      const btnEl = document.getElementById('btnToggleMapper');
      if (btnEl) btnEl.style.display = 'inline-block';

      const missingReq = ERP_FIELD_DEFS.filter(d => d.required && detected[d.key] < 0);
      if (missingReq.length > 0) {{
        openColMapper(
          tableObj,
          detected,
          `Bazı zorunlu kolonlar otomatik eşleşmedi (${{missingReq.map(d => d.label).join(', ')}}). Aşağıdan seçip "Eşleştirmeyi Uygula" butonuna basın.`
        );
        if (statusEl) {{
          statusEl.innerHTML = `<span class="warn"><strong>Kolon Eşleştirme Gerekli:</strong> ${{escapeHtml(file.name)}} okundu (${{tableObj.rows.length}} satır). Aşağıdaki panelden kolonları seçip uygulayın.</span>`;
        }}
        return;
      }}
      // Tüm zorunlu kolonlar eşleşti: hemen uygula, yine de düzenleme panelini hazır tut
      openColMapper(tableObj, detected);
      closeColMapper();
      const parsedRows = parseRowsWithMapping(tableObj.rows, detected);
      applyParsedErpRows(parsedRows, tableObj.fileName, tableObj.sheetName);
    }} catch (err) {{
      if (statusEl) statusEl.innerHTML = `<span class="neg"><strong>Hata:</strong> ${{err.message}}</span>`;
    }}
  }};
  if (isExcel) reader.readAsArrayBuffer(file);
  else reader.readAsText(file, 'utf-8');
}}

function handleCsvUpload(evt) {{
  const file = evt.target.files?.[0];
  if (file) applyUploadedCsv(file);
  evt.target.value = '';
}}

function initCsvDropZone() {{
  const dz = document.getElementById('csvDropZone');
  if (!dz) return;
  dz.addEventListener('dragover', (e) => {{ e.preventDefault(); dz.classList.add('dragover'); }});
  dz.addEventListener('dragleave', () => dz.classList.remove('dragover'));
  dz.addEventListener('drop', (e) => {{
    e.preventDefault();
    dz.classList.remove('dragover');
    const file = e.dataTransfer?.files?.[0];
    if (file) applyUploadedCsv(file);
  }});
}}

let ACTIVE_SEG_VIEW = 'customer';
let SEG_EDIT_MODE = false;

const DEFAULT_CUSTOMER_SEGMENTS = [
  {{ name: 'A — Büyük Sanayi / OEM Hesaplar', share: 0.44, dsoOff: 16, gmOff: -2.2, passFactor: 0.85, action: 'DBS geçişi + 7–14 gün kur eskalasyonu' }},
  {{ name: 'B — Orta Ölçekli Üreticiler', share: 0.31, dsoOff: -4, gmOff: 0.8, passFactor: 1.00, action: '%2–3 peşin iskonto & kademeli vade kısaltma' }},
  {{ name: 'C — Bölgesel Dağıtıcı & KOBİ', share: 0.15, dsoOff: -24, gmOff: 3.4, passFactor: 1.10, action: 'Kredi limiti kontrolü + hızlı tahsilat koruma' }},
  {{ name: 'İhracat / Döviz Endeksli Müşteriler', share: 0.10, dsoOff: -26, gmOff: 2.6, passFactor: 1.35, action: 'Öncelikli büyüme & doğal FX hedge payını artır' }},
];

const DEFAULT_PRODUCT_SEGMENTS = [
  {{ name: 'Temel Solventler & Emtia Kimyasallar', share: 0.36, importShare: 0.85, gmOff: -4.5, dsoOff: 8, action: 'Fiyat revizyonunu haftalığa çek; düşük marjlı vadeyi kısalt' }},
  {{ name: 'Polimerler & Reçineler', share: 0.30, importShare: 0.75, gmOff: -0.5, dsoOff: 4, action: 'USD/EUR (%60/%40) eskalasyon + %50 forward hedge' }},
  {{ name: 'Özel Katkılar & Formülasyonlar', share: 0.22, importShare: 0.58, gmOff: 5.5, dsoOff: -10, action: 'Satış ekibi prim ağırlığını bu yüksek marjlı gruba kaydır' }},
  {{ name: 'Yüzey İşlem & Teknik Kimyasallar', share: 0.12, importShare: 0.48, gmOff: 4.8, dsoOff: -14, action: 'Çapraz satış ve uzun dönemli teknik hizmet sözleşmesi' }},
];

let CUSTOMER_SEGMENTS = DEFAULT_CUSTOMER_SEGMENTS.map(s => ({{ ...s }}));
let PRODUCT_SEGMENTS = DEFAULT_PRODUCT_SEGMENTS.map(s => ({{ ...s }}));

function toggleSegmentEditor() {{
  SEG_EDIT_MODE = !SEG_EDIT_MODE;
  const btn = document.getElementById('btnSegEdit');
  if (btn) btn.textContent = SEG_EDIT_MODE ? 'Düzenlemeyi Bitir' : 'Segmentleri Düzenle';
  recalculate();
}}

function resetSegments() {{
  const prof = getActiveProfile();
  CUSTOMER_SEGMENTS = prof.customerSegments.map(s => ({{ ...s }}));
  PRODUCT_SEGMENTS = prof.productSegments.map(s => ({{ ...s }}));
  SEG_EDIT_MODE = false;
  const btn = document.getElementById('btnSegEdit');
  if (btn) btn.textContent = 'Segmentleri Düzenle';
  recalculate();
}}

function updateSegField(kind, idx, field, rawVal) {{
  const val = Number(rawVal);
  if (isNaN(val)) return;
  const list = kind === 'customer' ? CUSTOMER_SEGMENTS : PRODUCT_SEGMENTS;
  if (!list[idx]) return;
  if (field === 'share') list[idx].share = Math.max(val, 0) / 100.0;
  else if (field === 'importShare') list[idx].importShare = Math.min(Math.max(val, 0), 100) / 100.0;
  else list[idx][field] = val;
  recalculate();
}}

function switchSegmentView(mode) {{
  ACTIVE_SEG_VIEW = mode;
  document.getElementById('tabCustomer').classList.toggle('active', mode === 'customer');
  document.getElementById('tabProduct').classList.toggle('active', mode === 'product');
  const tabComm = document.getElementById('tabCommission');
  if (tabComm) tabComm.classList.toggle('active', mode === 'commission');
  const commBar = document.getElementById('commissionControls');
  if (commBar) commBar.style.display = mode === 'commission' ? 'grid' : 'none';
  recalculate();
}}

function renderSegments(sim, fx, rate, ppi, pass, dsoCut) {{
  const thead = document.getElementById('segmentTableHead');
  const tbody = document.getElementById('segmentTableBody');
  const insight = document.getElementById('segmentInsightBox');
  if (!thead || !tbody) return;

  const cfo = getCfoParams();
  const loanRate = Math.max(DATA.base_params.base_loan_rate + rate, 10.0);
  const monthlyRate = (loanRate / 100.0) / 12.0;

  if (ACTIVE_SEG_VIEW === 'customer') {{
    const totalShare = CUSTOMER_SEGMENTS.reduce((s, x) => s + x.share, 0) || 1.0;
    thead.innerHTML = `
      <tr>
        <th>Müşteri Segmenti</th>
        <th class="num">Ciro Payı (%)</th>
        <th class="num">Aylık Ciro (M₺)</th>
        <th class="num">Simüle Brüt Marj</th>
        <th class="num">Simüle DSO</th>
        <th class="num">Bağlı Alacak (M₺)</th>
        <th class="num">Finansman Sonrası Katkı</th>
        <th>Önerilen Saha Aksiyonu</th>
      </tr>`;

    let maxRecSeg = null;
    let bestNetSeg = null;
    const rowsHtml = CUSTOMER_SEGMENTS.map((seg, idx) => {{
      const normShare = seg.share / totalShare;
      const segRev = sim.rev * normShare;
      const fxDrag = (fx / 100.0) * (1 - seg.passFactor) * 14.0;
      const segGm = Math.max(Math.min(sim.gmPct + seg.gmOff - fxDrag, 85), -60);
      const segDso = Math.max(Math.min(sim.dso + seg.dsoOff, 365), 5);
      const segRec = (segRev / 30.0) * segDso;
      const segFinCost = segRec * cfo.creditShare * monthlyRate;
      const segFinPct = (segFinCost / Math.max(segRev, 0.01)) * 100.0;
      const netContribPct = segGm - segFinPct;

      if (!maxRecSeg || segRec > maxRecSeg.rec) maxRecSeg = {{ name: seg.name, rec: segRec, dso: segDso }};
      if (!bestNetSeg || netContribPct > bestNetSeg.net) bestNetSeg = {{ name: seg.name, net: netContribPct }};

      const gmCls = segGm >= 24 ? 'heat-good' : (segGm >= 19 ? 'heat-warn' : 'heat-bad');
      const dsoCls = segDso <= 85 ? 'heat-good' : (segDso <= 105 ? 'heat-warn' : 'heat-bad');
      const netCls = netContribPct >= 18 ? 'pos' : (netContribPct >= 13 ? 'warn' : 'neg');
      const shareCell = SEG_EDIT_MODE
        ? `<input type="number" min="0" max="100" step="1" value="${{Math.round(seg.share * 100)}}" onchange="updateSegField('customer', ${{idx}}, 'share', this.value)" style="width:58px;background:var(--surface-2);color:var(--text);border:1px solid var(--border);border-radius:6px;padding:3px 6px;text-align:right;" />`
        : `%${{Math.round(normShare * 100)}}`;
      const gmCell = SEG_EDIT_MODE
        ? `<input type="number" min="-15" max="15" step="0.5" value="${{seg.gmOff}}" onchange="updateSegField('customer', ${{idx}}, 'gmOff', this.value)" style="width:62px;background:var(--surface-2);color:var(--text);border:1px solid var(--border);border-radius:6px;padding:3px 6px;text-align:right;" title="Baz marja göre puan farkı" /> <span style="font-size:0.74rem;color:var(--muted);">(%${{fmt(segGm,1)}})</span>`
        : `<span class="heat-cell ${{gmCls}}">%${{fmt(segGm, 1)}}</span>`;
      const dsoCell = SEG_EDIT_MODE
        ? `<input type="number" min="-50" max="50" step="1" value="${{seg.dsoOff}}" onchange="updateSegField('customer', ${{idx}}, 'dsoOff', this.value)" style="width:58px;background:var(--surface-2);color:var(--text);border:1px solid var(--border);border-radius:6px;padding:3px 6px;text-align:right;" title="Baz DSO'ya göre gün farkı" /> <span style="font-size:0.74rem;color:var(--muted);">(${{fmt(segDso,0)}}g)</span>`
        : `<span class="heat-cell ${{dsoCls}}">${{fmt(segDso, 1)}} gün</span>`;
      return `
        <tr>
          <td style="font-weight:600;">${{seg.name}}</td>
          <td class="num">${{shareCell}}</td>
          <td class="num">${{fmt(segRev, 1)}}</td>
          <td class="num">${{gmCell}}</td>
          <td class="num">${{dsoCell}}</td>
          <td class="num">${{fmt(segRec, 1)}}</td>
          <td class="num ${{netCls}}" style="font-weight:700;">%${{fmt(netContribPct, 1)}}</td>
          <td style="font-size:0.82rem;color:#cbd5e1;">${{seg.action}}</td>
        </tr>`;
    }}).join('');
    tbody.innerHTML = rowsHtml;
    const normNote = Math.abs(totalShare - 1.0) > 0.005 ? ` <em>(Girilen paylar toplamı %${{Math.round(totalShare * 100)}}; hesaplamada %100’e normalize edildi.)</em>` : '';
    insight.innerHTML = `<strong>Saha Önceliği (Müşteri Kırılımı):</strong> En yüksek alacak yükü <strong>${{maxRecSeg.name}}</strong> segmentinde (<strong>${{fmt(maxRecSeg.rec, 1)}} M₺</strong> bağlı alacak · <strong>${{fmt(maxRecSeg.dso, 1)}} gün</strong> DSO). Finansman sonrası en yüksek net katkı <strong>${{bestNetSeg.name}}</strong> (<strong>%${{fmt(bestNetSeg.net, 1)}}</strong>) grubundan geliyor.${{normNote}}`;
  }} else if (ACTIVE_SEG_VIEW === 'product') {{
    const totalShare = PRODUCT_SEGMENTS.reduce((s, x) => s + x.share, 0) || 1.0;
    thead.innerHTML = `
      <tr>
        <th>Ürün Grubu</th>
        <th class="num">Ciro Payı (%)</th>
        <th class="num">Aylık Ciro (M₺)</th>
        <th class="num">İthal Girdi Payı</th>
        <th class="num">Simüle Brüt Marj</th>
        <th class="num">Aylık Brüt Kâr (M₺)</th>
        <th class="num">Finansman Sonrası Katkı</th>
        <th>Önerilen Ticari Strateji</th>
      </tr>`;

    let weakestProd = null;
    let bestProd = null;
    const rowsHtml = PRODUCT_SEGMENTS.map((seg, idx) => {{
      const normShare = seg.share / totalShare;
      const segRev = sim.rev * normShare;
      const fxExtraHit = (seg.importShare - cfo.importShare) * (fx / 100.0) * 65.0;
      const segGm = Math.max(Math.min(sim.gmPct + seg.gmOff - fxExtraHit, 85), -60);
      const segGp = segRev * (segGm / 100.0);
      const segDso = Math.min(Math.max(sim.dso + seg.dsoOff, 5), 365);
      const segRec = (segRev / 30.0) * segDso;
      const segFinPct = ((segRec * cfo.creditShare * monthlyRate) / Math.max(segRev, 0.01)) * 100.0;
      const netContribPct = segGm - segFinPct;

      if (!weakestProd || netContribPct < weakestProd.net) weakestProd = {{ name: seg.name, net: netContribPct, gm: segGm }};
      if (!bestProd || netContribPct > bestProd.net) bestProd = {{ name: seg.name, net: netContribPct }};

      const gmCls = segGm >= 25 ? 'heat-good' : (segGm >= 19 ? 'heat-warn' : 'heat-bad');
      const netCls = netContribPct >= 18 ? 'pos' : (netContribPct >= 13 ? 'warn' : 'neg');
      const shareCell = SEG_EDIT_MODE
        ? `<input type="number" min="0" max="100" step="1" value="${{Math.round(seg.share * 100)}}" onchange="updateSegField('product', ${{idx}}, 'share', this.value)" style="width:58px;background:var(--surface-2);color:var(--text);border:1px solid var(--border);border-radius:6px;padding:3px 6px;text-align:right;" />`
        : `%${{Math.round(normShare * 100)}}`;
      const impCell = SEG_EDIT_MODE
        ? `<input type="number" min="0" max="100" step="1" value="${{Math.round(seg.importShare * 100)}}" onchange="updateSegField('product', ${{idx}}, 'importShare', this.value)" style="width:58px;background:var(--surface-2);color:var(--text);border:1px solid var(--border);border-radius:6px;padding:3px 6px;text-align:right;" />`
        : `%${{Math.round(seg.importShare * 100)}}`;
      return `
        <tr>
          <td style="font-weight:600;">${{seg.name}}</td>
          <td class="num">${{shareCell}}</td>
          <td class="num">${{fmt(segRev, 1)}}</td>
          <td class="num">${{impCell}}</td>
          <td class="num"><span class="heat-cell ${{gmCls}}">%${{fmt(segGm, 1)}}</span></td>
          <td class="num">${{fmt(segGp, 1)}}</td>
          <td class="num ${{netCls}}" style="font-weight:700;">%${{fmt(netContribPct, 1)}}</td>
          <td style="font-size:0.82rem;color:#cbd5e1;">${{seg.action}}</td>
        </tr>`;
    }}).join('');
    tbody.innerHTML = rowsHtml;
    insight.innerHTML = `<strong>Portföy Önceliği (Ürün Grubu):</strong> Stres altında en kırılgan grup <strong>${{weakestProd.name}}</strong> (brüt marj <strong>%${{fmt(weakestProd.gm, 1)}}</strong>, finansman sonrası net katkı <strong>%${{fmt(weakestProd.net, 1)}}</strong>). En güçlü kârlılık kalkanı <strong>${{bestProd.name}}</strong> (<strong>%${{fmt(bestProd.net, 1)}}</strong>) grubunda.`;
  }} else {{
    // Satış Primi & Vade Düzeltmeli Teşvik Simülasyonu
    const revCommPct = Number(document.getElementById('slRevComm')?.value ?? 1.0);
    const netCommPct = Number(document.getElementById('slNetComm')?.value ?? 5.5);
    const lblRevC = document.getElementById('valRevComm');
    const lblNetC = document.getElementById('valNetComm');
    if (lblRevC) lblRevC.textContent = `%${{fmt(revCommPct, 1)}} ciro`;
    if (lblNetC) lblNetC.textContent = `%${{fmt(netCommPct, 1)}} net katkı`;

    const totalShare = CUSTOMER_SEGMENTS.reduce((s, x) => s + x.share, 0) || 1.0;
    thead.innerHTML = `
      <tr>
        <th>Müşteri Segmenti</th>
        <th class="num">Aylık Ciro (M₺)</th>
        <th class="num">Vade Düzeltmeli Katkı (M₺)</th>
        <th class="num">Eski Model: Ciro Primi (Bin ₺)</th>
        <th class="num">Yeni Model: Net Katkı Primi (Bin ₺)</th>
        <th class="num">Satışçı Primi Farkı</th>
        <th>Saha Davranış Etkisi</th>
      </tr>`;

    let totalOldK = 0, totalNewK = 0;
    const rowsHtml = CUSTOMER_SEGMENTS.map(seg => {{
      const normShare = seg.share / totalShare;
      const segRev = sim.rev * normShare;
      const fxDrag = (fx / 100.0) * (1 - seg.passFactor) * 14.0;
      const segGm = Math.max(Math.min(sim.gmPct + seg.gmOff - fxDrag, 85), -60);
      const segDso = Math.max(Math.min(sim.dso + seg.dsoOff, 365), 5);
      const segRec = (segRev / 30.0) * segDso;
      const segFinCost = segRec * cfo.creditShare * monthlyRate;
      const netContribAmt = Math.max(segRev * (segGm / 100.0) - segFinCost, 0);

      const oldCommK = segRev * (revCommPct / 100.0) * 1000.0;
      const newCommK = netContribAmt * (netCommPct / 100.0) * 1000.0;
      const diffK = newCommK - oldCommK;
      totalOldK += oldCommK;
      totalNewK += newCommK;

      const diffCls = diffK >= 0 ? 'pos' : 'neg';
      const behavior = diffK >= 0
        ? 'Kısa vade & yüksek marj primi artırıyor'
        : 'Uzun vade primi törpülüyor — DBS/peşine teşvik';
      return `
        <tr>
          <td style="font-weight:600;">${{seg.name}}</td>
          <td class="num">${{fmt(segRev, 1)}}</td>
          <td class="num">${{fmt(netContribAmt, 2)}}</td>
          <td class="num">${{fmt(oldCommK, 0)}}</td>
          <td class="num" style="font-weight:700;">${{fmt(newCommK, 0)}}</td>
          <td class="num ${{diffCls}}" style="font-weight:700;">${{fmtSigned(diffK, 0, ' bin ₺')}}</td>
          <td style="font-size:0.82rem;color:#cbd5e1;">${{behavior}}</td>
        </tr>`;
    }}).join('');
    tbody.innerHTML = rowsHtml;
    const totalDiffK = totalNewK - totalOldK;
    insight.innerHTML = `<strong>Satış-Finans Prim Hizalaması:</strong> Toplam aylık prim havuzu <strong>${{fmt(totalOldK, 0)}} bin ₺</strong>’den <strong>${{fmt(totalNewK, 0)}} bin ₺</strong>’ye (<strong>${{fmtSigned(totalDiffK, 0, ' bin ₺')}}</strong>) güncellenirken, prim ağırlığı uzun vadeli düşük katkılı hesaplardan hızlı tahsilatlı ve yüksek marjlı segmentlere kayıyor.`;
  }}
}}

const SCENARIO_STORAGE_KEY = 'tr_ekonomi_saved_scenarios_v1';
let SAVED_SCENARIOS = [];

function loadStoredScenarios() {{
  try {{
    if (typeof localStorage === 'undefined') return [];
    const raw = localStorage.getItem(SCENARIO_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  }} catch (e) {{
    return [];
  }}
}}

function persistScenarios() {{
  try {{
    if (typeof localStorage !== 'undefined') {{
      localStorage.setItem(SCENARIO_STORAGE_KEY, JSON.stringify(SAVED_SCENARIOS));
    }}
  }} catch (e) {{}}
}}

function escapeHtml(str) {{
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}}

function getSeverityOf(sim) {{
  const baseRev = Math.max(DATA.base_params.base_rev || 190.0, 1.0);
  const ocfRatio = sim.ocf / baseRev;
  if (ocfRatio <= -0.22) return 'KRİTİK';
  if (ocfRatio <= -0.10) return 'YÜKSEK';
  if (sim.ocf < 0 || sim.finCost > sim.ebitda) return 'ORTA';
  return 'DÜŞÜK';
}}

function buildScenarioSnapshot(name, params, cfoOverride=null) {{
  const cfo = cfoOverride || getCfoParams();
  const prevImport = document.getElementById('slImportShare').value;
  const prevCredit = document.getElementById('slCreditShare').value;
  const prevNwc = document.getElementById('slNwcMonths').value;
  const prevOpenFx = document.getElementById('slOpenFx').value;
  const prevDa = document.getElementById('slDa').value;
  const prevFixedInt = document.getElementById('slFixedDebtInt').value;
  const prevExport = document.getElementById('slExportShare').value;
  const prevHedge = document.getElementById('slFxHedge').value;
  if (cfoOverride) {{
    document.getElementById('slImportShare').value = Math.round(cfo.importShare * 100);
    document.getElementById('slCreditShare').value = Math.round(cfo.creditShare * 100);
    document.getElementById('slNwcMonths').value = cfo.nwcMonths;
    document.getElementById('slOpenFx').value = cfo.openFxUsd;
    document.getElementById('slDa').value = cfo.daMonthly ?? ACTIVE_DEFAULT_DA;
    document.getElementById('slFixedDebtInt').value = cfo.fixedDebtInt ?? 0;
    document.getElementById('slExportShare').value = Math.round((cfo.exportShare ?? 0.15) * 100);
    document.getElementById('slFxHedge').value = Math.round((cfo.fxHedgeRatio ?? 0) * 100);
  }}
  const sim = computeScenario(params.fx, params.rate, params.ppi, params.pass, params.dsoCut, params.churn);
  if (cfoOverride) {{
    document.getElementById('slImportShare').value = prevImport;
    document.getElementById('slCreditShare').value = prevCredit;
    document.getElementById('slNwcMonths').value = prevNwc;
    document.getElementById('slOpenFx').value = prevOpenFx;
    document.getElementById('slDa').value = prevDa;
    document.getElementById('slFixedDebtInt').value = prevFixedInt;
    document.getElementById('slExportShare').value = prevExport;
    document.getElementById('slFxHedge').value = prevHedge;
  }}
  return {{
    id: Date.now() + Math.floor(Math.random() * 10000),
    name: name,
    savedAt: new Date().toLocaleTimeString('tr-TR', {{ hour: '2-digit', minute: '2-digit' }}),
    source: DATA.summary.company_data_source || 'varsayilan',
    industryProfile: ACTIVE_INDUSTRY_KEY,
    accountingBasis: ACCOUNTING_BASIS,
    params: {{ ...params }},
    cfo: {{ ...cfo }},
    severity: getSeverityOf(sim),
    metrics: {{
      vol: sim.vol,
      rev: sim.rev,
      gmPct: sim.gmPct,
      ebitda: sim.ebitda,
      ebit: sim.ebit,
      ebt: sim.ebt,
      dso: sim.dso,
      nwc: sim.nwc,
      finCost: sim.finCost,
      ocf: sim.ocf,
      fxBalanceImpact: sim.fxBalanceImpact,
      quarterlyEbtAfterFx: sim.quarterlyEbtAfterFx,
      netAfterFx: sim.quarterlyEbtAfterFx,
    }}
  }};
}}

function saveCurrentScenario() {{
  const inputEl = document.getElementById('scenarioNameInput');
  const fx = Number(document.getElementById('slFx').value);
  const rate = Number(document.getElementById('slRate').value);
  const ppi = Number(document.getElementById('slPpi').value);
  const pass = Number(document.getElementById('slPass').value);
  const dsoCut = Number(document.getElementById('slDsoCut').value);
  const churn = Number(document.getElementById('slChurn').value);

  const rawName = (inputEl?.value || '').trim();
  const autoName = `Senaryo #${{SAVED_SCENARIOS.length + 1}} (Kur ${{fx >= 0 ? '+' : ''}}${{fx}}%, Faiz ${{rate >= 0 ? '+' : ''}}${{rate}}p)`;
  const snap = buildScenarioSnapshot(rawName || autoName, {{ fx, rate, ppi, pass, dsoCut, churn }});
  SAVED_SCENARIOS.push(snap);
  persistScenarios();
  if (inputEl) inputEl.value = '';
  renderSavedScenarios();
}}

function seedDefaultScenarios() {{
  const presets = [
    {{ name: '1) Baz Senaryo', params: {{ fx: 0, rate: 0, ppi: 0, pass: 55, dsoCut: 0, churn: 0 }} }},
    {{ name: '2) C: Kombine Stres', params: {{ fx: 20, rate: 10, ppi: 6.5, pass: 55, dsoCut: 0, churn: 0 }} }},
    {{ name: '3) C + Aksiyon Paketi', params: {{ fx: 20, rate: 10, ppi: 6.5, pass: 75, dsoCut: -15, churn: 0 }} }},
  ];
  presets.forEach(p => {{
    SAVED_SCENARIOS.push(buildScenarioSnapshot(p.name, p.params));
  }});
  persistScenarios();
  renderSavedScenarios();
}}

function loadSavedScenario(id) {{
  const item = SAVED_SCENARIOS.find(s => s.id === id);
  if (!item) return;
  if (item.industryProfile && INDUSTRY_PROFILES[item.industryProfile]) {{
    ACTIVE_INDUSTRY_KEY = item.industryProfile;
    const selProf = document.getElementById('selIndustryProfile');
    if (selProf) selProf.value = item.industryProfile;
  }}
  if (item.accountingBasis) {{
    ACCOUNTING_BASIS = item.accountingBasis === 'tms29_vuk' ? 'tms29_vuk' : 'nominal';
    const bNom = document.getElementById('btnBasisNominal');
    const bTms = document.getElementById('btnBasisTms29');
    if (bNom) bNom.classList.toggle('active', ACCOUNTING_BASIS === 'nominal');
    if (bTms) bTms.classList.toggle('active', ACCOUNTING_BASIS === 'tms29_vuk');
    const notice = document.getElementById('tms29NoticeBar');
    if (notice) notice.style.display = ACCOUNTING_BASIS === 'tms29_vuk' ? 'block' : 'none';
    const chk = document.getElementById('chkMapperTms29');
    if (chk) chk.checked = ACCOUNTING_BASIS === 'tms29_vuk';
  }}
  document.getElementById('slImportShare').value = Math.round(item.cfo.importShare * 100);
  document.getElementById('slCreditShare').value = Math.round(item.cfo.creditShare * 100);
  document.getElementById('slNwcMonths').value = item.cfo.nwcMonths;
  document.getElementById('slOpenFx').value = item.cfo.openFxUsd;
  document.getElementById('slDa').value = item.cfo.daMonthly ?? ACTIVE_DEFAULT_DA;
  document.getElementById('slFixedDebtInt').value = item.cfo.fixedDebtInt ?? 0;
  document.getElementById('slExportShare').value = Math.round((item.cfo.exportShare ?? 0.15) * 100);
  document.getElementById('slFxHedge').value = Math.round((item.cfo.fxHedgeRatio ?? 0) * 100);
  document.getElementById('slFx').value = item.params.fx;
  document.getElementById('slRate').value = item.params.rate;
  document.getElementById('slPpi').value = item.params.ppi;
  document.getElementById('slPass').value = item.params.pass;
  document.getElementById('slDsoCut').value = item.params.dsoCut;
  document.getElementById('slChurn').value = item.params.churn;
  document.querySelectorAll('.preset-btn').forEach(el => el.classList.remove('active'));
  document.getElementById('activeScenarioLabel').textContent = `Yüklendi: ${{item.name}}`;
  initHeaderAndAgent();
  onCfoParamChange();
}}

function deleteSavedScenario(id) {{
  SAVED_SCENARIOS = SAVED_SCENARIOS.filter(s => s.id !== id);
  persistScenarios();
  renderSavedScenarios();
}}

function clearSavedScenarios() {{
  SAVED_SCENARIOS = [];
  persistScenarios();
  renderSavedScenarios();
}}

function renderSavedScenarios() {{
  const container = document.getElementById('savedScenariosContainer');
  const insight = document.getElementById('savedScenariosInsight');
  if (!container || !insight) return;

  if (SAVED_SCENARIOS.length === 0) {{
    container.innerHTML = `<div class="empty-state">Henüz kayıtlı senaryo yok. Yukarıdaki simülatörden <strong>Senaryoyu Kaydet</strong> butonuna basın veya tek tıkla <strong>Hazır 3 Senaryoyu Ekle</strong> seçeneğiyle yan yana karşılaştırmaya başlayın.</div>`;
    insight.style.display = 'none';
    return;
  }}

  const rowsHtml = SAVED_SCENARIOS.map(s => {{
    const m = s.metrics;
    const p = s.params;
    const qEbt = m.quarterlyEbtAfterFx ?? m.netAfterFx ?? 0;
    const daTxt = s.cfo.daMonthly !== undefined ? ` · D&A ${{fmt(s.cfo.daMonthly, 1)}}` : '';
    const basisTxt = s.accountingBasis === 'tms29_vuk' ? ' · TMS 29' : '';
    const profObj = s.industryProfile && INDUSTRY_PROFILES[s.industryProfile] ? INDUSTRY_PROFILES[s.industryProfile] : null;
    const profTxt = profObj && s.industryProfile !== 'kimya' ? ` · ${{profObj.badge}}` : '';
    const metaTxt = `Kur ${{p.fx >= 0 ? '+' : ''}}${{p.fx}}% · Faiz ${{p.rate >= 0 ? '+' : ''}}${{p.rate}}p · Geçiş %${{p.pass}} · DSO ${{p.dsoCut}}g · Churn -%${{p.churn}} · İthal %${{Math.round(s.cfo.importShare * 100)}}${{daTxt}}${{profTxt}}${{basisTxt}}`;
    const ocfCls = m.ocf >= 0 ? 'pos' : 'neg';
    const ebtCls = qEbt >= 0 ? 'pos' : 'neg';
    return `
      <tr>
        <td>
          <div style="font-weight:650;">${{escapeHtml(s.name)}}</div>
          <div class="scenario-meta">${{metaTxt}}</div>
        </td>
        <td><span class="pill pill-${{s.severity}}">${{s.severity}}</span></td>
        <td class="num">${{fmt(m.rev, 1)}}</td>
        <td class="num">%${{fmt(m.gmPct, 1)}}</td>
        <td class="num">${{fmt(m.ebitda, 1)}}</td>
        <td class="num">${{fmt(m.dso, 1)}}</td>
        <td class="num">${{fmt(m.nwc, 0)}}</td>
        <td class="num">${{fmt(m.finCost, 1)}}</td>
        <td class="num ${{ocfCls}}" style="font-weight:700;">${{fmt(m.ocf, 1)}}</td>
        <td class="num ${{ebtCls}}" style="font-weight:600;">${{fmt(qEbt, 1)}}</td>
        <td class="no-print" style="white-space:nowrap;text-align:right;">
          <button class="mini-btn" onclick="loadSavedScenario(${{s.id}})">Yükle</button>
          <button class="mini-btn mini-btn-del" onclick="deleteSavedScenario(${{s.id}})">Sil</button>
        </td>
      </tr>`;
  }}).join('');

  container.innerHTML = `
    <div style="overflow-x:auto;">
      <table class="sim-table">
        <thead>
          <tr>
            <th>Senaryo &amp; Varsayımlar</th>
            <th>Risk</th>
            <th class="num">Ciro (M₺)</th>
            <th class="num">Brüt Marj</th>
            <th class="num">FAVÖK (M₺)</th>
            <th class="num">DSO (Gün)</th>
            <th class="num">NWC (M₺)</th>
            <th class="num">Fin. Mal.</th>
            <th class="num">Nakit Akışı</th>
            <th class="num">Çeyrek EBT (FX)</th>
            <th class="num no-print">İşlem</th>
          </tr>
        </thead>
        <tbody>${{rowsHtml}}</tbody>
      </table>
    </div>`;

  if (SAVED_SCENARIOS.length >= 2) {{
    let best = SAVED_SCENARIOS[0], worst = SAVED_SCENARIOS[0];
    SAVED_SCENARIOS.forEach(s => {{
      if (s.metrics.ocf > best.metrics.ocf) best = s;
      if (s.metrics.ocf < worst.metrics.ocf) worst = s;
    }});
    const spread = best.metrics.ocf - worst.metrics.ocf;
    insight.style.display = 'block';
    insight.innerHTML = `<strong>Karşılaştırma Özeti (${{SAVED_SCENARIOS.length}} senaryo):</strong> En güçlü aylık nakit akışı <strong>${{escapeHtml(best.name)}}</strong> (<strong>${{fmt(best.metrics.ocf, 2)}} M₺</strong>), en kırılgan tablo <strong>${{escapeHtml(worst.name)}}</strong> (<strong>${{fmt(worst.metrics.ocf, 2)}} M₺</strong>) senaryosunda. İki uç arasındaki aylık nakit farkı <strong>${{fmtSigned(spread, 2, ' M₺/ay')}}</strong> (yıllıklandırılmış ~<strong>${{fmt(spread * 12, 1)}} M₺</strong>).`;
  }} else {{
    insight.style.display = 'none';
  }}
}}

function csvCell(val) {{
  const s = String(val ?? '').replace(/"/g, '""');
  return s.includes(';') || s.includes('"') || s.includes('\\n') ? `"${{s}}"` : s;
}}

function numTr(n, d=2) {{
  return Number(n).toFixed(d).replace('.', ',');
}}

function triggerCsvDownload(filename, rows) {{
  const content = '\\uFEFF' + rows.map(r => r.map(csvCell).join(';')).join('\\n');
  const blob = new Blob([content], {{ type: 'text/csv;charset=utf-8;' }});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}}

function exportCurrentSimCsv() {{
  const fx = Number(document.getElementById('slFx').value);
  const rate = Number(document.getElementById('slRate').value);
  const ppi = Number(document.getElementById('slPpi').value);
  const pass = Number(document.getElementById('slPass').value);
  const dsoCut = Number(document.getElementById('slDsoCut').value);
  const churn = Number(document.getElementById('slChurn').value);
  const cfo = getCfoParams();
  const sim = computeScenario(fx, rate, ppi, pass, dsoCut, churn);
  const label = document.getElementById('activeScenarioLabel')?.textContent || 'Aktif Simülasyon';

  const rows = [
    ['MakroView — Canlı Stres Testi P&L Çıktısı', label],
    ['Veri Kaynağı', DATA.summary.company_data_source || 'varsayilan'],
    ['Sektör Profili / Muhasebe Bazı', `${{getActiveProfile().name}} (${{getActiveProfile().badge}}) / ${{ACCOUNTING_BASIS === 'tms29_vuk' ? 'TMS 29 / VUK' : 'Nominal'}}`],
    ['Kur Şoku (%)', numTr(fx, 1), 'Faiz Şoku (puan)', numTr(rate, 1), 'Yİ-ÜFE Şoku (%)', numTr(ppi, 1)],
    ['Kur Geçişkenliği (%)', numTr(pass, 0), 'DSO Hedefi (gün)', numTr(dsoCut, 0), 'Hacim Kaybı Churn (%)', numTr(churn, 0)],
    ['İthal Hammadde Payı (%)', numTr(cfo.importShare * 100, 0), 'NWC Kredi Fonlama (%)', numTr(cfo.creditShare * 100, 0), 'Açık Döviz Poz. (M$)', numTr(cfo.openFxUsd, 1)],
    ['Aylık Amortisman D&A (M TL)', numTr(cfo.daMonthly, 2), 'Mevcut Borç Faizi (M TL/ay)', numTr(cfo.fixedDebtInt, 2), 'İhracat Payı (%) / FX Hedge (%)', `${{numTr(cfo.exportShare * 100, 0)}} / ${{numTr(cfo.fxHedgeRatio * 100, 0)}}`],
    [],
    ['Metrik', 'Baz Senaryo', 'Simülasyon', 'Baz Göre Fark'],
    ['Satış Hacmi (Ton)', numTr(BASE_SIM.vol, 1), numTr(sim.vol, 1), numTr(sim.vol - BASE_SIM.vol, 1)],
    ['Aylık Ciro (M TL)', numTr(BASE_SIM.rev, 2), numTr(sim.rev, 2), numTr(sim.rev - BASE_SIM.rev, 2)],
    ['Brüt Kâr Marjı — Yenileme Maliyeti (%)', numTr(BASE_SIM.gmPct, 2), numTr(sim.gmPct, 2), numTr(sim.gmPct - BASE_SIM.gmPct, 2)],
    ['Aylık FAVÖK (M TL)', numTr(BASE_SIM.ebitda, 2), numTr(sim.ebitda, 2), numTr(sim.ebitda - BASE_SIM.ebitda, 2)],
    ['Aylık Esas Faaliyet Kârı EBIT (M TL)', numTr(BASE_SIM.ebit, 2), numTr(sim.ebit, 2), numTr(sim.ebit - BASE_SIM.ebit, 2)],
    ['Tahsilat Vadesi DSO (Gün)', numTr(BASE_SIM.dso, 1), numTr(sim.dso, 1), numTr(sim.dso - BASE_SIM.dso, 1)],
    ['Net İşletme Sermayesi NWC (M TL)', numTr(BASE_SIM.nwc, 2), numTr(sim.nwc, 2), numTr(sim.nwc - BASE_SIM.nwc, 2)],
    ['Toplam Aylık Finansman Maliyeti (M TL)', numTr(BASE_SIM.finCost, 2), numTr(sim.finCost, 2), numTr(sim.finCost - BASE_SIM.finCost, 2)],
    ['Aylık Vergi Öncesi Kâr EBT — Saf Akış (M TL)', numTr(BASE_SIM.ebt, 2), numTr(sim.ebt, 2), numTr(sim.ebt - BASE_SIM.ebt, 2)],
    ['İşletme Nakit Akışı OCF (M TL)', numTr(BASE_SIM.ocf, 2), numTr(sim.ocf, 2), numTr(sim.ocf - BASE_SIM.ocf, 2)],
    ['Bilanço Kur Farkı — Tek Seferlik Stok (M TL)', numTr(BASE_SIM.fxBalanceImpact, 2), numTr(sim.fxBalanceImpact, 2), numTr(sim.fxBalanceImpact - BASE_SIM.fxBalanceImpact, 2)],
    ['Çeyreklik Net EBT — 3 Ay Akış + Kur Farkı (M TL)', numTr(BASE_SIM.quarterlyEbtAfterFx, 2), numTr(sim.quarterlyEbtAfterFx, 2), numTr(sim.quarterlyEbtAfterFx - BASE_SIM.quarterlyEbtAfterFx, 2)],
  ];
  triggerCsvDownload('canli_stres_testi_simulasyon.csv', rows);
}}

function exportComparisonCsv() {{
  if (SAVED_SCENARIOS.length === 0) {{
    seedDefaultScenarios();
  }}
  const header = [
    'Senaryo_Adi', 'Risk_Seviyesi', 'Kur_Soku_Pct', 'Faiz_Soku_Puan', 'UFE_Soku_Pct',
    'Kur_Geciskenligi_Pct', 'DSO_Hedefi_Gun', 'Churn_Pct', 'Ithal_Pay_Pct', 'NWC_Kredi_Pct',
    'Acik_Doviz_MUSD', 'DA_Aylik_MTL', 'Sabit_Borc_Faizi_MTL', 'Hacim_Ton', 'Ciro_MTL',
    'Brut_Marj_Pct', 'FAVOK_MTL', 'EBIT_MTL', 'DSO_Gun', 'NWC_MTL',
    'Finansman_Maliyeti_MTL', 'Aylik_EBT_Saf_Akis_MTL', 'Isletme_Nakit_Akisi_MTL',
    'Bilanco_Kur_Farki_Stok_MTL', 'Ceyreklik_Net_EBT_3Ay_FX_MTL'
  ];
  const rows = [header];
  SAVED_SCENARIOS.forEach(s => {{
    const p = s.params, c = s.cfo, m = s.metrics;
    const daVal = c.daMonthly ?? ACTIVE_DEFAULT_DA;
    const fixedIntVal = c.fixedDebtInt ?? 0;
    const ebitVal = m.ebit ?? (m.ebitda - daVal);
    const ebtVal = m.ebt ?? (ebitVal - m.finCost);
    const qEbtVal = m.quarterlyEbtAfterFx ?? m.netAfterFx ?? (3 * ebtVal + m.fxBalanceImpact);
    rows.push([
      s.name, s.severity, numTr(p.fx, 1), numTr(p.rate, 1), numTr(p.ppi, 1),
      numTr(p.pass, 0), numTr(p.dsoCut, 0), numTr(p.churn, 0),
      numTr(c.importShare * 100, 0), numTr(c.creditShare * 100, 0), numTr(c.openFxUsd, 1),
      numTr(daVal, 2), numTr(fixedIntVal, 2), numTr(m.vol, 1), numTr(m.rev, 2),
      numTr(m.gmPct, 2), numTr(m.ebitda, 2), numTr(ebitVal, 2), numTr(m.dso, 1), numTr(m.nwc, 2),
      numTr(m.finCost, 2), numTr(ebtVal, 2), numTr(m.ocf, 2),
      numTr(m.fxBalanceImpact, 2), numTr(qEbtVal, 2)
    ]);
  }});
  triggerCsvDownload('senaryo_karsilastirma_raporu.csv', rows);
}}

let ACTIVE_MAIN_TAB = 'terminal';
const GUIDE_STORAGE_KEY = 'tr_ekonomi_guide_steps_v1';
let GUIDE_COMPLETED = [];

const GUIDE_STEPS = [
  {{
    num: 'ADIM 01',
    title: 'Canlı TCMB EVDS 3 Makro Bandını Okuyun',
    tag: 'Üst Bant · 8 Canlı Seri',
    targetId: 'tvTickerBar',
    summary: 'Sayfanın en üstünde sola doğru akan canlı bant; USD/TRY, EUR/TRY, TCMB Politika Faizi, Ticari Kredi Faizi, Yİ-ÜFE (YoY), KKO, RKGE ve Kimya Sanayi Üretim Endeksi (C20) verilerini önceki aya göre değişimiyle birlikte gösterir.',
    bullets: [
      '<strong>Durdurmak için:</strong> Farenizi bandın üzerine getirin; akış anında durur ve rakamları rahatça inceleyebilirsiniz.',
      '<strong>Yeşil / Kırmızı yönler:</strong> Kur, faiz ve enflasyonda yükseliş maliyet baskısı olduğu için kırmızı; KKO, RKGE ve üretim artışları yeşil gösterilir.',
      '<strong>Aktif Firma etiketi:</strong> Sağ köşede varsayılan B2B Kimya profilinin mi yoksa yüklediğiniz kendi ERP dosyanızın mı aktif olduğunu görebilirsiniz.'
    ],
    tip: 'İpucu: Simülasyonlara başlamadan önce üst banttaki güncel ticari kredi faizini ve kur seviyesini baz referans olarak aklınızda tutun.'
  }},
  {{
    num: 'ADIM 02',
    title: 'Şirket Bilanço Parametrelerini Ayarlayın veya ERP CSV Yükleyin',
    tag: 'Bilanço & ERP · #secCfo',
    targetId: 'secCfo',
    summary: 'Terminal açılışta örnek bir B2B Kimya şirketi profiliyle çalışır. Kendi şirketinizi modellemek için 8 bilanço sürgüsünü uyarlayın veya kendi aylık ERP Excel (.xlsx) / CSV dosyanızı doğrudan tarayıcıya sürükleyip bırakın.',
    bullets: [
      '<strong>8 Temel Bilanço &amp; Hazine Kaldıracı:</strong> İthal Hammadde Payı, NWC Kredi Fonlama, NWC Yayılım Süresi, Net Açık FX, Aylık D&amp;A, Mevcut Borç Faizi, <strong>İhracat/Dövizli Satış Payı (Doğal Hedge)</strong> ve <strong>Kur Hedge Oranı (Forward/Opsiyon)</strong>.',
      '<strong>Doğrudan Excel (.xlsx) &amp; Kolon Eşleştirme + Canlı OLS:</strong> Logo, Mikro veya SAP Excel çıktılarınızı doğrudan sürükleyin; kolon adları farklıysa eşleştirici otomatik açılır. TCMB serileriyle <strong>en az 12 ay</strong> eşleşirse tarayıcı içi <strong>Newey-West (HAC) OLS</strong> şirketinize özgü katsayıları yeniden tahmin eder.',
      '<strong>Otomatik Ölçekleme:</strong> CSV yüklendiğinde D&amp;A, banka kredi limiti, açık döviz pozisyonu ve örnek teklif tutarı şirketinizin ciro ölçeğine göre otomatik ayarlanır.'
    ],
    tip: 'Gizlilik: Yüklediğiniz CSV dosyası hiçbir sunucuya gönderilmez; tüm hesaplamalar yalnızca kendi tarayıcınızda çalışır.'
  }},
  {{
    num: 'ADIM 03',
    title: 'Stres Testi ve Karşı Aksiyon Simülasyonu Çalıştırın',
    tag: 'Stres Simülatörü · #secSim',
    targetId: 'secSim',
    summary: 'Makro şokların (kur, faiz, Yİ-ÜFE) aylık P&amp;L ve nakit akışınıza etkisini test edin; ardından yönetici karşı aksiyonlarıyla bu etkiyi nasıl telafi edebileceğinizi görün.',
    bullets: [
      '<strong>5 Hazır Senaryo:</strong> <code>Baz Senaryo</code>, <code>A: Kur (+%20)</code>, <code>B: Faiz (+10 puan)</code>, <code>C: Kombine Stres</code> ve <code>C + Aksiyon Paketi</code> arasında tek tıkla geçiş yapın.',
      '<strong>Karşı Aksiyon Kaldıraçları:</strong> Sözleşme kur geçişkenliğini (%55–%85) artırın, DBS/iskonto ile DSO vadesini kısaltın ve olası hacim kaybı (Churn) hassasiyetini test edin.',
      '<strong>FAVÖK Başabaş Toleransı:</strong> Aksiyon kutusu, fiyat/vade sıkılaştırmasında FAVÖK’ünüz bozulmadan en fazla yüzde kaç tonaj kaybına dayanabileceğinizi hesaplar.'
    ],
    tip: 'Çıktı: Sağdaki P&amp;L tablosunun üstündeki Simülasyonu CSV İndir butonuyla aktif tabloyu Excel’e aktarabilirsiniz.'
  }},
  {{
    num: 'ADIM 04',
    title: 'Senaryoları Kaydedin ve Yan Yana Karşılaştırın',
    tag: 'Senaryo Karşılaştırma · #secScenarios',
    targetId: 'secScenarios',
    summary: 'Yönetim kurulu veya bütçe toplantısı için farklı varsayım setlerini tarayıcıya kaydedip tek tabloda yan yana kıyaslayın.',
    bullets: [
      '<strong>Senaryo Kaydetme:</strong> Simülatörün altındaki kutuya bir isim yazıp <code>Senaryoyu Kaydet</code> butonuna basın (tarayıcıda saklanır).',
      '<strong>Tek Tıkla Başlangıç:</strong> Boş listede <code>Hazır 3 Senaryoyu Ekle</code> diyerek Baz, Kombine Stres ve Aksiyon Paketi farkını anında oluşturun.',
      '<strong>Yükle &amp; Excel Dışa Aktarım:</strong> Her satırdaki <code>Yükle</code> butonu o senaryoyu tüm ekrana geri çağırır; <code>Karşılaştırmayı Excel (CSV) İndir</code> tüm senaryoları tek dosyada dışa aktarır.'
    ],
    tip: 'İpucu: En az 2 senaryo kaydettiğinizde en iyi ve en kötü senaryo arasındaki aylık ve yıllıklandırılmış nakit farkı otomatik özetlenir.'
  }},
  {{
    num: 'ADIM 05',
    title: '12 Aylık Kümülatif Nakit ve Banka Kredi Limitini Kontrol Edin',
    tag: '12 Ay Nakit & Limit · #secCash',
    targetId: 'secCash',
    summary: 'Seçtiğiniz stres senaryosunun 12 ay boyunca mevsimsellik, çeyreklik vergi çıkışları ve aylık kredi anapara itfasıyla birlikte banka limitlerinizi aşıp aşmadığını görün.',
    bullets: [
      '<strong>3 Likidite Sürgüsü:</strong> Mevcut Banka Kredi Limiti (M₺), Başlangıç Nakit Rezervi (M₺) ve Aylık Kredi Anapara İtfası (M₺/ay) değerlerini kendi bankalarınızla eşleştirin.',
      '<strong>Görsel Kırmızı Alarm:</strong> Grafikteki kesikli kırmızı çizgi banka limitinizdir; kredi ihtiyacının limiti aştığı aylar kırmızı sütunla işaretlenir.',
      '<strong>Erken Uyarı:</strong> İlk limit aşımı ayı ve gereken ek DBS/rotatif kredi tutarı alt kutuda doğrudan raporlanır.'
    ],
    tip: 'İpucu: Limit aşımı görüyorsanız Adım 3’e dönüp DSO vade iyileştirme sürgüsünü -10 / -15 güne çekerek aşımın nasıl ortadan kalktığını test edin.'
  }},
  {{
    num: 'ADIM 06',
    title: 'Satış Masasında Teklif, Parçalı Ödeme ve Peşin İskontoyu Hesaplayın',
    tag: 'Satış Masası · #secDeal',
    targetId: 'secDeal',
    summary: 'Müşteriye teklif vermeden önce istenen vadenin gerçek brüt marjınızı ne kadar erittiğini ve tam peşin ödemede en fazla yüzde kaç iskonto verebileceğinizi saniyeler içinde görün.',
    bullets: [
      '<strong>Para Birimi Seçimi:</strong> <code>TL Fatura</code>, <code>USD Endeksli</code> veya <code>EUR Endeksli</code> modunu seçin; fonlama faizi ve kur koruma avantajı otomatik güncellenir.',
      '<strong>Parçalı Ödeme:</strong> Örneğin %30 peşin + %70 120 gün çek girdiğinizde sistem efektif ortalama vadeyi (84 gün) otomatik hesaplar.',
      '<strong>4 Karar Rozeti:</strong> <code>ONAY</code>, <code>KOŞULLU ONAY</code>, <code>MARJ KRİTİK</code> veya <code>İSKONTO FAZLA</code> kararıyla satış ekibine net fiyat/vade sınırı verir.'
    ],
    tip: 'İpucu: Başabaş Maks. Peşin İskonto oranı, şirketin nakit kazanımını sıfıra indiren tavandır; bu oranın altında kalındıkça peşin tahsilat şirkete net nakit kazandırır.'
  }},
  {{
    num: 'ADIM 07',
    title: 'Müşteri Segmenti, Ürün Grubu ve Satış Primini Hizalayın',
    tag: 'Segment & Prim · #secSeg',
    targetId: 'secSeg',
    summary: 'Stresin hangi müşteri grubunda alacak yükü biriktirdiğini, hangi ürün grubunda marjı erittiğini ve satış prim modelinin nakit akışını nasıl yönlendirdiğini inceleyin.',
    bullets: [
      '<strong>3 Görünüm Sekmesi:</strong> <code>A/B/C Müşteri Segmentleri</code>, <code>Ürün Grupları</code> ve <code>Satış Primi &amp; Teşvik</code> arasında geçiş yapın.',
      '<strong>Satış Primi Simülasyonu:</strong> Eski ciro bazlı prim ile yeni vade düzeltmeli net katkı primini karşılaştırarak satış ekibini kısa vade ve yüksek marja nasıl hizalayacağınızı görün.',
      '<strong>Canlı Düzenleme:</strong> <code>Segmentleri Düzenle</code> butonuyla ciro paylarını, marj/DSO farklarını ve ürün ithal girdi oranlarını kendi portföyünüze göre değiştirin.'
    ],
    tip: 'İpucu: Paylar toplamı %100’den farklı girilse bile sistem hesaplamada otomatik normalize eder.'
  }},
  {{
    num: 'ADIM 08',
    title: '48 Aylık Makro Trendi İnceleyin, 30-60-90 Gün Planını ve PDF Çıktıyı Alın',
    tag: 'Trend, CFO Ajanı & PDF · #secTrend / #secAgent',
    targetId: 'secAgent',
    summary: '48 aylık tarihsel EVDS 3 trendini şirket verilerinizle kıyaslayın, dinamik 30-60-90 günlük CFO aksiyon planını gözden geçirin ve toplantı çıktısını PDF olarak alın.',
    bullets: [
      '<strong>48 Ay Makro Trend:</strong> Grafiğin altındaki 9 seri butonunu (USD/TRY, Ticari Faiz, Brüt Marj, DSO, Yİ-ÜFE, Kimya Yİ-ÜFE, KKO, RKGE, Kimya SÜE) tıklayarak açıp kapatın; ayların üzerine gelin veya dokunun.',
      '<strong>Dinamik CFO Ajanı:</strong> Kendi ERP verinizi veya özel bilanço parametrelerinizi girdiğinizde 30-60-90 günlük aksiyon planının M₺/ay nakit etkileri anlık yeniden hesaplanır.',
      '<strong>PDF / Yazdır:</strong> Sağ üstteki <code>PDF / Yazdır</code> butonu, gereksiz kontrolleri gizleyerek temiz bir yönetim kurulu raporu çıktısı üretir.'
    ],
    tip: 'Tamamlandı: Bu 8 adımı tamamladığınızda hem şirketin makro stres haritası hem de satış-finans aksiyon planınız toplantıya hazır hale gelir.'
  }}
];

function loadGuideProgress() {{
  try {{
    if (typeof localStorage === 'undefined') return [];
    const raw = localStorage.getItem(GUIDE_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  }} catch (e) {{
    return [];
  }}
}}

function persistGuideProgress() {{
  try {{
    if (typeof localStorage !== 'undefined') {{
      localStorage.setItem(GUIDE_STORAGE_KEY, JSON.stringify(GUIDE_COMPLETED));
    }}
  }} catch (e) {{}}
}}

function toggleGuideStep(idx) {{
  const pos = GUIDE_COMPLETED.indexOf(idx);
  if (pos >= 0) GUIDE_COMPLETED.splice(pos, 1);
  else GUIDE_COMPLETED.push(idx);
  persistGuideProgress();
  renderUserGuide();
}}

function resetGuideProgress() {{
  GUIDE_COMPLETED = [];
  persistGuideProgress();
  renderUserGuide();
}}

function switchMainTab(tab) {{
  ACTIVE_MAIN_TAB = tab === 'guide' ? 'guide' : 'terminal';
  const termEl = document.getElementById('tabViewTerminal');
  const guideEl = document.getElementById('tabViewGuide');
  const btnTerm = document.getElementById('btnTabTerminal');
  const btnGuide = document.getElementById('btnTabGuide');
  const isGuide = ACTIVE_MAIN_TAB === 'guide';
  if (termEl) termEl.style.display = isGuide ? 'none' : 'block';
  if (guideEl) guideEl.style.display = isGuide ? 'block' : 'none';
  if (btnTerm) {{
    btnTerm.classList.toggle('active', !isGuide);
    btnTerm.setAttribute('aria-selected', String(!isGuide));
  }}
  if (btnGuide) {{
    btnGuide.classList.toggle('active', isGuide);
    btnGuide.setAttribute('aria-selected', String(isGuide));
  }}
  if (isGuide) renderUserGuide();
  if (typeof window !== 'undefined' && typeof window.scrollTo === 'function') {{
    window.scrollTo({{ top: 0, behavior: 'smooth' }});
  }}
}}

function openTerminalSection(secId) {{
  if (ACTIVE_MAIN_TAB !== 'terminal') {{
    switchMainTab('terminal');
  }}
  const target = document.getElementById(secId);
  if (target && typeof target.scrollIntoView === 'function') {{
    target.scrollIntoView({{ behavior: 'smooth', block: 'start' }});
  }}
}}

function renderUserGuide() {{
  const container = document.getElementById('tabViewGuide');
  if (!container) return;
  const doneCount = GUIDE_COMPLETED.length;
  const totalCount = GUIDE_STEPS.length;
  const pct = Math.round((doneCount / Math.max(totalCount, 1)) * 100);

  const stepsHtml = GUIDE_STEPS.map((step, idx) => {{
    const isDone = GUIDE_COMPLETED.includes(idx);
    return `
      <div class="guide-step-card ${{isDone ? 'done' : ''}}">
        <div class="guide-step-head">
          <div class="guide-step-title-wrap">
            <span class="guide-step-num">${{isDone ? '✓ ' : ''}}${{step.num}}</span>
            <span class="guide-step-title">${{step.title}}</span>
            <span class="guide-step-tag">${{step.tag}}</span>
          </div>
          <div class="guide-step-actions">
            <button class="guide-check-btn ${{isDone ? 'done' : ''}}" onclick="toggleGuideStep(${{idx}})">${{isDone ? '✓ Tamamlandı' : 'Adımı Tamamla'}}</button>
            <button class="preset-btn active" onclick="openTerminalSection('${{step.targetId}}')">Modüle Git →</button>
          </div>
        </div>
        <p class="guide-step-summary">${{step.summary}}</p>
        <ul class="guide-step-bullets">
          ${{step.bullets.map(b => `<li>${{b}}</li>`).join('')}}
        </ul>
        <div class="guide-step-tip">${{step.tip}}</div>
      </div>`;
  }}).join('');

  container.innerHTML = `
    <div class="guide-hero">
      <div class="guide-hero-top">
        <div>
          <h2>Adım Adım Terminal Kullanım Rehberi</h2>
          <p>İlk defa açan kullanıcılar için baştan sona 8 adımlık yol haritası. Her adımı tamamladıkça işaretleyebilir veya tek tıkla doğrudan ilgili terminal modülüne geçebilirsiniz.</p>
        </div>
        <button class="preset-btn active" onclick="switchMainTab('terminal')">← Terminale Dön</button>
      </div>
      <div class="guide-progress-row">
        <span class="guide-progress-text" id="guideProgressText">${{doneCount}} / ${{totalCount}} adım tamamlandı (%${{pct}})</span>
        <div class="guide-progress-bar"><div class="guide-progress-fill" style="width:${{pct}}%;"></div></div>
        <button class="print-btn" onclick="resetGuideProgress()">İlerlemeyi Sıfırla</button>
      </div>
    </div>

    <div class="guide-roles-grid">
      <div class="guide-role-card">
        <div>
          <div class="guide-role-title">
            <span>CFO / Finans Direktörü Hızlı Akışı</span>
            <span class="pill pill-ORTA">~10 Dakika</span>
          </div>
          <div class="guide-role-desc" style="margin-top:6px;">Bilanço parametrelerini veya ERP CSV’yi yükleyin, Kombine Stres senaryosunda 12 aylık banka limit aşımını kontrol edin, senaryoları kaydedip 30-60-90 gün planını PDF alın.</div>
        </div>
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
          <span class="guide-role-path">Önerilen Sıra: Adım 1 → 2 → 3 → 4 → 5 → 8</span>
          <button class="print-btn" onclick="openTerminalSection('secCfo')">Bilanço ile Başla →</button>
        </div>
      </div>
      <div class="guide-role-card">
        <div>
          <div class="guide-role-title">
            <span>Satış Direktörü / Ticari Ekip Hızlı Akışı</span>
            <span class="pill pill-DÜŞÜK">~5 Dakika</span>
          </div>
          <div class="guide-role-desc" style="margin-top:6px;">Güncel ticari kredi faizini kontrol edin, müşteri teklifinin vade sonrası gerçek marjını ve peşin iskonto tavanını hesaplayın, segment ve prim etkisini görün.</div>
        </div>
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
          <span class="guide-role-path">Önerilen Sıra: Adım 1 → 6 → 7 → 8</span>
          <button class="print-btn" onclick="openTerminalSection('secDeal')">Satış Masasına Git →</button>
        </div>
      </div>
    </div>

    <div class="guide-steps-list">${{stepsHtml}}</div>

    <div class="guide-faq-grid">
      <div class="guide-faq-card">
        <h3>Tarayıcı İçi Veri Gizliliği</h3>
        <p>Yüklediğiniz ERP CSV dosyaları, kaydettiğiniz senaryolar ve rehber ilerlemeniz yalnızca kendi tarayıcınızda işlenir; dış sunucuya veri gönderilmez.</p>
      </div>
      <div class="guide-faq-card">
        <h3>ERP CSV Hazırlama İpucu</h3>
        <p><code>;</code> veya <code>,</code> ayraçlı dosyanızda en az 3 aylık <code>Tarih</code>, <code>Ciro_TL</code>, <code>SMM_COGS_TL</code> ve <code>Faaliyet_Giderleri_OPEX_TL</code> kolonları yeterlidir. Alacak/Stok/Borç kolonları eklenirse DSO, DIO ve DPO otomatik hesaplanır.</p>
      </div>
      <div class="guide-faq-card">
        <h3>Ekonometri &amp; Muhasebe Şeffaflığı</h3>
        <p>Katsayılar Newey-West (HAC) dirençli standart hatalar ve kesin Student-t testiyle tahmin edilir; p &gt; 0,10 değişkenler simülasyona sıfır ağırlıkla alınır. D&amp;A yalnızca EBIT ve %22 vergi kalkanını etkiler (OCF’den düşülmez); bilanço kur farkı ise aylık EBT akışından ayrı olarak çeyreklik net EBT’de izlenir.</p>
      </div>
    </div>
  `;
}}

function buildBoardReportHtml() {{
  const fx = Number(document.getElementById('slFx')?.value ?? 0);
  const rate = Number(document.getElementById('slRate')?.value ?? 0);
  const ppi = Number(document.getElementById('slPpi')?.value ?? 0);
  const pass = Number(document.getElementById('slPass')?.value ?? 55);
  const dsoCut = Number(document.getElementById('slDsoCut')?.value ?? 0);
  const churn = Number(document.getElementById('slChurn')?.value ?? 0);
  const cfo = getCfoParams();
  const sim = computeScenario(fx, rate, ppi, pass, dsoCut, churn);
  const sev = getSeverityOf(sim);
  const activeLabel = document.getElementById('activeScenarioLabel')?.textContent || 'Aktif Simülasyon';
  const snap = DATA.summary?.latest_month_snapshot || {{}};
  const nowStr = new Date().toLocaleDateString('tr-TR', {{ year: 'numeric', month: 'long', day: 'numeric' }});
  const prof = getActiveProfile();
  const basisLabel = ACCOUNTING_BASIS === 'tms29_vuk' ? 'TMS 29 / VUK Enflasyon Düzeltmeli' : 'Nominal (Tarihsel TL)';
  const srcName = DATA.summary?.company_data_source || prof.name;

  const diffCell = (v, suffix = '', invert = false) => {{
    const good = invert ? v <= 0 : v >= 0;
    const cls = Math.abs(v) < 0.05 ? '' : (good ? 'bp-pos' : 'bp-neg');
    return `<td class="num ${{cls}}">${{v > 0 ? '+' : ''}}${{fmt(v, 1)}}${{suffix}}</td>`;
  }};

  const pnlRows = [
    ['Aylık Ciro (M₺)', fmt(BASE_SIM.rev, 1), fmt(sim.rev, 1), diffCell(sim.rev - BASE_SIM.rev)],
    ['Brüt Kâr Marjı — Yenileme Maliyeti (%)', '%' + fmt(BASE_SIM.gmPct, 1), '%' + fmt(sim.gmPct, 1), diffCell(sim.gmPct - BASE_SIM.gmPct, 'p')],
    ['Aylık FAVÖK (M₺)', fmt(BASE_SIM.ebitda, 1), fmt(sim.ebitda, 1), diffCell(sim.ebitda - BASE_SIM.ebitda)],
    ['Esas Faaliyet Kârı — EBIT (M₺)', fmt(BASE_SIM.ebit, 1), fmt(sim.ebit, 1), diffCell(sim.ebit - BASE_SIM.ebit)],
    ['Tahsilat Vadesi — DSO (Gün)', fmt(BASE_SIM.dso, 1), fmt(sim.dso, 1), diffCell(sim.dso - BASE_SIM.dso, 'g', true)],
    ['Net İşletme Sermayesi — NWC (M₺)', fmt(BASE_SIM.nwc, 0), fmt(sim.nwc, 0), diffCell(sim.nwc - BASE_SIM.nwc, '', true)],
    ['Toplam Aylık Finansman Maliyeti (M₺)', fmt(BASE_SIM.finCost, 1), fmt(sim.finCost, 1), diffCell(sim.finCost - BASE_SIM.finCost, '', true)],
    ['Aylık Vergi Öncesi Kâr — EBT (Saf Akış, M₺)', fmt(BASE_SIM.ebt, 1), fmt(sim.ebt, 1), diffCell(sim.ebt - BASE_SIM.ebt)],
    ['İşletme Nakit Akışı — OCF (M₺)', fmt(BASE_SIM.ocf, 1), fmt(sim.ocf, 1), diffCell(sim.ocf - BASE_SIM.ocf)],
    ['Bilanço Kur Farkı — Tek Seferlik Stok (M₺)', fmt(BASE_SIM.fxBalanceImpact, 1), fmt(sim.fxBalanceImpact, 1), diffCell(sim.fxBalanceImpact - BASE_SIM.fxBalanceImpact)],
    ['Çeyreklik Net EBT (3 Ay Akış + Kur Farkı, M₺)', fmt(BASE_SIM.quarterlyEbtAfterFx, 1), fmt(sim.quarterlyEbtAfterFx, 1), diffCell(sim.quarterlyEbtAfterFx - BASE_SIM.quarterlyEbtAfterFx)],
  ].map(r => `<tr><td>${{r[0]}}</td><td class="num">${{r[1]}}</td><td class="num" style="font-weight:700;">${{r[2]}}</td>${{r[3]}}</tr>`).join('');

  const agentSummaryHtml = document.getElementById('agentSummaryBox')?.innerHTML || '';
  const actionRowsHtml = document.getElementById('actionPlanBody')?.innerHTML || '';
  const methHtml = document.getElementById('methodologyNote')?.innerHTML || '';

  let savedBlock = '';
  if (SAVED_SCENARIOS.length > 0) {{
    const sRows = SAVED_SCENARIOS.slice(0, 6).map(s => {{
      const m = s.metrics;
      const qEbt = m.quarterlyEbtAfterFx ?? m.netAfterFx ?? 0;
      return `<tr>
        <td><strong>${{escapeHtml(s.name)}}</strong></td>
        <td><span class="bp-pill bp-pill-${{s.severity}}">${{s.severity}}</span></td>
        <td class="num">${{fmt(m.rev, 1)}}</td>
        <td class="num">%${{fmt(m.gmPct, 1)}}</td>
        <td class="num">${{fmt(m.ebitda, 1)}}</td>
        <td class="num">${{fmt(m.dso, 1)}}</td>
        <td class="num ${{m.ocf >= 0 ? 'bp-pos' : 'bp-neg'}}">${{fmt(m.ocf, 1)}}</td>
        <td class="num ${{qEbt >= 0 ? 'bp-pos' : 'bp-neg'}}">${{fmt(qEbt, 1)}}</td>
      </tr>`;
    }}).join('');
    savedBlock = `
      <div class="bp-section-title">Kayıtlı Senaryo Karşılaştırması</div>
      <table class="bp-table">
        <thead><tr><th>Senaryo</th><th>Risk</th><th class="num">Ciro</th><th class="num">Brüt Marj</th><th class="num">FAVÖK</th><th class="num">DSO</th><th class="num">OCF (M₺)</th><th class="num">Çeyrek EBT</th></tr></thead>
        <tbody>${{sRows}}</tbody>
      </table>`;
  }}

  return `
    <div class="bp-header">
      <div>
        <h1 class="bp-title">MakroView — Yönetim Kurulu Stres Testi &amp; Nakit Raporu</h1>
        <p class="bp-sub">Senaryo: <strong>${{escapeHtml(activeLabel)}}</strong> · Sektör: <strong>${{escapeHtml(prof.name)}} (${{escapeHtml(prof.badge)}})</strong> · Baz: <strong>${{basisLabel}}</strong> · Kaynak: ${{escapeHtml(srcName)}}</p>
      </div>
      <div class="bp-meta">
        <div>Rapor Tarihi: <strong>${{nowStr}}</strong></div>
        <div>TCMB EVDS 3 Baz: USD ${{fmt(snap.usd_try ?? 0, 2)}} · Ticari Faiz %${{fmt(snap.commercial_loan_rate_pct ?? DATA.base_params.base_loan_rate ?? 0, 1)}}</div>
        <div style="margin-top:3px;">Risk Seviyesi: <span class="bp-pill bp-pill-${{sev}}">${{sev}}</span></div>
      </div>
    </div>

    <div class="bp-kpi-grid">
      <div class="bp-kpi">
        <div class="bp-kpi-lbl">Aylık Ciro</div>
        <div class="bp-kpi-val">${{fmt(sim.rev, 1)}} M₺</div>
        <div class="bp-kpi-sub">Baz: ${{fmt(BASE_SIM.rev, 1)}} M₺ · Hacim ${{fmt(sim.vol, 0)}} ton</div>
      </div>
      <div class="bp-kpi">
        <div class="bp-kpi-lbl">Brüt Marj / FAVÖK</div>
        <div class="bp-kpi-val">%${{fmt(sim.gmPct, 1)}}</div>
        <div class="bp-kpi-sub">FAVÖK: ${{fmt(sim.ebitda, 1)}} M₺ · EBIT: ${{fmt(sim.ebit, 1)}} M₺</div>
      </div>
      <div class="bp-kpi">
        <div class="bp-kpi-lbl">Aylık Nakit Akışı (OCF)</div>
        <div class="bp-kpi-val ${{sim.ocf >= 0 ? 'bp-pos' : 'bp-neg'}}">${{fmt(sim.ocf, 1)}} M₺</div>
        <div class="bp-kpi-sub">DSO: ${{fmt(sim.dso, 1)}} gün · NWC: ${{fmt(sim.nwc, 0)}} M₺</div>
      </div>
      <div class="bp-kpi">
        <div class="bp-kpi-lbl">Çeyreklik Net EBT (FX Dahil)</div>
        <div class="bp-kpi-val ${{sim.quarterlyEbtAfterFx >= 0 ? 'bp-pos' : 'bp-neg'}}">${{fmt(sim.quarterlyEbtAfterFx, 1)}} M₺</div>
        <div class="bp-kpi-sub">Aylık EBT: ${{fmt(sim.ebt, 1)}} M₺ · Kur Farkı: ${{fmt(sim.fxBalanceImpact, 1)}} M₺</div>
      </div>
    </div>

    <div class="bp-section-title">Aktif Makro Şok ve Bilanço / Hazine Varsayımları</div>
    <div class="bp-assump-grid">
      <div class="bp-box">
        <strong>Makro &amp; Ticari Şoklar:</strong><br/>
        Sepet Kur Şoku: <strong>${{fx >= 0 ? '+' : ''}}${{fx}}%</strong> · Ticari Kredi Faizi: <strong>${{rate >= 0 ? '+' : ''}}${{rate}} puan</strong><br/>
        Yİ-ÜFE Şoku: <strong>+${{ppi}}%</strong> · İç Piyasa Kur Geçişkenliği: <strong>%${{pass}}</strong> (Karma Efektif: <strong>%${{fmt(sim.effectiveFxPassPct, 0)}}</strong>)<br/>
        DSO Hedef Aksiyonu: <strong>${{dsoCut}} gün</strong> · Hacim Kaybı (Churn): <strong>-%${{churn}}</strong>
      </div>
      <div class="bp-box">
        <strong>Bilanço &amp; Hazine Profili:</strong><br/>
        Sektör: <strong>${{escapeHtml(prof.name)}}</strong> · Muhasebe: <strong>${{basisLabel}}</strong><br/>
        İthal Hammadde: <strong>%${{Math.round(cfo.importShare * 100)}}</strong> · İhracat (Doğal Hedge): <strong>%${{Math.round(cfo.exportShare * 100)}}</strong><br/>
        NWC Kredi Fonlama: <strong>%${{Math.round(cfo.creditShare * 100)}}</strong> (${{cfo.nwcMonths}} ay yayılım) · Aylık D&amp;A: <strong>${{fmt(cfo.daMonthly, 1)}} M₺</strong><br/>
        Açık FX: <strong>${{fmt(cfo.openFxUsd, 1)}} M$</strong> · Kur Hedge: <strong>%${{Math.round(cfo.fxHedgeRatio * 100)}}</strong> (Net Açık: <strong>${{fmt(sim.netOpenFxUsd, 1)}} M$</strong>) · Sabit Borç Faizi: <strong>${{fmt(cfo.fixedDebtInt, 1)}} M₺/ay</strong>
      </div>
    </div>

    <div class="bp-section-title">Aylık P&amp;L, Nakit Akışı ve Bilanço Kur Etkisi Tablosu</div>
    <table class="bp-table">
      <thead><tr><th>Finansal Metrik</th><th class="num">Baz Senaryo</th><th class="num">Stres Simülasyonu</th><th class="num">Baz Göre Fark</th></tr></thead>
      <tbody>${{pnlRows}}</tbody>
    </table>

    <div class="bp-page-break"></div>
    <div class="bp-header">
      <div>
        <h1 class="bp-title">CFO Karar Özeti &amp; Öncelikli Aksiyon Planı</h1>
        <p class="bp-sub">MakroView · ${{escapeHtml(activeLabel)}} · ${{nowStr}}</p>
      </div>
      <div class="bp-meta">Sayfa 2 / 2</div>
    </div>

    <div class="bp-section-title">Yönetici Değerlendirmesi</div>
    <div class="bp-box" style="margin-bottom:12px;">${{agentSummaryHtml}}</div>

    <div class="bp-section-title">Öncelikli Yönetim Aksiyon Planı</div>
    <table class="bp-table">
      <thead><tr><th>Öncelik</th><th>Sorumlu</th><th>Önerilen Aksiyon</th><th>Hedef Etki</th></tr></thead>
      <tbody>${{actionRowsHtml}}</tbody>
    </table>

    ${{savedBlock}}

    <div class="bp-footer">${{methHtml}}</div>
  `;
}}

function printBoardReport() {{
  const el = document.getElementById('boardPrintReport');
  if (el) el.innerHTML = buildBoardReportHtml();
  window.print();
}}

SAVED_SCENARIOS = loadStoredScenarios();
GUIDE_COMPLETED = loadGuideProgress();
initHeaderAndAgent();
initDealDefaults();
initCsvDropZone();
renderLegend();
renderTrendChart();
onCfoParamChange();
recalcDeal();
renderSavedScenarios();
renderUserGuide();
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
