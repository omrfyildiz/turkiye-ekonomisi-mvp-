"""
MakroView — Adım 2: Ekonometri (Newey-West HAC) & Yapısal Muhasebe Stres Motoru
===============================================================================
- Adım 1'de üretilen 48 aylık master veri setini (b2b_kimya_master_48m.csv) okur.
- Makro değişkenlerin (kur sepeti, kimya Yİ-ÜFE, TÜFE, ticari kredi faizi, KKO,
  RKGE ve Kimya SÜE C20) şirket finansalları (Brüt Kâr Marjı, DSO, Satış Hacmi)
  üzerindeki etkilerini Newey-West (HAC) otokorelasyona dirençli OLS ile modeller.
- Durağanlık doğrulaması için DSO modelinin birinci fark (ΔDSO ~ ΔFaiz) testini
  ve Durbin-Watson istatistiğini hesaplar; p > 0.10 olan anlamsız katsayıları
  simülasyondan otomatik filtreler (significant_coefficients).
- Yapısal muhasebe katmanında amortisman (D&A) vergi kalkanını, yenileme maliyeti
  bazlı marjı ve tek seferlik bilanço kur farkı (stok) vs. aylık akış ayrımını
  koruyarak 3 stres senaryosunu simüle eder.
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

try:
    from scipy import stats as sp_stats  # type: ignore
    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False

BASE_DIR = Path(__file__).resolve().parent
DATA_PROCESSED_DIR = BASE_DIR / "data" / "processed"
MASTER_CSV = DATA_PROCESSED_DIR / "b2b_kimya_master_48m.csv"

SIGNIFICANCE_ALPHA = 0.10


def _betacf(a: float, b: float, x: float) -> float:
    """Lentz sürekli kesir algoritmasıyla regülarize edilmemiş beta parçası."""
    max_iter = 200
    eps = 3.0e-12
    fpmin = 1.0e-30
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def _reg_inc_beta(a: float, b: float, x: float) -> float:
    """Regülarize eksik beta fonksiyonu I_x(a, b)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
        + a * math.log(x) + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def _two_sided_t_p(t_val: float, dof: int) -> float:
    """Student-t dağılımı için iki yönlü tam p-değeri."""
    if HAS_SCIPY:
        return float(2.0 * sp_stats.t.sf(abs(t_val), max(dof, 1)))
    df = max(float(dof), 1.0)
    x = df / (df + float(t_val) ** 2)
    return float(max(0.0, min(1.0, _reg_inc_beta(0.5 * df, 0.5, x))))


def _newey_west_cov(X: np.ndarray, resid: np.ndarray, maxlags: int) -> np.ndarray:
    """Bartlett çekirdekli Newey-West (HAC) kovaryans matrisi (küçük örneklem düzeltmeli)."""
    n, p = X.shape
    dof = max(n - p, 1)
    xtx_inv = np.linalg.pinv(X.T @ X)
    # Lag 0 (White heteroskedasticity-consistent)
    Xe = X * resid[:, None]
    S = Xe.T @ Xe
    # Bartlett lags 1..maxlags
    for lag in range(1, maxlags + 1):
        w = 1.0 - lag / (maxlags + 1.0)
        gamma = Xe[lag:].T @ Xe[:-lag]
        S = S + w * (gamma + gamma.T)
    scale = n / dof  # küçük örneklem serbestlik derecesi düzeltmesi
    return scale * (xtx_inv @ S @ xtx_inv)


