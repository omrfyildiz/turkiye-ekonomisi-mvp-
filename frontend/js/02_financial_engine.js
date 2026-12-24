function getCfoParams() {
  const prof = getActiveProfile();
  const importShare = Number(document.getElementById('slImportShare')?.value ?? prof.importShare) / 100.0;
  const creditShare = Number(document.getElementById('slCreditShare')?.value ?? prof.creditShare) / 100.0;
  const nwcMonths = Math.max(Number(document.getElementById('slNwcMonths')?.value ?? 3), 1);
  const openFxUsd = Number(document.getElementById('slOpenFx')?.value ?? 5.0);
  const daMonthly = Number(document.getElementById('slDa')?.value ?? ACTIVE_DEFAULT_DA);
  const fixedDebtInt = Number(document.getElementById('slFixedDebtInt')?.value ?? 0.0);
  const exportShare = Number(document.getElementById('slExportShare')?.value ?? prof.exportShare) / 100.0;
  const fxHedgeRatio = Number(document.getElementById('slFxHedge')?.value ?? 0) / 100.0;
  const corpTaxRaw = Number(document.getElementById('slCorpTaxRate')?.value ?? (prof.corpTaxRate ?? 24));
  const corpTaxRate = Math.min(Math.max(Number.isFinite(corpTaxRaw) ? corpTaxRaw : 24, 0), 50) / 100.0;
  const fgkEnabled = Boolean(document.getElementById('chkFgkEnabled')?.checked);
  return { importShare, creditShare, nwcMonths, openFxUsd, daMonthly, fixedDebtInt, exportShare, fxHedgeRatio, corpTaxRate, fgkEnabled };
}

function computeScenario(fxPct, ratePp, ppiPct, passPct, dsoCutDays, churnPct=0, commodityPct=0) {
  const b = DATA.base_params;
  const cfo = getCfoParams();
  const isTms29 = ACCOUNTING_BASIS === 'tms29_vuk';
  // TMS 29 / VUK modunda yerel enflasyon cift sayilmaz; kur soku reel kur sapmasi (Kur - YI-UFE) olarak uygulanir
  const effPpiPct = isTms29 ? 0.0 : ppiPct;
  const effCpiPct = effPpiPct * 0.75;
  const effFxPct = isTms29 ? (fxPct - ppiPct) : fxPct;
  const safeCommodityPct = Number.isFinite(Number(commodityPct)) ? Number(commodityPct) : 0.0;

  const safeBaseVol = Math.max(Number(b.base_vol) || 1.0, 1e-6);
  const safeBaseRev = Math.max(Number(b.base_rev) || 0.01, 0.01);
  const safeBaseCogs = Math.max(Number(b.base_cogs) || 0.0, 0.0);
  const safeBaseOpex = Math.max(Number(b.base_opex) || 0.0, 0.0);
  const safeBaseDaAddback = Math.max(Number(b.base_da_addback) || 0.0, 0.0);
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
  // Küresel emtia şoku göreli fiyat şokudur; TMS 29'da sıfırlanmaz, satış fiyatına kısmi yansır
  const commodityPass = cfo.exportShare * 0.50 + domesticRevShare * 0.35 * (passPct / 100.0);
  const unitCogsMult = Math.max(1.0 + cfo.importShare * (effFxPct / 100.0) + localShare * (effPpiPct / 100.0) + (safeCommodityPct / 100.0), 0.1);
  const unitPriceMult = Math.max(1.0 + effectiveFxPass * (effFxPct / 100.0) + domesticRevShare * 0.15 * (effPpiPct / 100.0) + commodityPass * (safeCommodityPct / 100.0), 0.1);

  const rev = Math.max(safeBaseRev * volRatio * unitPriceMult, 0.01);
  const cogs = safeBaseCogs * volRatio * unitCogsMult;
  const gp = rev - cogs;
  const gmPct = (gp / rev) * 100.0;
  const opex = safeBaseOpex * Math.max(1.0 + 0.65 * (effCpiPct / 100.0) + 0.35 * (effPpiPct / 100.0), 0.1);
  const ebitda = gp - opex + safeBaseDaAddback * volRatio;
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

  return {
    vol: simVol, rev, cogs, gp, gmPct, ebitda, da: cfo.daMonthly, ebit,
    dso, ccc, nwc, nwcFinCost, hedgeCarryCost, finCost, ebt, ocf,
    netOpenFxUsd, effectiveFxPassPct: effectiveFxPass * 100.0,
    effFxPct, effPpiPct, commodityPct: safeCommodityPct, isTms29,
    fxBalanceImpact, quarterlyEbtAfterFx, netAfterFx: quarterlyEbtAfterFx
  };
}

