/**
 * MakroView — Otomatik Frontend Finansal Motor & UI Smoke Testi
 * Çalıştırma:
 *   Node.js : node tests/test_frontend_js.js
 *   macOS   : /System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc tests/test_frontend_js.js
 */

(function runMakroViewFrontendTests() {
  const isNode = typeof process !== 'undefined' && process.versions && process.versions.node;
  const log = isNode ? (...a) => console.log(...a) : (...a) => print(a.join(' '));

  let html = '';
  if (isNode) {
    const fs = require('fs');
    const path = require('path');
    html = fs.readFileSync(path.resolve(__dirname, '..', 'dashboard', 'index.html'), 'utf8');
  } else if (typeof read === 'function') {
    html = read('dashboard/index.html');
  } else {
    throw new Error('Desteklenmeyen JS çalışma zamanı (Node.js veya jsc gerekli).');
  }

  const scriptMatches = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
  if (!scriptMatches.length) throw new Error('dashboard/index.html içinde inline <script> bulunamadı.');
  const mainJs = scriptMatches.reduce((a, b) => (b[1].length > a[1].length ? b : a))[1];

  const elDefaults = {};
  for (const m of html.matchAll(/<(input|select)[^>]*\bid="([^"]+)"[^>]*>/g)) {
    const eid = m[2];
    const vm = m[0].match(/\bvalue="([^"]*)"/);
    elDefaults[eid] = vm ? vm[1] : (eid === 'selIndustryProfile' ? 'kimya' : '');
  }

  const _els = {};
  function makeEl(id) {
    return {
      id,
      value: elDefaults[id] !== undefined ? elDefaults[id] : '0',
      checked: false,
      textContent: '',
      innerHTML: '',
      style: { display: '' },
      className: '',
      classList: {
        _set: new Set(),
        add(c) { this._set.add(c); },
        remove(c) { this._set.delete(c); },
        toggle(c, f) {
          if (f === undefined) {
            if (this._set.has(c)) this._set.delete(c);
            else this._set.add(c);
          } else if (f) this._set.add(c);
          else this._set.delete(c);
        },
        contains(c) { return this._set.has(c); }
      },
      _attrs: {},
      addEventListener() {},
      setAttribute(k, v) { this._attrs[k] = String(v); },
      getAttribute(k) { return this._attrs[k] ?? ''; },
      querySelectorAll() { return []; },
      querySelector() { return makeEl(''); },
      appendChild() {},
      click() {},
      focus() {},
      select() {},
      scrollIntoView() {},
    };
  }

  const _store = {};
  const sandboxGlobals = {
    document: {
      documentElement: makeEl('html'),
      getElementById(id) {
        if (!_els[id]) _els[id] = makeEl(id);
        return _els[id];
      },
      querySelectorAll() { return []; },
      querySelector(sel) { return makeEl(sel); },
      createElement(tag) { return makeEl(tag); },
      body: makeEl('body'),
      addEventListener() {},
    },
    localStorage: {
      getItem(k) { return _store[k] ?? null; },
      setItem(k, v) { _store[k] = String(v); },
      removeItem(k) { delete _store[k]; },
    },
    window: { addEventListener() {}, print() {}, scrollTo() {}, location: { href: 'http://localhost/' } },
    navigator: { clipboard: { writeText() { return Promise.resolve(); } } },
    URL: { createObjectURL() { return 'blob:test'; }, revokeObjectURL() {} },
    Blob: function () {},
    alert: (m) => log('ALERT:', m),
    confirm: () => true,
    prompt: () => 'Test Senaryo',
  };

  for (const [k, v] of Object.entries(sandboxGlobals)) {
    Object.defineProperty(globalThis, k, { value: v, writable: true, configurable: true });
  }

  const testHarness = `
    function assert(cond, msg) {
      if (!cond) throw new Error('ASSERT FAILED: ' + msg);
    }
    function selectProfile(key) {
      document.getElementById('selIndustryProfile').value = key;
      onIndustryProfileChange();
    }

    // 1. Default state
    assert(isDefaultCfoParams() === true, 'Açılışta isDefaultCfoParams() true olmalı');
    assert(ACTIVE_INDUSTRY_KEY === 'kimya', 'Varsayılan sektör kimya olmalı');
    assert(ACCOUNTING_BASIS === 'nominal', 'Varsayılan muhasebe bazı nominal olmalı');

    // 2. All 7 industry profiles
    const profiles = Object.keys(INDUSTRY_PROFILES);
    assert(profiles.length === 7, '7 sektör profili bekleniyordu, bulunan: ' + profiles.length);
    for (const key of profiles) {
      selectProfile(key);
      assert(ACTIVE_INDUSTRY_KEY === key, 'Aktif profil uyuşmazlığı: ' + key);
      const sim = computeScenario(20, 5, 12, 55, 10, 5);
      for (const k of ['rev', 'gmPct', 'ebitda', 'ebit', 'dso', 'nwc', 'finCost', 'ocf', 'quarterlyEbtAfterFx']) {
        assert(isFinite(sim[k]), key + ' profilinde sonlu olmayan metrik: ' + k);
      }
      assert(CUSTOMER_SEGMENTS.length >= 3 && PRODUCT_SEGMENTS.length >= 3, key + ' segmentleri eksik');
    }
    selectProfile('kimya');

    // 3. TMS 29 / VUK double-counting prevention & PDF report
    setAccountingBasis('nominal');
    const simNom = computeScenario(25, 5, 15, 55, 0, 0);
    setAccountingBasis('tms29_vuk');
    const simTms = computeScenario(25, 5, 15, 55, 0, 0);
    assert(simTms.isTms29 === true, 'isTms29 true olmalı');
    assert(simTms.effPpiPct === 0, 'TMS 29 effPpiPct=0 olmalı');
    assert(Math.abs(simTms.effFxPct - 10) < 1e-6, 'TMS 29 reel kur şoku 10 olmalı');
    assert(simTms.gmPct > simNom.gmPct, 'TMS 29 GM, nominal GM üzerinde olmalı');
    const reportHtml = buildBoardReportHtml();
    assert(reportHtml.includes('TMS 29 / VUK'), 'PDF raporu TMS 29 etiketi içermeli');
    assert(reportHtml.includes(getActiveProfile().name), 'PDF raporu sektör adını içermeli');

    // 4. Scenario snapshot save & restore
    selectProfile('otomotiv');
    setAccountingBasis('tms29_vuk');
    const snap = buildScenarioSnapshot('Oto TMS29', { fx: 20, rate: 5, ppi: 10, pass: 60, dsoCut: 5, churn: 2 });
    SAVED_SCENARIOS.push(snap);
    renderSavedScenarios();
    selectProfile('kimya');
    setAccountingBasis('nominal');
    loadSavedScenario(snap.id);
    assert(ACTIVE_INDUSTRY_KEY === 'otomotiv' && ACCOUNTING_BASIS === 'tms29_vuk', 'Senaryo geri yükleme sektör/bazı korumalı');

    // 5. Browser OLS re-estimation under TMS 29
    const erpRows = DATA.timeseries.slice(-24).map((ts, i) => ({
      date: ts.date,
      rev: 120e6 + i * 2e6,
      cogs: 92e6 + i * 1.5e6,
      opex: 12e6,
      vol: 2100 + i * 10,
      rec: ((120e6 + i * 2e6) / 30) * (85 + (i % 5) * 3),
      inv: (92e6 / 30) * 45,
      pay: (92e6 / 30) * 50,
      gmPct: 23.3 - (i % 4) * 0.6,
      ebitdaPct: 13.3,
      dso: 85 + (i % 5) * 3,
      dio: 45,
      dpo: 50,
    }));
    setAccountingBasis('tms29_vuk');
    applyParsedErpRows(erpRows, 'test_tms29.xlsx', 'Veri');
    assert(CUSTOM_OLS_STATUS.mode === 'reestimated' && CUSTOM_OLS_STATUS.n === 24, 'OLS yeniden tahmin başarısız');
    assert(DATA.base_params.dso_tufe_coef === 0, 'TMS 29 OLS dso_tufe_coef=0 olmalı');

    // 6. Extreme edge cases (GM <= 0%, DSO > 180) + Sales Deal Desk + Segments
    setAccountingBasis('nominal');
    for (const tc of [
      { name: 'GM=0%, DSO=210', gm: 0, dso: 210 },
      { name: 'GM=-12%, DSO=300', gm: -12, dso: 300 },
    ]) {
      DATA.base_params.base_gm_pct = tc.gm;
      DATA.base_params.base_dso = tc.dso;
      DATA.base_params.base_cogs = DATA.base_params.base_rev * (1 - tc.gm / 100);
      const sim = computeScenario(30, 8, 15, 50, 0, 5);
      for (const k of ['rev', 'gmPct', 'ebitda', 'ebit', 'dso', 'nwc', 'finCost', 'ebt', 'ocf', 'quarterlyEbtAfterFx']) {
        assert(isFinite(sim[k]), tc.name + ' sonlu olmayan değer: ' + k);
      }
      assert(sim.dso > 180, tc.name + ' DSO 180 sınırında kırpılmamalı');
      assert(sim.gmPct < 0, tc.name + ' stres altında negatif marj korunmalı');
      for (const mode of ['customer', 'product', 'commission']) switchSegmentView(mode);
      setDealCurrency('USD');
      setDealCurrency('TRY');
      recalcDeal();
    }

    // 7. Dynamic CFO & Sales Decision Engine (active scenario, sector-agnostic, bottleneck-ranked)
    selectProfile('otomotiv');
    document.getElementById('slFx').value = 20;
    document.getElementById('slRate').value = 10;
    document.getElementById('slPpi').value = 6.5;
    document.getElementById('slCreditLimit').value = 100;
    recalculate();
    const summaryHtml = document.getElementById('agentSummaryBox').innerHTML;
    const planHtml = document.getElementById('actionPlanBody').innerHTML;
    assert(!summaryHtml.toLowerCase().includes('kimyasal') && !planHtml.toLowerCase().includes('kimyasal'), 'Dinamik CFO çıktısında kimyasal sabit metni kalmamalı');
    assert(summaryHtml.includes('Otomotiv') && summaryHtml.includes('+20%'), 'Dinamik CFO özeti aktif sektör ve senaryoyu yansıtmalı');
    assert(planHtml.includes('kredi limiti') && planHtml.includes('P1'), 'Kredi limiti aşımında P1 kredi limiti aksiyonu üretilmeli');

    // Doğal ihracat hedge'i yüksek ve açık FX = 0 iken FX forward hedge atlanmalı
    document.getElementById('slImportShare').value = 20;
    document.getElementById('slExportShare').value = 85;
    document.getElementById('slOpenFx').value = 0;
    document.getElementById('slPpi').value = 0;
    document.getElementById('slCreditLimit').value = 1200;
    recalculate();
    const hedgePlanHtml = document.getElementById('actionPlanBody').innerHTML;
    assert(!hedgePlanHtml.includes('FX forward'), 'Doğal ihracat hedge varken gereksiz FX forward önerilmemeli');

    // 8. Dynamic Corporate Tax (%20-%25) + VUK FGK (%10 KKEG) + VUK KDV Methodology Note
    selectProfile('kimya');
    assert(Math.round(getCfoParams().corpTaxRate * 100) === 24, 'Kimya varsayılan KVK %24 olmalı');
    selectProfile('toptan');
    assert(Math.round(getCfoParams().corpTaxRate * 100) === 25, 'Toptan varsayılan KVK %25 olmalı');
    selectProfile('kimya');
    DATA.base_params.base_gm_pct = 26;
    DATA.base_params.base_cogs = DATA.base_params.base_rev * 0.74;
    DATA.base_params.base_dso = 85;
    BASE_SIM = computeScenario(0, 0, 0, 55, 0, 0);
    document.getElementById('chkFgkEnabled').checked = false;
    document.getElementById('slCorpTaxRate').value = '20';
    const tax20 = compute12mCashSummary(BASE_SIM).totalTaxOutflow;
    document.getElementById('slCorpTaxRate').value = '24';
    const tax24 = compute12mCashSummary(BASE_SIM).totalTaxOutflow;
    document.getElementById('slCorpTaxRate').value = '25';
    const tax25 = compute12mCashSummary(BASE_SIM).totalTaxOutflow;
    assert(tax20 > 0 && tax24 > tax20 && tax25 > tax24, 'Kurumlar vergisi çıkışı %20 < %24 < %25 şeklinde artmalı');
    document.getElementById('chkFgkEnabled').checked = true;
    const tax25Fgk = compute12mCashSummary(BASE_SIM).totalTaxOutflow;
    assert(tax25Fgk > tax25, 'VUK FGK (%10 KKEG) aktifken çeyreklik vergi çıkışı artmalı');
    renderMethodologyNote();
    const methHtml = document.getElementById('methodologyNote').innerHTML;
    assert(methHtml.includes('%25 KVK') && methHtml.includes('VUK FGK') && methHtml.includes('VUK KDV'), 'Metodoloji notu dinamik KVK, FGK ve KDV bilgisini içermeli');
    assert(!methHtml.includes('%22'), 'Metodoloji notunda eski sabit %22 vergi oranı kalmamalı');

    // 9. Browser OLS Spurious Regression & Zero-Variance Guardrails
    assert(fitBrowserOlsHac([10,10,10,10,10,10,10,10], [[1],[2],[3],[4],[5],[6],[7],[8]], ['x']) === null, 'Sıfır varyanslı seri null dönmeli');
    const spuriousRows = DATA.timeseries.slice(-24).map((ts, i) => ({
      date: ts.date, rev: 120e6, cogs: 90e6, opex: 12e6, vol: 2000,
      rec: (120e6 / 30) * (60 + i * 2.5), inv: 40e6, pay: 40e6,
      gmPct: 25, ebitdaPct: 15, dso: 60 + i * 2.5, dio: 45, dpo: 45,
    }));
    setAccountingBasis('nominal');
    reestimateCustomOls(spuriousRows);
    assert(CUSTOM_OLS_STATUS.mode === 'reestimated', 'Spurious test reestimate çalışmalı');
    assert(DATA.base_params.dso_rate_coef >= -0.5 && DATA.base_params.dso_rate_coef <= 2.5, 'DSO/Faiz katsayısı ekonomik sınır [-0.5, 2.5] içinde kalmalı');

    // 10. Theme Switch Toggle & ARIA state
    const themeBtn = document.getElementById('btnThemeToggle');
    applyTheme('dark', true);
    assert(document.documentElement.getAttribute('data-theme') === 'dark', 'applyTheme(dark) data-theme=dark yapmalı');
    assert(themeBtn.getAttribute('aria-checked') === 'true' && themeBtn.classList.contains('is-dark'), 'Koyu temada switch aria-checked=true olmalı');
    toggleTheme();
    assert(document.documentElement.getAttribute('data-theme') === 'light' && themeBtn.getAttribute('aria-checked') === 'false', 'toggleTheme() açık temaya dönmeli');

    // 11. ERP Data Health Card (missing months, scale jumps, outliers, healthy set)
    const healthyHealth = computeErpDataHealth(erpRows);
    assert(healthyHealth.grade === 'SAĞLIKLI' && healthyHealth.missingMonths.length === 0 && healthyHealth.scaleJumps.length === 0, 'Sağlıklı 24 aylık veri SAĞLIKLI dönmeli');
    const badRows = [
      { date: '2025-01-01', rev: 100e6, cogs: 75e6, opex: 10e6, gmPct: 25, dso: 80 },
      { date: '2025-02-01', rev: 105e6, cogs: 78e6, opex: 10e6, gmPct: 25.7, dso: 82 },
      { date: '2025-05-01', rev: 1100e6, cogs: 1200e6, opex: 10e6, gmPct: -9.1, dso: 245 }, // 2 eksik ay + 10.5x ölçek sıçraması + negatif marj + DSO>210
      { date: '2025-06-01', rev: 102e6, cogs: 76e6, opex: 10e6, gmPct: 25.5, dso: 84 },
    ];
    const badHealth = computeErpDataHealth(badRows);
    assert(badHealth.missingMonths.length === 2, '2 eksik ay (2025-03, 2025-04) tespit edilmeli');
    assert(badHealth.scaleJumps.length >= 1, '10x ölçek sıçraması tespit edilmeli');
    assert(badHealth.outliers.length >= 2, 'Negatif marj ve DSO>210 outlier olarak yakalanmalı');
    assert(badHealth.grade === 'KRİTİK' && badHealth.score < 55, 'Bozuk veri seti KRİTİK dönmeli');

    // 12. CSV Formula Injection Protection & Turkish Excel compatibility
    assert(csvCell('=SUM(A1:A2)') === "'=SUM(A1:A2)", '= ile başlayan formül metni tek tırnakla nötralize edilmeli');
    assert(csvCell('=CMD("calc")').startsWith('"' + "'="), 'Tırnaklı formül metni hem tek tırnakla hem çift tırnakla korunmalı');
    assert(csvCell('+SUM(A1:A2)').startsWith("'+"), '+ formül metni nötralize edilmeli');
    assert(csvCell('@HYPERLINK("x")').startsWith('"' + "'@"), '@ formül metni nötralize edilmeli');
    assert(csvCell('-12,50') === '-12,50', 'Meşru negatif Türkçe sayı (-12,50) bozulmamalı');
    assert(csvCell('Acme; A.Ş.') === '"Acme; A.Ş."', 'Noktalı virgül içeren hücre çift tırnak içine alınmalı');

    // 13. Sales Deal Desk Customer Credit Limit & One-Click Offer Summary
    document.getElementById('slDealAmt').value = '30';
    document.getElementById('slDealUpfront').value = '0';
    document.getElementById('slDealCustLimit').value = '20';
    recalcDeal();
    assert(LAST_DEAL_SNAPSHOT && LAST_DEAL_SNAPSHOT.limitBreach === true && LAST_DEAL_SNAPSHOT.verdictCode === 'LİMİT AŞIMI', 'Vadeli risk > müşteri limiti iken LİMİT AŞIMI üretilmeli');
    const offerTxt = buildDealOfferSummary();
    assert(offerTxt.includes('LİMİT AŞIMI') && offerTxt.includes('Teklif Tutarı') && offerTxt.includes('Müşteri Risk Limiti'), 'Teklif özeti tüm zorunlu alanları içermeli');
    document.getElementById('slDealUpfront').value = '40'; // Vadeli risk 30*0.6 = 18 <= 20
    recalcDeal();
    assert(LAST_DEAL_SNAPSHOT.limitBreach === false, '%40 peşinatla vadeli risk 18 M₺ limit içine girmeli');

    // 14. Quarterly (90-day) ERP Frequency Auto-Detection, Explicit Toggle & Even-Length Gap Regression
    assert(detectErpFrequency(['2025-01-01', '2025-04-01', '2025-05-01']) === 'monthly', '2 eksik aylı 3 satırlık aylık veri quarterly olarak yanlış sınıflandırılmamalı');
    assert(detectErpFrequency(['2025-03-31', '2025-06-30', '2025-09-30', '2025-12-31']) === 'quarterly', 'Çeyreklik tarihler quarterly olarak algılanmalı');
    const qRaw = [
      ['2025-03-31', 900e6, 720e6, 60e6, 9000, 450e6, 360e6, 320e6],
      ['2025-06-30', 930e6, 744e6, 62e6, 9300, 465e6, 372e6, 330e6],
      ['2025-09-30', 960e6, 768e6, 64e6, 9600, 480e6, 384e6, 340e6],
    ];
    const qMap = { date: 0, rev: 1, cogs: 2, opex: 3, vol: 4, rec: 5, inv: 6, pay: 7 };
    const qParsed = parseRowsWithMapping(qRaw, qMap, 'auto');
    assert(qParsed[0].frequency === 'quarterly' && qParsed[0].dayMultiplier === 90 && Math.abs(qParsed[0].rev - 300e6) < 1 && Math.abs(qParsed[0].dso - 45) < 0.01, 'Çeyreklik 90g DSO ve aylık /3 run-rate doğru hesaplanmalı');

    // 15. BIST 30 Real-Sector (22) + BIST 100 Reference Dropdown & Backtest Scorecard
    assert(DATA.bist_benchmarks && DATA.bist_benchmarks.companies && DATA.bist_benchmarks.companies.length >= 24, 'En az 24 BIST şirketi gömülü olmalı');
    const popStats = populateBistDropdowns();
    assert(popStats.bist30 === 22 && popStats.others >= 2, 'BIST dropdown 22 BIST 30 + en az 2 referans içermeli');
    assert(document.getElementById('welcomeBistSelect').innerHTML.includes('TUPRS') && document.getElementById('selBistCompany').innerHTML.includes('THYAO'), 'BIST dropdown optgroup/option içeriği eksik');
    for (const tk of ['TUPRS', 'THYAO', 'EREGL', 'AKSA', 'ULKER', 'TRALT']) {
      document.getElementById('slFx').value = '20';
      document.getElementById('slRate').value = '10';
      document.getElementById('slPpi').value = '6.5';
      const comp = loadBistBenchmark(tk);
      assert(comp && ACTIVE_BIST_TICKER === tk && ACTIVE_ERP_FREQUENCY === 'quarterly', tk + ' tek tık yükleme başarısız');
      assert(Number(document.getElementById('slFx').value) === 0 && Number(document.getElementById('slRate').value) === 0 && Number(document.getElementById('slPpi').value) === 0, tk + ' yüklemesi sonrası Baz senaryo (0 şok) varsayılan olmalı');
      assert(document.getElementById('activeScenarioLabel').textContent === 'Aktif: Baz Senaryo', tk + ' yüklemesi sonrası senaryo etiketi Baz Senaryo olmalı');
      assert(document.getElementById('selBistCompany').value === tk && document.getElementById('welcomeBistSelect').value === tk, tk + ' dropdown senkronizasyonu başarısız');
      const expectedBasis = ['EREGL', 'ENKAI', 'THYAO', 'PGSUS', 'TAVHL'].includes(tk) ? 'nominal' : 'tms29_vuk';
      assert(ACCOUNTING_BASIS === expectedBasis, tk + ' muhasebe bazı uyuşmuyor: ' + ACCOUNTING_BASIS);
      assert(document.getElementById('bistBacktestCard').innerHTML.includes(tk), tk + ' backtest kartı render edilmeli');
    }

    // 16. Global Commodity Shock Slider (active under both Nominal and TMS 29)
    setAccountingBasis('tms29_vuk');
    const tmsNoCom = computeScenario(20, 5, 10, 55, 0, 0, 0);
    const tmsWithCom = computeScenario(20, 5, 10, 55, 0, 0, 20);
    assert(tmsWithCom.commodityPct === 20 && tmsWithCom.gmPct < tmsNoCom.gmPct - 3.0, 'Küresel emtia şoku TMS 29 modunda da brüt marjı baskılamalı');
    setAccountingBasis('nominal');
    document.getElementById('slCommodity').value = '15';
    recalculate();
    assert(document.getElementById('valCommodity').textContent === '+15%', 'Küresel emtia etiketi +15% olmalı');
    document.getElementById('slCommodity').value = '0';

    // 17. One-Off (MAD) OPEX/EBITDA Outlier Filter in ERP Loader
    const oneOffRows = [
      { date: '2025-01-01', rev: 100e6, cogs: 75e6, opex: 10e6, vol: 1000, rec: 250e6, inv: 100e6, pay: 100e6, gmPct: 25, ebitdaPct: 15.0, dso: 75, dio: 40, dpo: 40 },
      { date: '2025-02-01', rev: 102e6, cogs: 76e6, opex: 10e6, vol: 1020, rec: 255e6, inv: 102e6, pay: 102e6, gmPct: 25.5, ebitdaPct: 15.7, dso: 75, dio: 40, dpo: 40 },
      { date: '2025-03-01', rev: 101e6, cogs: 75e6, opex: 10e6, vol: 1010, rec: 252e6, inv: 101e6, pay: 101e6, gmPct: 25.7, ebitdaPct: 15.8, dso: 75, dio: 40, dpo: 40 },
      { date: '2025-04-01', rev: 103e6, cogs: 77e6, opex: 24e6, vol: 1030, rec: 257e6, inv: 103e6, pay: 103e6, gmPct: 25.2, ebitdaPct: 1.9, dso: 75, dio: 40, dpo: 40 },
      { date: '2025-05-01', rev: 104e6, cogs: 78e6, opex: 10e6, vol: 1040, rec: 260e6, inv: 104e6, pay: 104e6, gmPct: 25.0, ebitdaPct: 15.4, dso: 75, dio: 40, dpo: 40 },
    ];
    const filt = filterOneOffErpRows(oneOffRows);
    assert(filt.excludedRows.length === 1 && filt.excludedRows[0].date === '2025-04-01' && filt.cleanRows.length === 4, 'One-off MAD filtresi 2025-04-01 FAVÖK düşüşünü ayıklamalı');

    // 18. Sample Excel (.xlsx) Template Generator (SheetJS + CSV fallback)
    const fallbackRes = downloadSampleXlsx();
    assert(fallbackRes && fallbackRes.format === 'csv' && fallbackRes.rowCount >= 24, 'SheetJS yokken CSV fallback çalışmalı');
    let writtenFile = null;
    let appendedSheets = [];
    globalThis.XLSX = {
      utils: {
        book_new() { return { SheetNames: [], Sheets: {} }; },
        aoa_to_sheet(aoa) { return { _rows: aoa }; },
        book_append_sheet(wb, ws, name) { wb.SheetNames.push(name); wb.Sheets[name] = ws; appendedSheets.push(name); },
      },
      writeFile(wb, fname) { writtenFile = { wb, fname }; },
    };
    const xlsxRes = downloadSampleXlsx();
    delete globalThis.XLSX;
    assert(xlsxRes && xlsxRes.format === 'xlsx' && xlsxRes.filename === 'MakroView_Veri_Taslagi.xlsx' && xlsxRes.rowCount === 24, 'Excel taslak üretimi 24 satırlık .xlsx dönmeli');
    assert(writtenFile && appendedSheets.length === 2 && appendedSheets[0] === 'Veri_Giris_Tablosu' && appendedSheets[1] === 'Talimatlar_ve_Gizlilik', 'Excel taslağı 2 sayfa (Veri_Giris_Tablosu + Talimatlar_ve_Gizlilik) içermeli');

    // 19. CEO-Readiness Audit across ALL 24 BIST Companies (Baz Senaryo limit safety, exact KAP EBITDA parity, real company label)
    for (const comp of DATA.bist_benchmarks.companies) {
      loadBistBenchmark(comp.ticker);
      const bazSim = computeScenario(0, 0, 0, 55, 0, 0);
      const cash12 = compute12mCashSummary(bazSim);
      assert(cash12.firstBreachMonth === null, comp.ticker + ' Baz Senaryoda 12 aylık kredi limiti aşımı olmamalı (Ay ' + cash12.firstBreachMonth + ')');
      const rec3 = comp.quarters.slice(-3);
      const kapEbPct = (rec3.reduce((s, q) => s + q.ebitda_mn, 0) / rec3.reduce((s, q) => s + q.revenue_mn, 0)) * 100.0;
      const dispEbPct = (bazSim.ebitda / bazSim.rev) * 100.0;
      assert(Math.abs(dispEbPct - kapEbPct) < 2.0, comp.ticker + ' ekrandaki FAVÖK marjı (%' + dispEbPct.toFixed(1) + ') KAP verisiyle (%' + kapEbPct.toFixed(1) + ') uyuşmalı');
      assert(document.getElementById('activeCompanyShort').textContent.startsWith(comp.ticker), comp.ticker + ' üst başlıkta kendi ticker kodunu göstermeli');
      assert(LAST_DEAL_SNAPSHOT && LAST_DEAL_SNAPSHOT.limitBreach === false, comp.ticker + ' Satış Masası ilk açılışta yanlış müşteri limiti aşımı vermemeli');
      if (DATA.base_params.base_rev >= 2000) {
        assert(document.getElementById('simTableBody').innerHTML.includes('Milyar TL'), comp.ticker + ' büyük ölçekli P&L tablosunda Milyar TL birimi göstermeli');
      }
    }
    assert(fmtTl(4830.01, 2) === '4,83 Milyar ₺' && fmtTl(190.5, 2) === '190,50 M₺', 'fmtTl 1000 M₺ eşiğinde Milyar ₺ / M₺ geçişini doğru yapmalı');

    // 20. Blurred Welcome Preview & Clean Zero Upload Screen
    openWelcomeModal();
    assert(document.getElementById('mainContainer').classList.contains('welcome-blurred'), 'Karşılama modalı açılınca arka plan bulanıklaşmalı (welcome-blurred)');
    closeWelcomeModal();
    assert(!document.getElementById('mainContainer').classList.contains('welcome-blurred'), 'Karşılama modalı kapanınca bulanıklık kalkmalı');
    welcomeUploadExcel();
    assert(UPLOAD_EMPTY_MODE === true, 'welcomeUploadExcel() temiz sıfır ekran moduna geçmeli');
    assert(document.getElementById('emptyUploadStage').style.display === 'block', 'Sıfır yükleme ekranı görünür olmalı');
    assert(document.getElementById('tabViewTerminal').style.display === 'none', 'Sıfır yükleme ekranında örnek terminal gizlenmeli');
    assert(document.getElementById('sampleModeBanner').style.display === 'none', 'Sıfır yükleme ekranında örnek veri bandı gizlenmeli');
    assert(document.getElementById('activeCompanyShort').textContent === 'Veri Bekleniyor', 'Sıfır ekranda aktif şirket etiketi Veri Bekleniyor olmalı');
    // Dosya seçmeden vazgeçip üst sekmeden ana sayfaya dönme
    switchWorkspace('overview');
    assert(UPLOAD_EMPTY_MODE === false && document.getElementById('emptyUploadStage').style.display === 'none' && document.getElementById('tabViewTerminal').style.display === 'block', 'Sıfır ekrandayken Özet & Stres sekmesine tıklanınca ana sayfaya dönülmeli');
    // Tekrar sıfır ekrana girip gerçek BIST verisiyle çıkış
    welcomeUploadExcel();
    assert(UPLOAD_EMPTY_MODE === true, 'Tekrar sıfır ekrana girilebilmeli');
    loadBistBenchmark('TUPRS');
    assert(UPLOAD_EMPTY_MODE === false && document.getElementById('emptyUploadStage').style.display === 'none' && document.getElementById('tabViewTerminal').style.display === 'block', 'Gerçek veri/BIST yüklenince sıfır ekrandan çıkılıp terminal açılmalı');
    assert(document.getElementById('sampleModeBanner').style.display === 'none', 'BIST şirketi aktifken örnek veri bandı gizli kalmalı');

    return 'ALL FRONTEND JS QUALITY GATES PASSED (20/20: profiles, TMS 29, OLS guardrails, Deal Desk + Risk Limit, GM<=0, DSO>180, Dynamic CFO, KVK+FGK, Theme Switch, ERP Health Card, CSV Security, Quarterly ERP Auto-Detect, BIST 30 Dropdown & Backtest, Global Commodity Shock, One-Off MAD Filter, Sample XLSX Template, 24-Company CEO-Readiness Audit, Blurred Welcome & Clean Zero Upload Screen).';
  `;

  const result = (0, eval)('(function(){\n' + mainJs + '\n' + testHarness + '\n})()');
  log(result);
})();
