"""
MakroView — Otomatik Python Kalite Kapısı (Pipeline, Ekonometri, Uç Durumlar & Bundle)
Çalıştırma: python3 -W error tests/test_makroview.py
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import step1_data_pipeline as s1  # noqa: E402
import step2_econometric_engine as s2  # noqa: E402
import step4_dashboard_builder as s4  # noqa: E402


def test_step1_nace_config() -> None:
    assert hasattr(s1, "EVDS_SERIES_DAILY_OR_WEEKLY"), "EVDS_SERIES_DAILY_OR_WEEKLY eksik"
    assert hasattr(s1, "EVDS_SERIES_MONTHLY"), "EVDS_SERIES_MONTHLY eksik"
    assert hasattr(s1, "NACE_SECTOR_KEYS"), "NACE_SECTOR_KEYS eksik"
    all_series = {**s1.EVDS_SERIES_DAILY_OR_WEEKLY, **s1.EVDS_SERIES_MONTHLY}
    for key in ("usd_try", "eur_try", "commercial_loan_rate", "yi_ufe_index", "sue_total_index"):
        assert key in all_series, f"Temel EVDS serisi eksik: {key}"
    for sec in s1.NACE_SECTOR_KEYS:
        assert f"yi_ufe_{sec}_index" in s1.EVDS_SERIES_MONTHLY, f"Eksik NACE Yİ-ÜFE serisi: {sec}"
        assert f"sue_{sec}_index" in s1.EVDS_SERIES_MONTHLY, f"Eksik NACE SÜE serisi: {sec}"
    print("PASS [Py-1]: step1 EVDS seri sözleşmesi ve NACE alt endeksleri doğrulandı.")


def test_step2_sector_map_and_edge_cases() -> None:
    df = pd.read_csv(ROOT / "data" / "processed" / "b2b_kimya_master_48m.csv", parse_dates=["date"])
    assert "general" in s2.SECTOR_SERIES_MAP and "kimya" in s2.SECTOR_SERIES_MAP

    gm_m = {"significant_coefficients": {"yi_ufe_chem_mom_pct": -0.35, "fx_basket_mom_pct": -0.20, "tufe_mom_pct": 0.15}}
    dso_m = {"significant_coefficients": {"commercial_loan_rate_lag1": 0.25, "tufe_mom_pct": 0.50, "fx_basket_mom_pct": 0.20}}
    vol_m = {"significant_coefficients": {"commercial_loan_rate_lag1": -4.0}}

    for label, gm_val, dso_val in [("GM=0%, DSO=240", 0.0, 240.0), ("GM=-12%, DSO=300", -12.0, 300.0)]:
        df_edge = df.copy()
        df_edge["gross_margin_pct"] = gm_val
        df_edge["cogs_try"] = df_edge["revenue_try"] * (1.0 - gm_val / 100.0)
        df_edge["gross_profit_try"] = df_edge["revenue_try"] - df_edge["cogs_try"]
        df_edge["dso_days"] = dso_val
        df_edge["receivables_try"] = (df_edge["revenue_try"] / 30.0) * dso_val

        _, sim_list = s2.simulate_stress_scenarios(df_edge, gm_m, dso_m, vol_m)
        assert len(sim_list) >= 3
        for sc in sim_list:
            for k, v in sc.items():
                if isinstance(v, (int, float)):
                    assert np.isfinite(v), f"{label} içinde sonlu olmayan değer: {k}={v}"
        severe = sim_list[-1]
        assert severe["dso_days"] > 180.0, f"{label}: DSO 180'de kırpılmamalı ({severe['dso_days']})"
        assert severe["gross_margin_pct"] < 0.0, f"{label}: Negatif brüt marj korunmalı ({severe['gross_margin_pct']})"

    print("PASS [Py-2]: step2 sektör haritası ve GM<=0 / DSO>180 uç durumları doğrulandı.")


def test_step4_bundle_integrity() -> None:
    out_path = s4.build_dashboard()
    html = out_path.read_text(encoding="utf-8")
    assert len(html) > 100_000, f"Dashboard çıktısı beklenenden küçük: {len(html)} bayt"

    leftover = re.findall(r"__(?:MAKROVIEW|BASE_DA)_[A-Z_]+__", html)
    assert not leftover, f"Doldurulmamış yer tutucu bulundu: {leftover}"

    lines = html.splitlines()
    code_only = "\n".join(l for l in lines if not l.lstrip().startswith("const DATA = "))
    stray = re.findall(r"\{\{|\}\}", code_only)
    assert not stray, f"Kod içinde artık çift süslü parantez bulundu: {stray[:5]}"

    non_script = re.sub(r"<script\b[^>]*>.*?</script>", "", html, flags=re.S)
    ids = re.findall(r'\bid="([^"]+)"', non_script)
    dups = {k: v for k, v in Counter(ids).items() if v > 1}
    assert not dups, f"Yinelenen HTML id bulundu: {dups}"

    print(f"PASS [Py-3]: step4 modüler bundle doğrulandı ({len(html):,} bayt, stray=0, dup_ids=0).")


if __name__ == "__main__":
    test_step1_nace_config()
    test_step2_sector_map_and_edge_cases()
    test_step4_bundle_integrity()
    print("ALL PYTHON QUALITY GATES PASSED.")