let BASE_SIM = computeScenario(0, 0, 0, 55, 0, 0);


// --- Tarayıcı İçi Saf JS OLS + Newey-West (HAC) + Kesin Student-t ---
function _logGammaJs(z) {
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
}

function _betacfJs(a, b, x) {
  const maxIter = 200, eps = 3e-12, fpmin = 1e-30;
  let qab = a + b, qap = a + 1, qam = a - 1;
  let c = 1, d = 1 - qab * x / qap;
  if (Math.abs(d) < fpmin) d = fpmin;
  d = 1 / d;
  let h = d;
  for (let m = 1; m <= maxIter; m++) {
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
  }
  return h;
}

function _regIncBetaJs(x, a, b) {
  if (x <= 0) return 0;
  if (x >= 1) return 1;
  const bt = Math.exp(_logGammaJs(a + b) - _logGammaJs(a) - _logGammaJs(b) + a * Math.log(x) + b * Math.log(1 - x));
  if (x < (a + 1) / (a + b + 2)) return bt * _betacfJs(a, b, x) / a;
  return 1 - bt * _betacfJs(b, a, 1 - x) / b;
}

function _twoSidedTPJs(tStat, df) {
  if (!isFinite(tStat) || df <= 0) return 1.0;
  const x = df / (df + tStat * tStat);
  return Math.min(1.0, Math.max(0.0, _regIncBetaJs(x, df / 2, 0.5)));
}

function _invertMatrixJs(M) {
  const n = M.length;
  const A = M.map((row, i) => [...row, ...Array.from({ length: n }, (_, j) => (i === j ? 1 : 0))]);
  for (let col = 0; col < n; col++) {
    let pivot = col;
    for (let r = col + 1; r < n; r++) {
      if (Math.abs(A[r][col]) > Math.abs(A[pivot][col])) pivot = r;
    }
    if (Math.abs(A[pivot][col]) < 1e-12) return null;
    [A[col], A[pivot]] = [A[pivot], A[col]];
    const div = A[col][col];
    for (let j = 0; j < 2 * n; j++) A[col][j] /= div;
    for (let r = 0; r < n; r++) {
      if (r === col) continue;
      const f = A[r][col];
      for (let j = 0; j < 2 * n; j++) A[r][j] -= f * A[col][j];
    }
  }
  return A.map(row => row.slice(n));
}

