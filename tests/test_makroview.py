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


def test_python_js_formula_parity() -> None:
    """Python (step2_econometric_engine.py) vs. JS (02_financial_engine.js) formül paritesi."""
    import json
    import shutil
    import subprocess

    jsc_bin = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc"
    js_runner = jsc_bin if Path(jsc_bin).exists() else shutil.which("node")
    assert js_runner is not None, "Parite testi için jsc veya node bulunamadı"

    df = pd.read_csv(ROOT / "data" / "processed" / "b2b_kimya_master_48m.csv", parse_dates=["date"])
    stress_json = json.loads((ROOT / "data" / "processed" / "econometric_stress_results.json").read_text(encoding="utf-8"))
    models = stress_json["econometric_models"]
    _, py_rows = s2.simulate_stress_scenarios(
        df, models["gross_margin_model"], models["dso_model"], models["sales_volume_model"]
    )
    py_by_id = {r["scenario_id"]: r for r in py_rows}

    eval_script = r"""
const isNode = typeof process !== 'undefined' && process.versions && process.versions.node;
const html = isNode
  ? require('fs').readFileSync('dashboard/index.html', 'utf8')
  : read('dashboard/index.html');
const matches = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
const mainJs = matches.reduce((a, b) => (b[1].length > a[1].length ? b : a))[1];
const _els = {};
function mk(id, val) {
  return {
    id, value: val ?? '0', checked: false, textContent: '', innerHTML: '',
    style: { display: '' }, className: '',
    classList: { _s: new Set(), add(c){this._s.add(c);}, remove(c){this._s.delete(c);}, toggle(c,f){if(f===undefined){if(this._s.has(c))this._s.delete(c);else this._s.add(c);}else if(f)this._s.add(c);else this._s.delete(c);}, contains(c){return this._s.has(c);} },
    addEventListener(){}, setAttribute(){}, getAttribute(){return '';},
    querySelectorAll(){return [];}, querySelector(){return mk('');},
    appendChild(){}, focus(){}, select(){}, scrollIntoView(){},
  };
}
const _store = {};
const _globals = {
  document: {
    documentElement: mk('html'),
    getElementById(id){ if(!_els[id]) _els[id]=mk(id); return _els[id]; },
    querySelectorAll(){return [];}, querySelector(s){return mk(s);},
    createElement(t){return mk(t);}, body: mk('body'), addEventListener(){},
  },
  localStorage: { getItem(k){return _store[k]??null;}, setItem(k,v){_store[k]=String(v);}, removeItem(k){delete _store[k];} },
  window: { addEventListener(){}, print(){}, scrollTo(){}, location: { href: 'http://localhost/' } },
  navigator: { clipboard: { writeText(){return Promise.resolve();} } },
  URL: { createObjectURL(){return 'blob:t';}, revokeObjectURL(){} },
  Blob: function(){}, alert(){}, confirm(){return true;}, prompt(){return '';},
};
for (const [k, v] of Object.entries(_globals)) {
  Object.defineProperty(globalThis, k, { value: v, writable: true, configurable: true });
}
const out = (0, eval)('(function(){\n' + mainJs + '\n' + `
  document.getElementById('selIndustryProfile').value = 'kimya';
  onIndustryProfileChange();
  // Python step2 eslesmesi: exportShare=0, fxHedge=0, fixedDebtInt=0, importShare=72, creditShare=55, nwcMonths=3, openFx=5
  document.getElementById('slImportShare').value = '72';
  document.getElementById('slExportShare').value = '0';
  document.getElementById('slCreditShare').value = '55';
  document.getElementById('slNwcMonths').value = '3';
  document.getElementById('slOpenFx').value = '5';
  document.getElementById('slFxHedge').value = '0';
  document.getElementById('slFixedDebtInt').value = '0';
  document.getElementById('slDa').value = String(__PY_BASE_DA__);
  setAccountingBasis('nominal');

  const specs = [
    ['baseline', 0, 0, 0],
    ['scenario_a_fx_shock', 20, 0, 5.5],
    ['scenario_b_rate_tightening', 0, 10, 0],
    ['scenario_c_combined_stress', 20, 10, 6.5],
  ];
  const parity = {};
  for (const [id, fx, rate, ppi] of specs) {
    const s = computeScenario(fx, rate, ppi, 55, 0, 0);
    parity[id] = s;
  }

  // JS-ekstralar: Dogal ihracat hedge, FX forward hedge, TMS 29
  document.getElementById('slExportShare').value = '40';
  const withExport = computeScenario(20, 0, 5.5, 55, 0, 0);
  document.getElementById('slExportShare').value = '0';
  document.getElementById('slFxHedge').value = '50';
  const withHedge = computeScenario(20, 0, 5.5, 55, 0, 0);
  document.getElementById('slFxHedge').value = '0';
  setAccountingBasis('tms29_vuk');
  const withTms29 = computeScenario(20, 0, 5.5, 55, 0, 0);

  return JSON.stringify({ parity, withExport, withHedge, withTms29 });
` + '\n})()');
if (isNode) console.log(out); else print(out);
"""

    tmp_js = ROOT / "tests" / "_tmp_parity.js"
    try:
        tmp_js.write_text(eval_script.replace("__PY_BASE_DA__", str(py_by_id["baseline"]["monthly_da_mn_try"])), encoding="utf-8")
        proc = subprocess.run([js_runner, str(tmp_js)], cwd=str(ROOT), capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(
                f"Node parity runner exited with status {proc.returncode}\n"
                f"stdout:\n{proc.stdout}\n"
                f"stderr:\n{proc.stderr}"
            )
        payload = json.loads(proc.stdout.strip().splitlines()[-1])
    finally:
        if tmp_js.exists():
            tmp_js.unlink()

    js_parity = payload["parity"]
    metric_pairs = [
        ("monthly_revenue_mn_try", "rev"),
        ("monthly_cogs_mn_try", "cogs"),
        ("gross_margin_pct", "gmPct"),
        ("monthly_ebitda_mn_try", "ebitda"),
        ("monthly_ebit_mn_try", "ebit"),
        ("dso_days", "dso"),
        ("ccc_days", "ccc"),
        ("nwc_mn_try", "nwc"),
        ("monthly_financing_cost_mn_try", "finCost"),
        ("monthly_ebt_mn_try", "ebt"),
        ("monthly_ocf_mn_try", "ocf"),
        ("fx_balance_onetime_mn_try", "fxBalanceImpact"),
        ("quarterly_ebt_after_fx_mn_try", "quarterlyEbtAfterFx"),
    ]
    for sc_id, py_row in py_by_id.items():
        js_row = js_parity[sc_id]
        # Baz ve Senaryo B'de TUFE=0 (yalnizca 2-ondalik JSON yuvarlama payi %0.2); A ve C'de JS 0.75*UFE proxy'si (%0.5)
        rel_tol = 0.002 if sc_id in ("baseline", "scenario_b_rate_tightening") else 0.005
        abs_tol = 0.12 if sc_id in ("baseline", "scenario_b_rate_tightening") else 0.35
        for py_k, js_k in metric_pairs:
            py_val = float(py_row[py_k])
            js_val = float(js_row[js_k])
            tol = max(abs_tol, abs(py_val) * rel_tol)
            diff = abs(py_val - js_val)
            assert diff <= tol, f"Parite sapması [{sc_id}.{py_k}]: Py={py_val} vs JS={js_val:.2f} (fark={diff:.3f} > {tol:.3f})"

    # JS uzantıları doğrulaması
    base_fx = js_parity["scenario_a_fx_shock"]
    assert payload["withExport"]["gmPct"] > base_fx["gmPct"], "İhracat doğal hedge brüt marjı korumalı"
    assert abs(payload["withHedge"]["fxBalanceImpact"] - base_fx["fxBalanceImpact"] * 0.5) < 0.05, "%50 FX hedge bilanço kur farkını yarılamalı"
    assert payload["withHedge"]["hedgeCarryCost"] > 0, "FX hedge taşıma maliyeti pozitif olmalı"
    assert payload["withTms29"]["effPpiPct"] == 0 and abs(payload["withTms29"]["effFxPct"] - 14.5) < 1e-6, "TMS 29 reel kur şoku 20-5.5=14.5 olmalı"

    print("PASS [Py-4]: Python vs. JS formül paritesi (4 senaryo x 13 metrik + ihracat/FX hedge/TMS 29) doğrulandı.")


def test_step2b_bist_quarterly_backtest() -> None:
    """Faz 2: BIST 30 reel sektör (22 şirket) + BIST 100 referansları (AKSA, ULKER) walk-forward backtest sözleşmesi."""
    import step2b_bist_backtest as s2b

    payload = s2b.run_bist_backtest()
    out_path = ROOT / "data" / "processed" / "bist_backtest_results.json"
    assert out_path.exists(), "bist_backtest_results.json üretilmedi"
    assert isinstance(payload, dict), "run_bist_backtest dict dönmeli"
    companies = payload.get("companies", [])
    tickers = {c["ticker"] for c in companies}
    bist30_expected = {
        "TUPRS", "FROTO", "TOASO", "EREGL", "KRDMD", "SISE", "PETKM", "SASA",
        "ASELS", "ASTOR", "ENKAI", "GUBRF", "AEFES", "BIMAS", "MGROS", "THYAO",
        "PGSUS", "TAVHL", "TCELL", "TTKOM", "TRALT", "TRMET",
    }
    missing_b30 = bist30_expected - tickers
    assert not missing_b30, f"Eksik BIST 30 reel sektör şirketleri: {sorted(missing_b30)}"
    assert {"AKSA", "ULKER"}.issubset(tickers), f"BIST 100 referans şirketleri eksik: {tickers}"
    assert len(companies) >= 24, f"En az 24 BIST şirketi bekleniyordu, bulunan: {len(companies)}"
    for comp in companies:
        assert comp.get("index_group") in ("bist30", "bist100"), f"{comp['ticker']} index_group geçersiz"
        m = comp["backtest_metrics"]
        assert m["evaluated_quarters"] >= 4, f"{comp['ticker']} yetersiz çeyrek geçişi: {m['evaluated_quarters']}"
        for k in ("gross_margin_mae_pp", "ebitda_margin_mae_pp", "ebitda_margin_rmse_pp", "directional_accuracy_pct"):
            assert np.isfinite(m[k]), f"{comp['ticker']} {k} sonlu değil"
    print(f"PASS [Py-5]: step2b BIST 30 reel sektör (22) + BIST 100 (2) walk-forward backtest doğrulandı ({len(companies)} şirket).")


if __name__ == "__main__":
    test_step1_nace_config()
    test_step2_sector_map_and_edge_cases()
    test_step4_bundle_integrity()
    test_python_js_formula_parity()
    test_step2b_bist_quarterly_backtest()
    print("ALL PYTHON QUALITY GATES PASSED.")
