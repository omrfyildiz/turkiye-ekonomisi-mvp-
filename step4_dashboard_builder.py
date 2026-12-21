"""
MakroView — Adım 4: Modüler Etkileşimli Karar Destek Dashboard Derleyicisi (Bundler)
====================================================================================
- Adım 1 (48 aylık canlı EVDS 3 + ERP verisi), Adım 2 (ekonometrik katsayılar ve
  stres testleri) ve Adım 3 (karar ajanı teşhisleri, canlı Gemini CFO yorumu ve
  30-60-90 günlük aksiyonlar) çıktılarını okur.
- `frontend/template.html`, `frontend/styles.css` ve `frontend/js/*.js` modüllerini
  birleştirerek harici sunucu gerektirmeden tek dosya halinde çalışan
  `dashboard/index.html` çıktısını üretir.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
DATA_PROCESSED_DIR = BASE_DIR / "data" / "processed"
FRONTEND_DIR = BASE_DIR / "frontend"
FRONTEND_JS_DIR = FRONTEND_DIR / "js"
DASHBOARD_DIR = BASE_DIR / "dashboard"

REQUIRED_PLACEHOLDERS = (
    "__MAKROVIEW_STYLES__",
    "__MAKROVIEW_DATA__",
    "__MAKROVIEW_SCRIPTS__",
    "__BASE_DA_MN__",
    "__BASE_DA_TR__",
)


def _load_frontend_bundle() -> tuple[str, str, str]:
    template_path = FRONTEND_DIR / "template.html"
    styles_path = FRONTEND_DIR / "styles.css"
    js_files = sorted(FRONTEND_JS_DIR.glob("*.js"))

    if not template_path.exists() or not styles_path.exists() or not js_files:
        raise FileNotFoundError(
            "frontend/ kaynak dosyaları eksik (template.html, styles.css, js/*.js bekleniyor)."
        )

    template_html = template_path.read_text(encoding="utf-8")
    styles_css = styles_path.read_text(encoding="utf-8")
    scripts_parts = [
        f"// ===== {p.name} =====\n{p.read_text(encoding='utf-8').rstrip()}\n"
        for p in js_files
    ]
    scripts_js = "\n".join(scripts_parts)
    return template_html, styles_css, scripts_js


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
        "gross_margin_pct", "ebitda_margin_pct", "dso_days", "revenue_try",
    ]
    avail_cols = [c for c in wanted_cols if c in df.columns]
    series_records = df[avail_cols].copy()
    series_records["revenue_mn_try"] = (series_records["revenue_try"] / 1e6).round(2)
    series_records = series_records.drop(columns=["revenue_try"])

    bist_json = DATA_PROCESSED_DIR / "bist_backtest_results.json"
    if not bist_json.exists() and (BASE_DIR / "data" / "bist_quarterly_benchmarks.json").exists():
        import step2b_bist_backtest
        step2b_bist_backtest.run_bist_backtest()
    bist_data = json.loads(bist_json.read_text(encoding="utf-8")) if bist_json.exists() else {"companies": []}

    embedded_payload = {
        "summary": summary_data,
        "base_params": base_params,
        "stress": stress_data,
        "agent": agent_data,
        "bist_benchmarks": bist_data,
        "timeseries": series_records.to_dict(orient="records"),
    }
    data_json_str = json.dumps(embedded_payload, ensure_ascii=False)

    template_html, styles_css, scripts_js = _load_frontend_bundle()
    for ph in REQUIRED_PLACEHOLDERS:
        if ph not in template_html:
            raise ValueError(f"frontend/template.html içinde zorunlu yer tutucu eksik: {ph}")

    html = (
        template_html
        .replace("__MAKROVIEW_STYLES__", styles_css)
        .replace("__MAKROVIEW_DATA__", data_json_str)
        .replace("__MAKROVIEW_SCRIPTS__", scripts_js)
        .replace("__BASE_DA_MN__", str(base_da_mn))
        .replace("__BASE_DA_TR__", base_da_tr)
    )

    leftover = re.findall(r"__(?:MAKROVIEW|BASE_DA)_[A-Z_]+__", html)
    if leftover:
        raise ValueError(f"Derlenen HTML içinde doldurulmamış yer tutucu kaldı: {leftover}")

    DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)
    out_file = DASHBOARD_DIR / "index.html"
    out_file.write_text(html, encoding="utf-8")
    return out_file


if __name__ == "__main__":
    path = build_dashboard()
    print("=== MakroView | Adım 4 Modüler Dashboard Oluşturuldu ===")
    print(f"Dashboard : {path}")