function fitBrowserOlsHac(yArr, XRows, featureNames, alpha = 0.10, maxlags = 3) {
  const n = yArr.length;
  const k = featureNames.length + 1;
  if (n <= k + 2) return null;
  const yMeanChk = yArr.reduce((s, v) => s + v, 0) / n;
  const yVarChk = yArr.reduce((s, v) => s + (v - yMeanChk) ** 2, 0) / n;
  if (!isFinite(yVarChk) || yVarChk < 1e-10) return null;
  for (let c = 0; c < featureNames.length; c++) {
    const colMean = XRows.reduce((s, r) => s + r[c], 0) / n;
    const colVar = XRows.reduce((s, r) => s + (r[c] - colMean) ** 2, 0) / n;
    if (!isFinite(colVar) || colVar < 1e-10) return null;
  }
  const X = XRows.map(r => [1, ...r]);

  // XtX ve Xty
  const XtX = Array.from({ length: k }, () => Array(k).fill(0));
  const Xty = Array(k).fill(0);
  for (let i = 0; i < n; i++) {
    for (let a = 0; a < k; a++) {
      Xty[a] += X[i][a] * yArr[i];
      for (let b = 0; b < k; b++) XtX[a][b] += X[i][a] * X[i][b];
    }
  }
  const XtXInv = _invertMatrixJs(XtX);
  if (!XtXInv) return null;

  const beta = Array(k).fill(0);
  for (let a = 0; a < k; a++) {
    for (let b = 0; b < k; b++) beta[a] += XtXInv[a][b] * Xty[b];
  }

  const yMean = yArr.reduce((s, v) => s + v, 0) / n;
  let ssRes = 0, ssTot = 0, dwNum = 0;
  const resid = Array(n).fill(0);
  for (let i = 0; i < n; i++) {
    let yHat = 0;
    for (let a = 0; a < k; a++) yHat += X[i][a] * beta[a];
    resid[i] = yArr[i] - yHat;
    ssRes += resid[i] * resid[i];
    ssTot += (yArr[i] - yMean) ** 2;
    if (i > 0) dwNum += (resid[i] - resid[i - 1]) ** 2;
  }
  const r2 = ssTot > 0 ? 1 - ssRes / ssTot : 0;
  const dw = ssRes > 0 ? dwNum / ssRes : 2.0;

  // Newey-West (HAC) Bartlett çekirdekli kovaryans matrisi
  const L = Math.min(maxlags, Math.max(1, Math.floor(n / 4)));
  const S = Array.from({ length: k }, () => Array(k).fill(0));
  for (let i = 0; i < n; i++) {
    const e2 = resid[i] * resid[i];
    for (let a = 0; a < k; a++) {
      for (let b = 0; b < k; b++) S[a][b] += e2 * X[i][a] * X[i][b];
    }
  }
  for (let lag = 1; lag <= L; lag++) {
    const w = 1 - lag / (L + 1);
    for (let i = lag; i < n; i++) {
      const ee = resid[i] * resid[i - lag];
      for (let a = 0; a < k; a++) {
        for (let b = 0; b < k; b++) {
          S[a][b] += w * ee * (X[i][a] * X[i - lag][b] + X[i - lag][a] * X[i][b]);
        }
      }
    }
  }
  const dofScale = n / Math.max(n - k, 1);
  // cov = dofScale * XtXInv * S * XtXInv
  const tmp = Array.from({ length: k }, () => Array(k).fill(0));
  for (let a = 0; a < k; a++) {
    for (let b = 0; b < k; b++) {
      for (let c = 0; c < k; c++) tmp[a][b] += XtXInv[a][c] * S[c][b];
    }
  }
  const cov = Array.from({ length: k }, () => Array(k).fill(0));
  for (let a = 0; a < k; a++) {
    for (let b = 0; b < k; b++) {
      for (let c = 0; c < k; c++) cov[a][b] += tmp[a][c] * XtXInv[c][b];
      cov[a][b] *= dofScale;
    }
  }

  const df = n - k;
  const coefficients = { intercept: Number(beta[0].toFixed(4)) };
  const significant_coefficients = { intercept: Number(beta[0].toFixed(4)) };
  const p_values = {};
  const filtered_out_features = [];
  const p0 = _twoSidedTPJs(beta[0] / Math.sqrt(Math.max(cov[0][0], 1e-18)), df);
  p_values.intercept = Number(p0.toFixed(4));

  featureNames.forEach((name, idx) => {
    const cVal = beta[idx + 1];
    const se = Math.sqrt(Math.max(cov[idx + 1][idx + 1], 1e-18));
    const pVal = _twoSidedTPJs(cVal / se, df);
    coefficients[name] = Number(cVal.toFixed(4));
    p_values[name] = Number(pVal.toFixed(4));
    if (pVal <= alpha) {
      significant_coefficients[name] = Number(cVal.toFixed(4));
    } else {
      significant_coefficients[name] = 0.0;
      filtered_out_features.push(name);
    }
  });

  return {
    n_obs: n,
    r_squared: Number(r2.toFixed(4)),
    r2: Number(r2.toFixed(4)),
    durbin_watson: Number(dw.toFixed(3)),
    hac_maxlags: L,
    coefficients,
    significant_coefficients,
    p_values,
    filtered_out_features,
  };
}

