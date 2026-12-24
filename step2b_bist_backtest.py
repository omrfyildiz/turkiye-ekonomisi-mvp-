"""
MakroView — Faz 2: 4 Sektörlü Gerçek BIST Şirketleri Çeyreklik Walk-Forward Backtest Motoru
===========================================================================================
- `data/bist_quarterly_benchmarks.json` içindeki gerçek KAP çeyreklik finansalları
  (AKSA · Kimya, FROTO · Otomotiv, EREGL · Ana Metal, ULKER · Gıda) okur.
- `data/processed/b2b_kimya_master_48m.csv` içindeki aylık TCMB EVDS 3 makro serilerini
  çeyreklik bazda (Q1–Q4) özetler ve her şirketin kendi NACE sektör Yİ-ÜFE / SÜE
  serisiyle hizalar.
- Her çeyrekte bir önceki çeyrekten güncel çeyreğe geçerken gerçekleşen gerçek makro
  şokları (ΔSepet Kur %, ΔYİ-ÜFE %, ΔTicari Kredi Faizi puan) MakroView finansal
  aktarım motorundan geçirir (TMS 29 şirketlerinde çifte enflasyon koruması aktif).
- Çıktı: Şirket bazında Brüt Marj MAE/RMSE, FAVÖK Marjı MAE/RMSE ve Yön Doğruluğu (%).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
BENCHMARK_JSON = BASE_DIR / "data" / "bist_quarterly_benchmarks.json"
MASTER_CSV = BASE_DIR / "data" / "processed" / "b2b_kimya_master_48m.csv"
OUT_JSON = BASE_DIR / "data" / "processed" / "bist_backtest_results.json"

SECTOR_UFE_COL = {
    "kimya": "yi_ufe_chem_mom_pct",
    "otomotiv": "yi_ufe_c29_mom_pct",
    "metal": "yi_ufe_c24_mom_pct",
    "gida": "yi_ufe_c10_mom_pct",
}


def _aggregate_macro_quarterly(df: pd.DataFrame) -> dict[str, dict[str, float]]:
    work = df.copy()
    work["dt"] = pd.to_datetime(work["date"])
    work["period"] = work["dt"].dt.to_period("Q").astype(str)

    out: dict[str, dict[str, float]] = {}
    prev_fx = None
    prev_rate = None

    for period, grp in work.groupby("period", sort=True):
        grp = grp.sort_values("dt")
        fx_end = float(grp["fx_basket"].iloc[-1])
        rate_avg = float(grp["commercial_loan_rate"].mean())
        fx_qoq_pct = ((fx_end / prev_fx) - 1.0) * 100.0 if prev_fx else float(grp["fx_basket_mom_pct"].sum())
        rate_delta_pp = (rate_avg - prev_rate) if prev_rate is not None else 0.0

        rec = {
            "fx_end": round(fx_end, 4),
            "fx_qoq_pct": round(fx_qoq_pct, 2),
            "commercial_loan_rate": round(rate_avg, 2),
            "rate_delta_pp": round(rate_delta_pp, 2),
            "yi_ufe_qoq_pct": round(float(grp["yi_ufe_mom_pct"].sum()), 2),
            "tufe_qoq_pct": round(float(grp["tufe_mom_pct"].sum()), 2),
        }
        for sec, col in SECTOR_UFE_COL.items():
            if col in grp.columns:
                rec[f"ufe_{sec}_qoq_pct"] = round(float(grp[col].sum()), 2)
            else:
                rec[f"ufe_{sec}_qoq_pct"] = rec["yi_ufe_qoq_pct"]
        out[period] = rec
        prev_fx = fx_end
        prev_rate = rate_avg

    return out


def _predict_next_quarter_margins(
    prev_q: dict,
    macro_q: dict[str, float],
    company: dict,
) -> tuple[float, float]:
    """MakroView finansal aktarım motoruyla t-1 -> t çeyreklik marj tahmini."""
    rev_prev = float(prev_q["revenue_mn"])
    gm_prev = float(prev_q["gross_margin_pct"]) / 100.0
    ebitda_prev = float(prev_q["ebitda_mn"])
    cogs_prev = rev_prev * (1.0 - gm_prev)
    gp_prev = rev_prev - cogs_prev
    da_addback_prev = max(ebitda_prev - gp_prev, 0.0)
    opex_prev = max(gp_prev - ebitda_prev, 0.0)

    is_tms29 = company.get("accounting_basis") == "tms29_vuk"
    import_share = float(company.get("import_share_pct", 55)) / 100.0
    export_share = float(company.get("export_share_pct", 20)) / 100.0
    pass_through = 0.65  # B2B orta vadeli çeyreklik geçişkenlik

    fx_pct = float(macro_q["fx_qoq_pct"])
    sec_key = company.get("sector_key", "kimya")
    ppi_pct = float(macro_q.get(f"ufe_{sec_key}_qoq_pct", macro_q["yi_ufe_qoq_pct"]))

    # TMS 29 şirketlerinde çifte enflasyon sayımı koruması (sadece reel kur sapması yansır)
    eff_fx = (fx_pct - ppi_pct) / 100.0 if is_tms29 else fx_pct / 100.0
    eff_ppi = 0.0 if is_tms29 else ppi_pct / 100.0

    blended_pass = export_share * 1.0 + (1.0 - export_share) * pass_through
    price_mult = 1.0 + eff_fx * blended_pass + eff_ppi * 0.45
    cogs_mult = 1.0 + import_share * eff_fx + (1.0 - import_share) * eff_ppi
    opex_mult = 1.0 + eff_ppi * 0.85

    rev_pred = max(rev_prev * price_mult, 1.0)
    cogs_pred = max(cogs_prev * cogs_mult, 0.0)
    opex_pred = max(opex_prev * opex_mult, 0.0)

    gp_pred = rev_pred - cogs_pred
    ebitda_pred = gp_pred - opex_pred + da_addback_prev

    gm_pred_pct = (gp_pred / rev_pred) * 100.0
    ebitda_pred_pct = (ebitda_pred / rev_pred) * 100.0
    return round(gm_pred_pct, 2), round(ebitda_pred_pct, 2)


def run_bist_backtest() -> dict:
    bench = json.loads(BENCHMARK_JSON.read_text(encoding="utf-8"))
    df_macro = pd.read_csv(MASTER_CSV)
    macro_q_map = _aggregate_macro_quarterly(df_macro)

    results = []
    for comp in bench["companies"]:
        quarters = comp["quarters"]
        enriched_q = []
        gm_abs_errs = []
        eb_abs_errs = []
        eb_sq_errs = []
        dir_hits = 0
        dir_total = 0

        for idx, q in enumerate(quarters):
            rev = float(q["revenue_mn"])
            gm_pct = float(q["gross_margin_pct"])
            ebitda = float(q["ebitda_mn"])
            ebitda_margin_pct = round((ebitda / rev) * 100.0, 2) if rev > 0 else 0.0
            cogs = round(rev * (1.0 - gm_pct / 100.0), 2)
            da_addback = round(max(ebitda - (rev - cogs), 0.0), 2)
            opex = round(max((rev - cogs) - ebitda, 0.0), 2)
            rec = round((rev / 90.0) * float(q["dso_days"]), 2)
            inv = round((cogs / 90.0) * float(q["dio_days"]), 2)
            pay = round((cogs / 90.0) * float(q["dpo_days"]), 2)

            row_out = {
                "period": q["period"],
                "date": q["date"],
                "revenue_mn": rev,
                "cogs_mn": cogs,
                "opex_mn": opex,
                "da_addback_mn": da_addback,
                "ebitda_mn": ebitda,
                "gross_margin_pct": gm_pct,
                "ebitda_margin_pct": ebitda_margin_pct,
                "dso_days": float(q["dso_days"]),
                "dio_days": float(q["dio_days"]),
                "dpo_days": float(q["dpo_days"]),
                "receivables_mn": rec,
                "inventory_mn": inv,
                "payables_mn": pay,
            }

            if idx > 0 and q["period"] in macro_q_map:
                prev_q = quarters[idx - 1]
                prev_eb_pct = (float(prev_q["ebitda_mn"]) / float(prev_q["revenue_mn"])) * 100.0
                gm_pred, eb_pred = _predict_next_quarter_margins(prev_q, macro_q_map[q["period"]], comp)
                gm_err = abs(gm_pred - gm_pct)
                eb_err = abs(eb_pred - ebitda_margin_pct)
                gm_abs_errs.append(gm_err)
                eb_abs_errs.append(eb_err)
                eb_sq_errs.append(eb_err ** 2)

                actual_delta = ebitda_margin_pct - prev_eb_pct
                pred_delta = eb_pred - prev_eb_pct
                if abs(actual_delta) > 0.05:
                    dir_total += 1
                    if (actual_delta >= 0 and pred_delta >= 0) or (actual_delta < 0 and pred_delta < 0):
                        dir_hits += 1

                row_out["pred_gross_margin_pct"] = gm_pred
                row_out["pred_ebitda_margin_pct"] = eb_pred
                row_out["macro_fx_qoq_pct"] = macro_q_map[q["period"]]["fx_qoq_pct"]
                row_out["macro_rate_pct"] = macro_q_map[q["period"]]["commercial_loan_rate"]

            enriched_q.append(row_out)

        # Tek seferlik (one-off) FAVÖK marjı sıçramalarını Median + MAD ile tespit et
        eb_margins_all = [r["ebitda_margin_pct"] for r in enriched_q]
        sorted_eb = sorted(eb_margins_all)
        mid_i = len(sorted_eb) // 2
        med_eb = sorted_eb[mid_i] if len(sorted_eb) % 2 else (sorted_eb[mid_i - 1] + sorted_eb[mid_i]) / 2.0
        abs_devs = sorted(abs(v - med_eb) for v in eb_margins_all)
        mad_eb = abs_devs[mid_i] if len(abs_devs) % 2 else (abs_devs[mid_i - 1] + abs_devs[mid_i]) / 2.0
        robust_thresh = max(3.0 * 1.4826 * mad_eb, 5.0)
        one_off_periods = [
            r["period"] for r in enriched_q if abs(r["ebitda_margin_pct"] - med_eb) > robust_thresh
        ]
        one_off_set = set(one_off_periods)

        clean_eb_abs_errs = []
        clean_eb_sq_errs = []
        for idx_q in range(1, len(enriched_q)):
            cur_r = enriched_q[idx_q]
            prev_r = enriched_q[idx_q - 1]
            if "pred_ebitda_margin_pct" not in cur_r:
                continue
            if cur_r["period"] in one_off_set or prev_r["period"] in one_off_set:
                cur_r["is_one_off_transition"] = True
                continue
            err_c = abs(cur_r["pred_ebitda_margin_pct"] - cur_r["ebitda_margin_pct"])
            clean_eb_abs_errs.append(err_c)
            clean_eb_sq_errs.append(err_c ** 2)

        n_eval = max(len(eb_abs_errs), 1)
        gm_mae = round(sum(gm_abs_errs) / n_eval, 2)
        eb_mae = round(sum(eb_abs_errs) / n_eval, 2)
        eb_rmse = round(math.sqrt(sum(eb_sq_errs) / n_eval), 2)
        dir_acc = round((dir_hits / dir_total) * 100.0, 1) if dir_total > 0 else 0.0
        n_clean = len(clean_eb_abs_errs)
        eb_mae_clean = round(sum(clean_eb_abs_errs) / n_clean, 2) if n_clean > 0 else eb_mae
        eb_rmse_clean = round(math.sqrt(sum(clean_eb_sq_errs) / n_clean), 2) if n_clean > 0 else eb_rmse

        results.append({
            "ticker": comp["ticker"],
            "name": comp["name"],
            "index_group": comp.get("index_group", "bist100"),
            "sector_key": comp["sector_key"],
            "sector_label": comp["sector_label"],
            "accounting_basis": comp["accounting_basis"],
            "tms29_note": comp["tms29_note"],
            "import_share_pct": comp["import_share_pct"],
            "export_share_pct": comp["export_share_pct"],
            "credit_share_pct": comp["credit_share_pct"],
            "corp_tax_rate_pct": comp["corp_tax_rate_pct"],
            "sources": comp["sources"],
            "quarter_count": len(enriched_q),
            "backtest_metrics": {
                "evaluated_quarters": len(eb_abs_errs),
                "gross_margin_mae_pp": gm_mae,
                "ebitda_margin_mae_pp": eb_mae,
                "ebitda_margin_rmse_pp": eb_rmse,
                "directional_accuracy_pct": dir_acc,
                "one_off_quarters": one_off_periods,
                "one_off_quarters_detected": len(one_off_periods),
                "ebitda_margin_mae_clean_pp": eb_mae_clean,
                "ebitda_margin_rmse_clean_pp": eb_rmse_clean,
            },
            "quarters": enriched_q,
        })

    payload = {
        "schema_version": bench["schema_version"],
        "generated_date": bench["generated_date"],
        "note": bench["note"],
        "companies": results,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


if __name__ == "__main__":
    res = run_bist_backtest()
    print("=== MakroView | Faz 2 BIST Çeyreklik Backtest Tamamlandı ===")
    for c in res["companies"]:
        m = c["backtest_metrics"]
        print(
            f"  {c['ticker']:5s} ({c['sector_label']:20s} | {c['accounting_basis']:9s}): "
            f"{c['quarter_count']} çeyrek | Brüt Marj MAE={m['gross_margin_mae_pp']:.2f}p | "
            f"FAVÖK MAE={m['ebitda_margin_mae_pp']:.2f}p | RMSE={m['ebitda_margin_rmse_pp']:.2f}p | "
            f"Yön={m['directional_accuracy_pct']:.1f}%"
        )
