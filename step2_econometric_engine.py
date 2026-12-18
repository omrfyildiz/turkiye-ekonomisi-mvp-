"""
Türkiye Ekonomisi Asistanı — MVP Adım 2: Ekonometri & Stres Testi Motoru
========================================================================
- Adım 1'de üretilen 48 aylık master veri setini (b2b_kimya_master_48m.csv) okur.
- Makro değişkenlerin (kur sepeti, Yİ-ÜFE, TÜFE, ticari kredi faizi) şirket
  finansalları (Brüt Kâr Marjı, DSO, Satış Hacmi) üzerindeki anlık ve gecikmeli
  etkilerini OLS regresyonu ile modeller (statsmodels varsa onu, yoksa eşdeğer
  NumPy OLS motorunu kullanır).
- 3 kurumsal stres testi senaryosunu (Kur Şoku %20, Faiz/Likidite Sıkılaşması,
  Kombine Stres) P&L ve Nakit Akışı düzeyinde simüle eder.
- Sonuçları Adım 3 (LangGraph Ajanı) ve Adım 4 (Dashboard) için JSON ve CSV
  olarak dışa aktarır.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

try:
    import statsmodels.api as sm  # type: ignore
    HAS_STATSMODELS = True
except ImportError:
    HAS_STATSMODELS = False

BASE_DIR = Path(__file__).resolve().parent
DATA_PROCESSED_DIR = BASE_DIR / "data" / "processed"
MASTER_CSV = DATA_PROCESSED_DIR / "b2b_kimya_master_48m.csv"


def _two_sided_normal_p(t_val: float) -> float:
    """Büyük/orta örneklem için iki yönlü p-değeri yaklaşımı."""
    return float(math.erfc(abs(t_val) / math.sqrt(2.0)))


def fit_ols_model(
    df: pd.DataFrame,
    target_col: str,
    feature_cols: List[str],
) -> Dict:
    """
    OLS regresyonu kurar. statsmodels kuruluysa statsmodels.OLS,
    kurulu değilse tam analitik NumPy OLS kullanır.
    """
    sub = df[[target_col] + feature_cols].dropna()
    y = sub[target_col].to_numpy(dtype=float)
    X_raw = sub[feature_cols].to_numpy(dtype=float)
    n, k = X_raw.shape
    X = np.column_stack([np.ones(n), X_raw])
    names = ["const"] + feature_cols

    if HAS_STATSMODELS:
        model = sm.OLS(y, X).fit()
        params = {name: round(float(val), 4) for name, val in zip(names, model.params)}
        std_errs = {name: round(float(val), 4) for name, val in zip(names, model.bse)}
        t_stats = {name: round(float(val), 3) for name, val in zip(names, model.tvalues)}
        p_values = {name: round(float(val), 4) for name, val in zip(names, model.pvalues)}
        r2 = round(float(model.rsquared), 4)
        adj_r2 = round(float(model.rsquared_adj), 4)
        engine = "statsmodels_ols"
    else:
        beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
        y_hat = X @ beta
        resid = y - y_hat
        sse = float(np.sum(resid ** 2))
        sst = float(np.sum((y - np.mean(y)) ** 2))
        r2 = round(1.0 - sse / sst if sst > 0 else 0.0, 4)
        dof = max(n - (k + 1), 1)
        adj_r2 = round(1.0 - (1.0 - r2) * (n - 1) / dof, 4)
        sigma2 = sse / dof
        cov = sigma2 * np.linalg.pinv(X.T @ X)
        se = np.sqrt(np.maximum(np.diag(cov), 1e-12))
        t_vals = beta / se

        params = {name: round(float(val), 4) for name, val in zip(names, beta)}
        std_errs = {name: round(float(val), 4) for name, val in zip(names, se)}
        t_stats = {name: round(float(val), 3) for name, val in zip(names, t_vals)}
        p_values = {name: round(_two_sided_normal_p(float(val)), 4) for name, val in zip(names, t_vals)}
        engine = "numpy_ols"

    return {
        "target": target_col,
        "features": feature_cols,
        "n_obs": int(n),
        "engine": engine,
        "r_squared": r2,
        "adj_r_squared": adj_r2,
        "coefficients": params,
        "std_errors": std_errs,
        "t_stats": t_stats,
        "p_values": p_values,
    }


def simulate_stress_scenarios(
    df: pd.DataFrame,
    gm_model: Dict,
    dso_model: Dict,
    vol_model: Dict,
) -> Tuple[pd.DataFrame, List[Dict]]:
    """
    Son 3 aylık ortalama baz üzerinden 3 makro stres testi senaryosunun
    aylık ve yıllıklandırılmış P&L ile Nakit Akışı etkilerini hesaplar.
    """
    recent = df.tail(3)
    base_rev = float(recent["revenue_try"].mean())
    base_cogs = float(recent["cogs_try"].mean())
    base_opex = float(recent["opex_try"].mean())
    base_gm_pct = float(recent["gross_margin_pct"].mean())
    base_dso = float(recent["dso_days"].mean())
    base_dio = float(recent["dio_days"].mean())
    base_dpo = float(recent["dpo_days"].mean())
    base_loan_rate = float(recent["commercial_loan_rate"].mean())
    base_vol = float(recent["sales_volume_ton"].mean())
    base_unit_price = base_rev / base_vol
    base_unit_cogs = base_cogs / base_vol

    gm_coef = gm_model["coefficients"]
    dso_coef = dso_model["coefficients"]
    vol_coef = vol_model["coefficients"]

    # Senaryo parametreleri (Baz senaryoya eklenen şoklar)
    scenarios_spec = [
        {
            "id": "baseline",
            "name": "Baz Senaryo (Son 3 Ay Ort.)",
            "fx_shock_pct": 0.0,
            "rate_shock_pp": 0.0,
            "yi_ufe_shock_pct": 0.0,
            "tufe_shock_pct": 0.0,
            "description": "Mevcut makro koşulların devam ettiği referans durum.",
        },
        {
            "id": "scenario_a_fx_shock",
            "name": "Senaryo A: Kur Şoku (+%20)",
            "fx_shock_pct": 20.0,
            "rate_shock_pp": 0.0,
            "yi_ufe_shock_pct": 5.5,
            "tufe_shock_pct": 4.0,
            "description": "USD/TRY ve EUR/TRY sepet kurunda ani %20 yükseliş ve ithal hammadde maliyet sıçraması.",
        },
        {
            "id": "scenario_b_rate_tightening",
            "name": "Senaryo B: Faiz & Likidite Sıkılaşması (+10 puan)",
            "fx_shock_pct": 0.0,
            "rate_shock_pp": 10.0,
            "yi_ufe_shock_pct": 0.0,
            "tufe_shock_pct": 0.0,
            "description": "Ticari kredi faizlerinde +1000 bps artış, DSO uzaması ve finansman maliyeti baskısı.",
        },
        {
            "id": "scenario_c_combined_stress",
            "name": "Senaryo C: Kombine Stres (Kur +%20 & Faiz +10 puan)",
            "fx_shock_pct": 20.0,
            "rate_shock_pp": 10.0,
            "yi_ufe_shock_pct": 6.5,
            "tufe_shock_pct": 5.0,
            "description": "Yüksek kur sıçraması, enflasyonist maliyet artışı ve sıkı finansal koşulların bileşik etkisi.",
        },
    ]

    rows: List[Dict] = []
    base_ebitda = None
    base_ocf = None
    base_nwc = None

    for spec in scenarios_spec:
        fx_s = spec["fx_shock_pct"]
        rate_s = spec["rate_shock_pp"]
        yi_ufe_s = spec["yi_ufe_shock_pct"]
        tufe_s = spec["tufe_shock_pct"]

        # 1) Hacim etkisi (ekonometrik model katsayısı ile)
        delta_vol = vol_coef.get("commercial_loan_rate_lag1", 0.0) * rate_s
        sim_vol = max(base_vol + delta_vol, base_vol * 0.70)

        # 2) Birim maliyet ve fiyat şoku (anlık dönem: COGS %72 ithal FX + %28 Yİ-ÜFE;
        #    B2B satış fiyatı sözleşme katılığı nedeniyle anlık dönemde %55 FX + %15 Yİ-ÜFE yansıtabilir)
        sim_unit_cogs = base_unit_cogs * (1.0 + 0.72 * (fx_s / 100.0) + 0.28 * (yi_ufe_s / 100.0))
        sim_unit_price = base_unit_price * (1.0 + 0.55 * (fx_s / 100.0) + 0.15 * (yi_ufe_s / 100.0))

        sim_rev = sim_vol * sim_unit_price
        sim_cogs = sim_vol * sim_unit_cogs
        sim_gp = sim_rev - sim_cogs
        structural_gm_pct = (sim_gp / sim_rev) * 100.0

        # Ekonometrik modelin öngördüğü marj değişimi (çapraz doğrulama metriği)
        econ_delta_gm = (
            gm_coef.get("fx_basket_mom_pct", 0.0) * fx_s
            + gm_coef.get("yi_ufe_mom_pct", 0.0) * yi_ufe_s
            + gm_coef.get("commercial_loan_rate", 0.0) * rate_s
        )
        econ_gm_pct = max(base_gm_pct + econ_delta_gm, 2.0)

        # OPEX artışı (TÜFE %65 + Yİ-ÜFE %35)
        sim_opex = base_opex * (1.0 + 0.65 * (tufe_s / 100.0) + 0.35 * (yi_ufe_s / 100.0))
        sim_ebitda = sim_gp - sim_opex
        sim_ebitda_margin_pct = (sim_ebitda / sim_rev) * 100.0

        # 3) DSO ve İşletme Sermayesi etkisi (Model 2 katsayılarıyla)
        delta_dso = (
            dso_coef.get("commercial_loan_rate_lag1", 0.0) * rate_s
            + dso_coef.get("tufe_mom_pct", 0.0) * tufe_s
            + dso_coef.get("fx_basket_mom_pct", 0.0) * fx_s
        )
        sim_dso = float(np.clip(base_dso + delta_dso, 55.0, 145.0))
        sim_dio = base_dio + 0.12 * fx_s
        sim_dpo = max(base_dpo - 0.10 * rate_s, 35.0)
        sim_ccc = sim_dso + sim_dio - sim_dpo

        sim_receivables = (sim_rev / 30.0) * sim_dso
        sim_inventory = (sim_cogs / 30.0) * sim_dio
        sim_payables = (sim_cogs / 30.0) * sim_dpo
        sim_nwc = sim_receivables + sim_inventory - sim_payables

        sim_loan_rate = base_loan_rate + rate_s
        sim_fin_cost = sim_nwc * 0.55 * ((sim_loan_rate / 100.0) / 12.0)
        sim_ebt = sim_ebitda - sim_fin_cost

        if base_nwc is None:
            base_nwc = sim_nwc
            base_ebitda = sim_ebitda
            nwc_shock_outflow = 0.0
        else:
            # Şok çeyreğinde (3 aya yayılmış) aylık ilave işletme sermayesi nakit çıkışı
            nwc_shock_outflow = (sim_nwc - base_nwc) / 3.0

        sim_ocf = sim_ebitda - sim_fin_cost - nwc_shock_outflow
        if base_ocf is None:
            base_ocf = sim_ocf

        row = {
            "scenario_id": spec["id"],
            "scenario_name": spec["name"],
            "description": spec["description"],
            "monthly_revenue_mn_try": round(sim_rev / 1e6, 2),
            "monthly_cogs_mn_try": round(sim_cogs / 1e6, 2),
            "gross_margin_pct": round(structural_gm_pct, 2),
            "econ_predicted_gm_pct": round(econ_gm_pct, 2),
            "monthly_ebitda_mn_try": round(sim_ebitda / 1e6, 2),
            "ebitda_margin_pct": round(sim_ebitda_margin_pct, 2),
            "ebitda_delta_vs_base_mn_try": round((sim_ebitda - base_ebitda) / 1e6, 2),
            "dso_days": round(sim_dso, 1),
            "ccc_days": round(sim_ccc, 1),
            "nwc_mn_try": round(sim_nwc / 1e6, 2),
            "nwc_delta_vs_base_mn_try": round((sim_nwc - base_nwc) / 1e6, 2),
            "monthly_financing_cost_mn_try": round(sim_fin_cost / 1e6, 2),
            "monthly_ebt_mn_try": round(sim_ebt / 1e6, 2),
            "monthly_ocf_mn_try": round(sim_ocf / 1e6, 2),
            "ocf_delta_vs_base_mn_try": round((sim_ocf - base_ocf) / 1e6, 2),
        }
        rows.append(row)

    return pd.DataFrame(rows), rows


def run_econometric_engine() -> Dict:
    """Ekonometrik modelleri ve stres testi simülasyonlarını çalıştırır."""
    if not MASTER_CSV.exists():
        raise FileNotFoundError(
            f"{MASTER_CSV} bulunamadı. Önce 'python3 step1_data_pipeline.py' çalıştırın."
        )

    df = pd.read_csv(MASTER_CSV, parse_dates=["date"])

    # Model 1: Brüt Kâr Marjı Duyarlılığı (anlık + 1 ay gecikmeli kur, Yİ-ÜFE, ticari faiz)
    gm_model = fit_ols_model(
        df,
        target_col="gross_margin_pct",
        feature_cols=["fx_basket_mom_pct", "fx_basket_mom_lag1", "yi_ufe_mom_pct", "commercial_loan_rate"],
    )

    # Model 2: Tahsilat Vadesi (DSO) Duyarlılığı (gecikmeli ticari faiz, enflasyon, kur)
    dso_model = fit_ols_model(
        df,
        target_col="dso_days",
        feature_cols=["commercial_loan_rate_lag1", "tufe_mom_pct", "fx_basket_mom_pct"],
    )

    # Model 3: Satış Hacmi Duyarlılığı (gecikmeli ticari faiz, yıllık enflasyon)
    vol_model = fit_ols_model(
        df,
        target_col="sales_volume_ton",
        feature_cols=["commercial_loan_rate_lag1", "tufe_yoy_pct"],
    )

    stress_df, stress_list = simulate_stress_scenarios(df, gm_model, dso_model, vol_model)

    csv_out = DATA_PROCESSED_DIR / "stress_test_comparison.csv"
    json_out = DATA_PROCESSED_DIR / "econometric_stress_results.json"

    stress_df.to_csv(csv_out, index=False)

    payload = {
        "engine_used": gm_model["engine"],
        "dataset_rows": int(len(df)),
        "date_range": {
            "start": df["date"].min().strftime("%Y-%m-%d"),
            "end": df["date"].max().strftime("%Y-%m-%d"),
        },
        "econometric_models": {
            "gross_margin_model": gm_model,
            "dso_model": dso_model,
            "sales_volume_model": vol_model,
        },
        "stress_test_scenarios": stress_list,
        "outputs": {
            "comparison_csv": str(csv_out),
            "results_json": str(json_out),
        },
    }
    json_out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload


if __name__ == "__main__":
    results = run_econometric_engine()
    print("=== Türkiye Ekonomisi Asistanı | Adım 2 Ekonometri & Stres Testi Tamamlandı ===")
    print(f"Motor : {results['engine_used']} | Gözlem: {results['dataset_rows']} ay")

    gm = results["econometric_models"]["gross_margin_model"]
    dso = results["econometric_models"]["dso_model"]
    print(f"\n[Model 1: Brüt Marj] R² = {gm['r_squared']:.3f} | Kur Şoku (t) = {gm['coefficients']['fx_basket_mom_pct']:+.3f} puan/%1 kur | Kur (t-1) = {gm['coefficients']['fx_basket_mom_lag1']:+.3f}")
    print(f"[Model 2: DSO Vade ] R² = {dso['r_squared']:.3f} | Ticari Faiz (t-1) = {dso['coefficients']['commercial_loan_rate_lag1']:+.3f} gün/+1 puan faiz")

    print("\n--- Stres Testi Özeti (Aylık, Milyon TL) ---")
    header = f"{'Senaryo':<48} | {'Brüt%':>6} | {'FAVÖK':>7} | {'DSO':>5} | {'Fin.Mal.':>8} | {'Nakit Ak.':>9}"
    print(header)
    print("-" * len(header))
    for s in results["stress_test_scenarios"]:
        print(
            f"{s['scenario_name']:<48} | "
            f"{s['gross_margin_pct']:>5.1f}% | "
            f"{s['monthly_ebitda_mn_try']:>7.2f} | "
            f"{s['dso_days']:>5.1f} | "
            f"{s['monthly_financing_cost_mn_try']:>8.2f} | "
            f"{s['monthly_ocf_mn_try']:>9.2f}"
        )
    print(f"\nÇıktılar: {results['outputs']['comparison_csv']}")