function reestimateCustomOls(rows) {
  if (!rows || !rows.length) return '';
  const byYm = new Map(rows.map(r => [r.date.slice(0, 7), r]));
  const matchedPairs = [];
  DATA.timeseries.forEach(tsRow => {
    const match = byYm.get(tsRow.date.slice(0, 7));
    if (match) matchedPairs.push({ ts: tsRow, erp: match });
  });

  const sec = resolveSectorSeries(getActiveProfile());
  const isTms = ACCOUNTING_BASIS === 'tms29_vuk';

  if (matchedPairs.length >= 12) {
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
    for (let i = 1; i < validDso.length; i++) {
      diffY.push(validDso[i].erp.dso - validDso[i - 1].erp.dso);
      diffX.push([
        validDso[i].ts.commercial_loan_rate_lag1 - validDso[i - 1].ts.commercial_loan_rate_lag1,
        validDso[i].ts.fx_basket_mom_pct - validDso[i - 1].ts.fx_basket_mom_pct,
      ]);
    }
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

    const warnings = [];
    const clampCoef = (val, lo, hi, label) => {
      if (!isFinite(val)) return 0;
      if (val < lo || val > hi) {
        warnings.push(`${label} ekonomik sınır [${lo}, ${hi}] dışındaydı (${val.toFixed(2)}), sınırlandı`);
        return Math.min(Math.max(val, lo), hi);
      }
      return val;
    };

    let diffConfirmed = false;
    if (diffRes && DATA.stress.econometric_models) {
      DATA.stress.econometric_models.dso_first_diff_check = diffRes;
      const dP = diffRes.p_values?.loan_rate_lag1_diff ?? 1.0;
      const dC = diffRes.coefficients?.loan_rate_lag1_diff ?? 0.0;
      diffConfirmed = dP <= 0.10 && dC > 0;
    }

    if (dsoRes) {
      let rateCoef = dsoRes.significant_coefficients.commercial_loan_rate_lag1 ?? 0;
      let tufeCoef = isTms ? 0 : (dsoRes.significant_coefficients.tufe_mom_pct ?? 0);
      let fxCoef = dsoRes.significant_coefficients.fx_basket_mom_pct ?? 0;
      const isSpurious = (dsoRes.durbin_watson < 1.0) && (dsoRes.r_squared > 0.70);
      if (isSpurious) {
        if (diffConfirmed && diffRes) {
          rateCoef = diffRes.coefficients.loan_rate_lag1_diff;
          warnings.push(`DSO seviye modelinde sahte regresyon riski (DW=${dsoRes.durbin_watson.toFixed(2)} < 1,0); 1. fark katsayısı (+${rateCoef.toFixed(2)}) kullanıldı`);
        } else {
          rateCoef = 0;
          tufeCoef = 0;
          fxCoef = 0;
          warnings.push(`DSO modelinde sahte regresyon riski (DW=${dsoRes.durbin_watson.toFixed(2)} < 1,0, 1. fark teyitsiz); DSO şok katsayıları güvenli 0'a çekildi`);
        }
      }
      DATA.base_params.dso_rate_coef = clampCoef(rateCoef, -0.5, 2.5, 'DSO/Faiz');
      DATA.base_params.dso_tufe_coef = clampCoef(tufeCoef, -2.0, 4.0, 'DSO/TÜFE');
      DATA.base_params.dso_fx_coef = clampCoef(fxCoef, -1.5, 3.0, 'DSO/Kur');
      if (!DATA.stress.econometric_models) DATA.stress.econometric_models = {};
      DATA.stress.econometric_models.dso_model = dsoRes;
    }
    if (volRes) {
      const rawVolCoef = volRes.significant_coefficients.commercial_loan_rate_lag1 ?? 0;
      const baseVol = Math.max(Number(DATA.base_params.base_vol) || 1000, 1);
      DATA.base_params.vol_rate_coef = clampCoef(rawVolCoef, -0.03 * baseVol, 0.01 * baseVol, 'Hacim/Faiz');
      if (DATA.stress.econometric_models) DATA.stress.econometric_models.sales_volume_model = volRes;
    }
    if (gmRes && DATA.stress.econometric_models) {
      DATA.stress.econometric_models.gross_margin_model = gmRes;
    }
    CUSTOM_OLS_STATUS = {
      mode: 'reestimated',
      n: matchedPairs.length,
      warnings,
      dwDso: dsoRes?.durbin_watson ?? null,
      diffConfirmed,
    };
    const warnSuffix = warnings.length ? ` · ⚠ ${warnings.length} ekonometrik koruma uygulandı` : '';
    return ` · Canlı Newey-West OLS (${matchedPairs.length} eşleşen ay${isTms ? ', TMS 29 enflasyon arındırmalı' : ''}) yenilendi${warnSuffix}`;
  } else {
    CUSTOM_OLS_STATUS = { mode: 'sector_default', n: matchedPairs.length, warnings: [] };
    return ` · Eşleşen ay (${matchedPairs.length} &lt; 12) az olduğu için sektör OLS katsayıları korundu`;
  }
}