def fit_ols_model(
    df: pd.DataFrame,
    target_col: str,
    feature_cols: List[str],
    alpha: float = SIGNIFICANCE_ALPHA,
) -> Dict:
    """
    Newey-West (HAC) otokorelasyona ve değişen varyansa dirençli OLS regresyonu kurar.
    p > alpha olan katsayıları significant_coefficients içinde 0.0 olarak filtreler.
    """
    avail_features = [c for c in feature_cols if c in df.columns]
    sub = df[[target_col] + avail_features].dropna()
    y = sub[target_col].to_numpy(dtype=float)
    X_raw = sub[avail_features].to_numpy(dtype=float)
    n, k = X_raw.shape
    X = np.column_stack([np.ones(n), X_raw])
    names = ["const"] + avail_features
    dof = max(n - (k + 1), 1)
    maxlags = max(1, int(round(4.0 * ((n / 100.0) ** (2.0 / 9.0)))))

    if HAS_STATSMODELS:
        model = sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": maxlags, "use_correction": True})
        resid = np.asarray(model.resid, dtype=float)
        params = {name: round(float(val), 4) for name, val in zip(names, model.params)}
        std_errs = {name: round(float(val), 4) for name, val in zip(names, model.bse)}
        t_stats = {name: round(float(val), 3) for name, val in zip(names, model.tvalues)}
        p_values = {name: round(_two_sided_t_p(float(val), dof), 4) for name, val in zip(names, model.tvalues)}
        r2 = round(float(model.rsquared), 4)
        adj_r2 = round(float(model.rsquared_adj), 4)
        engine = "statsmodels_ols_hac"
    else:
        beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
        y_hat = X @ beta
        resid = y - y_hat
        sse = float(np.sum(resid ** 2))
        sst = float(np.sum((y - np.mean(y)) ** 2))
        r2 = round(1.0 - sse / sst if sst > 0 else 0.0, 4)
        adj_r2 = round(1.0 - (1.0 - r2) * (n - 1) / dof, 4)
        cov = _newey_west_cov(X, resid, maxlags=maxlags)
        se = np.sqrt(np.maximum(np.diag(cov), 1e-12))
        t_vals = beta / se

        params = {name: round(float(val), 4) for name, val in zip(names, beta)}
        std_errs = {name: round(float(val), 4) for name, val in zip(names, se)}
        t_stats = {name: round(float(val), 3) for name, val in zip(names, t_vals)}
        p_values = {name: round(_two_sided_t_p(float(val), dof), 4) for name, val in zip(names, t_vals)}
        engine = "numpy_ols_hac"

    sse_val = float(np.sum(resid ** 2))
    dw_stat = round(float(np.sum(np.diff(resid) ** 2) / sse_val), 3) if sse_val > 1e-12 else 2.0

    sig_params: Dict[str, float] = {}
    filtered_out: List[str] = []
    for name, val in params.items():
        if name == "const" or p_values[name] <= alpha:
            sig_params[name] = val
        else:
            sig_params[name] = 0.0
            filtered_out.append(name)

    return {
        "target": target_col,
        "features": avail_features,
        "n_obs": int(n),
        "engine": engine,
        "hac_maxlags": int(maxlags),
        "durbin_watson": dw_stat,
        "significance_alpha": alpha,
        "r_squared": r2,
        "adj_r_squared": adj_r2,
        "coefficients": params,
        "significant_coefficients": sig_params,
        "filtered_out_features": filtered_out,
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
    aylık ve çeyreklik P&L ile Nakit Akışı etkilerini hesaplar.
    Yalnızca istatistiksel olarak anlamlı (p <= 0.10) ekonometrik katsayılar kullanılır.
    """
    recent = df.tail(3)
    base_rev = float(recent["revenue_try"].mean())
    base_cogs = float(recent["cogs_try"].mean())
    base_opex = float(recent["opex_try"].mean())
    base_da = round(base_rev * 0.02, 2)  # Aylık amortisman & itfa (ciro ~%2, kimya üretim tesisi)
    base_gm_pct = float(recent["gross_margin_pct"].mean())
    base_dso = float(recent["dso_days"].mean())
    base_dio = float(recent["dio_days"].mean())
    base_dpo = float(recent["dpo_days"].mean())
    base_loan_rate = float(recent["commercial_loan_rate"].mean())
    base_vol = max(float(recent["sales_volume_ton"].mean()), 1e-6)
    base_usd = float(recent["usd_try"].iloc[-1]) if "usd_try" in recent.columns else 50.0
    base_unit_price = base_rev / base_vol
    base_unit_cogs = base_cogs / base_vol

    gm_coef = gm_model["significant_coefficients"]
    dso_coef = dso_model["significant_coefficients"]
    vol_coef = vol_model["significant_coefficients"]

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
    open_fx_usd_mn = 5.0

    for spec in scenarios_spec:
        fx_s = spec["fx_shock_pct"]
        rate_s = spec["rate_shock_pp"]
        yi_ufe_s = spec["yi_ufe_shock_pct"]
        tufe_s = spec["tufe_shock_pct"]

        # 1) Hacim etkisi (yalnızca p <= 0.10 anlamlı katsayılar; anlamsızsa 0)
        delta_vol = vol_coef.get("commercial_loan_rate_lag1", 0.0) * rate_s
        sim_vol = max(base_vol + delta_vol, base_vol * 0.70)

        # 2) Yenileme maliyeti (replacement cost) bazlı birim maliyet & fiyat şoku
        sim_unit_cogs = base_unit_cogs * (1.0 + 0.72 * (fx_s / 100.0) + 0.28 * (yi_ufe_s / 100.0))
        sim_unit_price = base_unit_price * (1.0 + 0.55 * (fx_s / 100.0) + 0.15 * (yi_ufe_s / 100.0))

        sim_rev = max(sim_vol * sim_unit_price, 1e-6)
        sim_cogs = sim_vol * sim_unit_cogs
        sim_gp = sim_rev - sim_cogs
        structural_gm_pct = (sim_gp / sim_rev) * 100.0

        # Ekonometrik çapraz doğrulama metriği (yalnızca anlamlı katsayılarla)
        ufe_key = next((k for k in gm_coef if k.startswith("yi_ufe_") and k.endswith("_mom_pct")), "yi_ufe_mom_pct")
        econ_delta_gm = (
            gm_coef.get("fx_basket_mom_pct", 0.0) * fx_s
            + gm_coef.get(ufe_key, 0.0) * yi_ufe_s
            + gm_coef.get("commercial_loan_rate", 0.0) * rate_s
        )
        econ_gm_pct = max(base_gm_pct + econ_delta_gm, -50.0)

        # OPEX artışı (TÜFE %65 + Yİ-ÜFE %35)
        sim_opex = base_opex * (1.0 + 0.65 * (tufe_s / 100.0) + 0.35 * (yi_ufe_s / 100.0))
        sim_ebitda = sim_gp - sim_opex
        sim_ebitda_margin_pct = (sim_ebitda / sim_rev) * 100.0
        sim_ebit = sim_ebitda - base_da

        # 3) DSO ve İşletme Sermayesi etkisi (dinamik sınırlar; DSO > 180 gün kırpılmaz)
        delta_dso = (
            dso_coef.get("commercial_loan_rate_lag1", 0.0) * rate_s
            + dso_coef.get("tufe_mom_pct", 0.0) * tufe_s
            + dso_coef.get("fx_basket_mom_pct", 0.0) * fx_s
        )
        dso_lo = max(5.0, min(35.0, base_dso * 0.4))
        dso_hi = min(365.0, max(180.0, base_dso + 75.0))
        sim_dso = float(np.clip(base_dso + delta_dso, dso_lo, dso_hi))
        sim_dio = max(base_dio + 0.12 * fx_s, 0.0)
        sim_dpo = max(base_dpo - 0.10 * rate_s, 0.0)
        sim_ccc = sim_dso + sim_dio - sim_dpo

        sim_receivables = (sim_rev / 30.0) * sim_dso
        sim_inventory = (sim_cogs / 30.0) * sim_dio
        sim_payables = (sim_cogs / 30.0) * sim_dpo
        sim_nwc = sim_receivables + sim_inventory - sim_payables

        sim_loan_rate = base_loan_rate + rate_s
        sim_fin_cost = sim_nwc * 0.55 * ((sim_loan_rate / 100.0) / 12.0)
        # Gerçek EBT: Amortisman (D&A) ve finansman maliyeti düşülmüş aylık kâr
        sim_ebt = sim_ebit - sim_fin_cost

        if base_nwc is None:
            base_nwc = sim_nwc
            base_ebitda = sim_ebitda
            nwc_shock_outflow = 0.0
        else:
            nwc_shock_outflow = (sim_nwc - base_nwc) / 3.0

        # İşletme Nakit Akışı (OCF): D&A nakit dışı olduğundan FAVÖK bazlı
        sim_ocf = sim_ebitda - sim_fin_cost - nwc_shock_outflow
        if base_ocf is None:
            base_ocf = sim_ocf

        # Bilanço açık döviz pozisyonu kur farkı: tek seferlik stok yeniden değerleme etkisi
        fx_onetime_try = -(open_fx_usd_mn * 1e6 * base_usd * (fx_s / 100.0))
        quarterly_ebt_after_fx = 3.0 * sim_ebt + fx_onetime_try

        row = {
            "scenario_id": spec["id"],
            "scenario_name": spec["name"],
            "description": spec["description"],
            "monthly_revenue_mn_try": round(sim_rev / 1e6, 2),
            "monthly_cogs_mn_try": round(sim_cogs / 1e6, 2),
            "gross_margin_pct": round(structural_gm_pct, 2),
            "econ_predicted_gm_pct": round(econ_gm_pct, 2),
            "monthly_ebitda_mn_try": round(sim_ebitda / 1e6, 2),
            "monthly_da_mn_try": round(base_da / 1e6, 2),
            "monthly_ebit_mn_try": round(sim_ebit / 1e6, 2),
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
            "fx_balance_onetime_mn_try": round(fx_onetime_try / 1e6, 2),
            "quarterly_ebt_after_fx_mn_try": round(quarterly_ebt_after_fx / 1e6, 2),
        }
        rows.append(row)

    return pd.DataFrame(rows), rows


SECTOR_SERIES_MAP = {
    "general": ("yi_ufe_mom_pct", "sue_total_index"),
    "kimya": ("yi_ufe_chem_mom_pct", "sue_chem_index"),
    "gida": ("yi_ufe_c10_mom_pct", "sue_c10_index"),
    "tekstil": ("yi_ufe_c13_mom_pct", "sue_c13_index"),
    "metal": ("yi_ufe_c24_mom_pct", "sue_c24_index"),
    "makine": ("yi_ufe_c28_mom_pct", "sue_c28_index"),
    "otomotiv": ("yi_ufe_c29_mom_pct", "sue_c29_index"),
}


def run_econometric_engine(sector: str = "kimya") -> Dict:
    """Ekonometrik modelleri (Newey-West HAC) ve stres testi simülasyonlarını çalıştırır."""
    if not MASTER_CSV.exists():
        raise FileNotFoundError(
            f"{MASTER_CSV} bulunamadı. Önce 'python3 step1_data_pipeline.py' çalıştırın."
        )

    df = pd.read_csv(MASTER_CSV, parse_dates=["date"])
    pref_ufe, pref_sue = SECTOR_SERIES_MAP.get(sector, SECTOR_SERIES_MAP["general"])

    # Model 1: Brüt Kâr Marjı Duyarlılığı (sektörel Yİ-ÜFE, yoksa genel Yİ-ÜFE fallback)
    ufe_col = pref_ufe if (pref_ufe in df.columns and df[pref_ufe].notna().sum() >= 24) else "yi_ufe_mom_pct"
    gm_model = fit_ols_model(
        df,
        target_col="gross_margin_pct",
        feature_cols=["fx_basket_mom_pct", "fx_basket_mom_lag1", ufe_col, "commercial_loan_rate"],
    )

    # Model 2: Tahsilat Vadesi (DSO) Duyarlılığı (gecikmeli ticari faiz, enflasyon, kur)
    dso_model = fit_ols_model(
        df,
        target_col="dso_days",
        feature_cols=["commercial_loan_rate_lag1", "tufe_mom_pct", "fx_basket_mom_pct"],
    )

    # Model 2b: Durağanlık / Birinci Fark Doğrulaması (ΔDSO ~ ΔFaiz_lag1 + ΔKur)
    diff_df = pd.DataFrame({
        "dso_diff": df["dso_days"].diff(),
        "loan_rate_lag1_diff": df["commercial_loan_rate_lag1"].diff(),
        "fx_mom_diff": df["fx_basket_mom_pct"].diff(),
    }).dropna()
    dso_diff_model = fit_ols_model(
        diff_df,
        target_col="dso_diff",
        feature_cols=["loan_rate_lag1_diff", "fx_mom_diff"],
    )

    # Model 3: Satış Hacmi Duyarlılığı — sektörel SÜE (yoksa genel SÜE fallback), KKO, RKGE + Faiz
    sue_col = pref_sue if (pref_sue in df.columns and df[pref_sue].notna().sum() >= 24) else "sue_total_index"
    vol_features = ["commercial_loan_rate_lag1"]
    for col in (sue_col, "kko_rate", "rkge_index"):
        if col in df.columns and df[col].notna().sum() >= 24:
            vol_features.append(col)
    if len(vol_features) == 1:
        vol_features.append("tufe_yoy_pct")
    vol_model = fit_ols_model(
        df,
        target_col="sales_volume_ton",
        feature_cols=vol_features,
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
            "dso_first_diff_check": dso_diff_model,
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
    print("=== MakroView | Adım 2 Ekonometri (Newey-West HAC) & Stres Testi Tamamlandı ===")
    print(f"Motor : {results['engine_used']} | Gözlem: {results['dataset_rows']} ay")

    gm = results["econometric_models"]["gross_margin_model"]
    dso = results["econometric_models"]["dso_model"]
    dso_d = results["econometric_models"]["dso_first_diff_check"]
    vol = results["econometric_models"]["sales_volume_model"]
    print(f"\n[Model 1: Brüt Marj] R²={gm['r_squared']:.3f} | DW={gm['durbin_watson']} | Filtrelenen (p>0.10): {gm['filtered_out_features']}")
    print(f"[Model 2: DSO Vade ] R²={dso['r_squared']:.3f} | DW={dso['durbin_watson']} | Faiz(t-1)={dso['significant_coefficients']['commercial_loan_rate_lag1']:+.3f} (p={dso['p_values']['commercial_loan_rate_lag1']}) | Filtrelenen: {dso['filtered_out_features']}")
    print(f"[Model 2b: ΔDSO    ] R²={dso_d['r_squared']:.3f} | DW={dso_d['durbin_watson']} | ΔFaiz(t-1)={dso_d['coefficients']['loan_rate_lag1_diff']:+.3f} (p={dso_d['p_values']['loan_rate_lag1_diff']})")
    print(f"[Model 3: Hacim    ] R²={vol['r_squared']:.3f} | DW={vol['durbin_watson']} | Özellikler={vol['features']} | Filtrelenen: {vol['filtered_out_features']}")

    print("\n--- Stres Testi Özeti (Aylık Akış + Tek Seferlik FX, Milyon TL) ---")
    header = f"{'Senaryo':<48} | {'Brüt%':>6} | {'FAVÖK':>6} | {'EBIT':>6} | {'EBT':>7} | {'DSO':>5} | {'Nakit':>7}"
    print(header)
    print("-" * len(header))
    for s in results["stress_test_scenarios"]:
        print(
            f"{s['scenario_name']:<48} | "
            f"{s['gross_margin_pct']:>5.1f}% | "
            f"{s['monthly_ebitda_mn_try']:>6.2f} | "
            f"{s['monthly_ebit_mn_try']:>6.2f} | "
            f"{s['monthly_ebt_mn_try']:>7.2f} | "
            f"{s['dso_days']:>5.1f} | "
            f"{s['monthly_ocf_mn_try']:>7.2f}"
        )
    print(f"\nÇıktılar: {results['outputs']['comparison_csv']}")
