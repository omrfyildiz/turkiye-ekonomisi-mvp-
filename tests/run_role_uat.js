/**
 * MakroView — Rol Bazlı UAT (Kullanıcı Kabul Testi) Çalıştırıcısı
 * 5 Hedef Kullanıcı Rolü x 3 Gerçek Dünya Senaryosu = 15 UAT Senaryosu
 * Çalıştırma:
 *   macOS: /System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc tests/run_role_uat.js
 *   Node : node tests/run_role_uat.js
 */

(function runRoleBasedUat() {
  const isNode = typeof process !== 'undefined' && process.versions && process.versions.node;
  const log = isNode ? (...a) => console.log(...a) : (...a) => print(a.join(' '));

  let html = '';
  if (isNode) {
    const fs = require('fs');
    const path = require('path');
    html = fs.readFileSync(path.resolve(__dirname, '..', 'dashboard', 'index.html'), 'utf8');
  } else {
    html = read('dashboard/index.html');
  }

  const scriptMatches = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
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
      id, value: elDefaults[id] !== undefined ? elDefaults[id] : '0', checked: false,
      textContent: '', innerHTML: '', style: { display: '' }, className: '',
      classList: {
        _set: new Set(),
        add(c) { this._set.add(c); },
        remove(c) { this._set.delete(c); },
        toggle(c, f) { if (f === undefined) { if (this._set.has(c)) this._set.delete(c); else this._set.add(c); } else if (f) this._set.add(c); else this._set.delete(c); },
        contains(c) { return this._set.has(c); }
      },
      _attrs: {},
      addEventListener() {},
      setAttribute(k, v) { this._attrs[k] = String(v); },
      getAttribute(k) { return this._attrs[k] ?? ''; },
      querySelectorAll() { return []; },
      querySelector() { return makeEl(''); },
      appendChild() {}, focus() {}, select() {}, scrollIntoView() {},
    };
  }

  const _store = {};
  const sandboxGlobals = {
    document: {
      documentElement: makeEl('html'),
      getElementById(id) { if (!_els[id]) _els[id] = makeEl(id); return _els[id]; },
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
    URL: { createObjectURL() { return 'blob:uat'; }, revokeObjectURL() {} },
    Blob: function () {}, alert() {}, confirm: () => true, prompt: () => 'UAT',
  };
  for (const [k, v] of Object.entries(sandboxGlobals)) {
    Object.defineProperty(globalThis, k, { value: v, writable: true, configurable: true });
  }

  const uatScript = `
    const results = [];
    function runCase(id, role, title, fn) {
      try {
        const obs = fn();
        results.push({ id, role, title, status: 'PASS', observed: obs });
      } catch (err) {
        results.push({ id, role, title, status: 'FAIL', observed: String(err && err.message || err) });
      }
    }
    function assert(c, m) { if (!c) throw new Error(m); }

    // ================= ROL 1: CFO / FİNANS DİREKTÖRÜ =================
    runCase('UAT-CFO-01', 'CFO / Finans Direktörü', 'Kombine Stres (+%20 Kur, +10p Faiz) vs Aksiyon Paketi (%75 geçişkenlik, -15g DSO)', () => {
      document.getElementById('selIndustryProfile').value = 'kimya';
      onIndustryProfileChange();
      setAccountingBasis('nominal');
      const stress = computeScenario(20, 10, 6.5, 55, 0, 0);
      const action = computeScenario(20, 10, 6.5, 75, -15, 0);
      const ocfGain = action.ocf - stress.ocf;
      const nwcSave = stress.nwc - action.nwc;
      assert(ocfGain > 0 && nwcSave > 0, 'Aksiyon paketi nakit akışını iyileştirmeli');
      return 'Stres OCF: ' + stress.ocf.toFixed(2) + ' M₺ -> Aksiyon OCF: ' + action.ocf.toFixed(2) + ' M₺ (+' + ocfGain.toFixed(2) + ' M₺/ay), NWC tasarrufu: ' + nwcSave.toFixed(1) + ' M₺, DSO: ' + stress.dso.toFixed(1) + 'g -> ' + action.dso.toFixed(1) + 'g';
    });

    runCase('UAT-CFO-02', 'CFO / Finans Direktörü', '12 Aylık Kümülatif Nakit Projeksiyonu & Banka Kredi Limiti Aşım Alarmı', () => {
      document.getElementById('slFx').value = '20';
      document.getElementById('slRate').value = '10';
      document.getElementById('slPpi').value = '6.5';
      document.getElementById('slCreditLimit').value = '350';
      document.getElementById('slInitCash').value = '30';
      recalculate();
      const s = computeScenario(20, 10, 6.5, 55, 0, 0);
      const proj = compute12mCashSummary(s);
      const planHtml = document.getElementById('actionPlanBody').innerHTML;
      assert(proj.firstBreachMonth !== null && proj.breachAmt > 0 && planHtml.includes('kredi limiti'), 'Limit aşımı tespit edilip P1 aksiyon üretilmeli');
      return 'Tepe Kredi İhtiyacı: ' + proj.maxCreditNeed.toFixed(1) + ' M₺ (Limit: 350 M₺, Aşım: +' + proj.breachAmt.toFixed(1) + ' M₺, İlk Aşım: ' + proj.firstBreachMonth + '. ay), Yıl Sonu Nakit: ' + proj.finalCash.toFixed(1) + ' M₺, P1 Aksiyon: Üretildi';
    });

    runCase('UAT-CFO-03', 'CFO / Finans Direktörü', 'Yönetim Kurulu PDF Raporu & Senaryo Kaydet/Geri Yükle Bütünlüğü', () => {
      document.getElementById('slCreditLimit').value = '450';
      const snap = buildScenarioSnapshot('YK Q1 Stres', { fx: 20, rate: 10, ppi: 6.5, pass: 75, dsoCut: -15, churn: 3 });
      SAVED_SCENARIOS.push(snap);
      const reportHtml = buildBoardReportHtml();
      assert(reportHtml.includes('Yönetim Kurulu') || reportHtml.includes('MakroView'), 'PDF raporu başlık ve içerik üretmeli');
      assert(snap.id && snap.metrics && isFinite(snap.metrics.ocf), 'Senaryo anlık görüntüsü geçerli olmalı');
      return 'Kaydedilen Senaryo: ' + snap.name + ' (FAVÖK ' + snap.metrics.ebitda.toFixed(1) + ' M₺, OCF ' + snap.metrics.ocf.toFixed(1) + ' M₺), PDF HTML boyutu: ' + reportHtml.length + ' karakter';
    });

    // ================= ROL 2: SATIŞ DİREKTÖRÜ / TİCARİ EKİP =================
    runCase('UAT-SAL-01', 'Satış Direktörü / Ticari Ekip', '120 Gün Vade Talebi + %30 Peşinat ile Efektif Vade & Karar Değişimi', () => {
      setDealCurrency('TRY');
      document.getElementById('slDealAmt').value = '15';
      document.getElementById('slDealGm').value = '24';
      document.getElementById('slDealStd').value = '60';
      document.getElementById('slDealReq').value = '120';
      document.getElementById('slDealUpfront').value = '0';
      document.getElementById('slDealCustLimit').value = '50';
      recalcDeal();
      const noUpfront = { ...LAST_DEAL_SNAPSHOT };
      document.getElementById('slDealUpfront').value = '30';
      recalcDeal();
      const withUpfront = { ...LAST_DEAL_SNAPSHOT };
      assert(withUpfront.effectiveDays < noUpfront.effectiveDays && withUpfront.realNetGmPct > noUpfront.realNetGmPct, '%30 peşinat efektif vadeyi düşürüp net marjı artırmalı');
      return '%0 Peşinat: Efektif ' + noUpfront.effectiveDays.toFixed(0) + 'g, Net Marj %' + noUpfront.realNetGmPct.toFixed(1) + ' (' + noUpfront.verdictCode + ') -> %30 Peşinat: Efektif ' + withUpfront.effectiveDays.toFixed(0) + 'g, Net Marj %' + withUpfront.realNetGmPct.toFixed(1) + ' (' + withUpfront.verdictCode + ')';
    });

    runCase('UAT-SAL-02', 'Satış Direktörü / Ticari Ekip', 'Müşteri Kalan Kredi Limiti Aşımı Alarmı & Peşinatla Limit Altına İndirme', () => {
      document.getElementById('slDealAmt').value = '30';
      document.getElementById('slDealUpfront').value = '0';
      document.getElementById('slDealCustLimit').value = '20';
      recalcDeal();
      const breachSnap = { ...LAST_DEAL_SNAPSHOT };
      document.getElementById('slDealUpfront').value = '40';
      recalcDeal();
      const safeSnap = { ...LAST_DEAL_SNAPSHOT };
      assert(breachSnap.limitBreach === true && breachSnap.verdictCode === 'LİMİT AŞIMI' && safeSnap.limitBreach === false, 'Limit aşımı ve peşinat düzeltmesi doğru çalışmalı');
      return '30 M₺ Teklif / 20 M₺ Limit: %0 peşinatta ' + breachSnap.verdictCode + ' (+10 M₺ aşım) -> %40 peşinatta vadeli risk 18 M₺ (Limit İçi: ' + safeSnap.verdictCode + ')';
    });

    runCase('UAT-SAL-03', 'Satış Direktörü / Ticari Ekip', 'USD Endeksli Fatura Geçişi & Tek Tık WhatsApp/CRM Teklif Özeti', () => {
      setDealCurrency('USD');
      document.getElementById('slDealAmt').value = '12';
      document.getElementById('slDealUpfront').value = '20';
      document.getElementById('slDealCustLimit').value = '25';
      recalcDeal();
      const txt = buildDealOfferSummary();
      assert(txt.includes('USD') && txt.includes('Teklif Tutarı') && txt.includes('Karar:'), 'Teklif özeti USD para birimi ve karar satırını içermeli');
      setDealCurrency('TRY');
      return 'USD Fatura Fonlama Faizi: %' + document.getElementById('slDealRate').value + ', Kopyalanan Özet Uzunluğu: ' + txt.length + ' karakter (Karar: ' + LAST_DEAL_SNAPSHOT.verdictCode + ')';
    });

    // ================= ROL 3: FİNANSAL KONTROLÖR / VERİ ANALİSTİ =================
    runCase('UAT-ERP-01', 'Finansal Kontrolör / Veri Analisti', 'Türkçe Ondalıklı CSV Yükleme, Otomatik Kolon Eşleştirme & Veri Sağlık Karnesi', () => {
      const sampleCsv = [
        'Tarih;Ciro_TL;SMM_COGS_TL;OPEX_TL;Ticari_Alacaklar_TL;Stoklar_TL;Ticari_Borclar_TL',
        '2025-01-01;120.000.000,50;90.000.000,00;12.000.000,00;320.000.000,00;140.000.000,00;150.000.000,00',
        '2025-02-01;125.000.000,00;93.000.000,00;12.500.000,00;330.000.000,00;145.000.000,00;155.000.000,00',
        '2025-03-01;130.000.000,00;96.000.000,00;13.000.000,00;340.000.000,00;150.000.000,00;160.000.000,00',
        '2025-04-01;132.000.000,00;98.000.000,00;13.200.000,00;345.000.000,00;152.000.000,00;162.000.000,00',
      ].join('\\n');
      const rows = parseCsvText(sampleCsv);
      const health = computeErpDataHealth(rows);
      assert(rows.length === 4 && Math.abs(rows[0].rev - 120000000.5) < 1, 'Türkçe ondalıklı CSV doğru ayrıştırılmalı');
      assert(health.missingMonths.length === 0 && health.scaleJumps.length === 0, 'Eksik ay ve ölçek sıçraması olmamalı');
      return '4 ay ayrıştırıldı (İlk ay ciro: ' + (rows[0].rev / 1e6).toFixed(2) + ' M₺, DSO: ' + rows[0].dso.toFixed(1) + 'g), Sağlık Skoru: ' + health.score + '/100 (' + health.grade + ')';
    });

    runCase('UAT-ERP-02', 'Finansal Kontrolör / Veri Analisti', 'Çeyreklik (90 Gün) KAP/ERP Otomatik Frekans Algılama & Aylık Run-Rate Dönüşümü', () => {
      const qCsv = [
        'Donem;Net_Satislar;SMM;OPEX;Ticari_Alacaklar;Stoklar;Ticari_Borclar',
        '2025-03-31;900000000;720000000;60000000;450000000;360000000;320000000',
        '2025-06-30;930000000;744000000;62000000;465000000;372000000;330000000',
        '2025-09-30;960000000;768000000;64000000;480000000;384000000;340000000',
        '2025-12-31;990000000;792000000;66000000;495000000;396000000;350000000',
      ].join('\\n');
      const rows = parseCsvText(qCsv);
      const health = computeErpDataHealth(rows);
      assert(rows[0].frequency === 'quarterly' && rows[0].dayMultiplier === 90, 'Çeyreklik frekans otomatik algılanmalı');
      assert(Math.abs(rows[0].dso - 45) < 0.01 && Math.abs(rows[0].rev - 300e6) < 1, '90g DSO=45g ve aylık run-rate=300 M₺ olmalı');
      assert(health.missingMonths.length === 0 && health.grade === 'SAĞLIKLI', 'Ardışık çeyrekler eksik ay hatası vermemeli');
      return 'Algılanan Frekans: Çeyreklik (90g), İlk Çeyrek 900 M₺ -> Aylık Run-Rate: 300.0 M₺, 90g DSO: ' + rows[0].dso.toFixed(1) + 'g, Sağlık: ' + health.score + '/100 (' + health.grade + ')';
    });

    runCase('UAT-ERP-03', 'Finansal Kontrolör / Veri Analisti', 'Bozuk ERP Verisi Anomali Yakalama & CSV Formül Enjeksiyon Koruması', () => {
      const badRows = [
        { date: '2025-01-01', rev: 100e6, cogs: 75e6, opex: 10e6, gmPct: 25, dso: 80 },
        { date: '2025-04-01', rev: 1200e6, cogs: 1300e6, opex: 10e6, gmPct: -8.3, dso: 240 },
        { date: '2025-05-01', rev: 105e6, cogs: 78e6, opex: 10e6, gmPct: 25.7, dso: 82 },
      ];
      const h = computeErpDataHealth(badRows);
      const safeFormula = csvCell('=CMD("calc")');
      const safeNeg = csvCell('-12,50');
      assert(h.grade === 'KRİTİK' && h.missingMonths.length === 2 && h.scaleJumps.length >= 1, 'Bozuk ERP verisi KRİTİK olarak işaretlenmeli');
      assert(safeFormula.startsWith('"' + "'=") && safeNeg === '-12,50', 'CSV enjeksiyon koruması aktif olmalı');
      return 'Bozuk Veri Skoru: ' + h.score + '/100 (' + h.grade + ', ' + h.missingMonths.length + ' eksik ay, ' + h.scaleJumps.length + ' ölçek sıçraması), Formül Çıktısı: ' + safeFormula;
    });

    // ================= ROL 4: SMMM / YMM / BAĞIMSIZ DANIŞMAN =================
    runCase('UAT-TAX-01', 'SMMM / YMM / Bağımsız Danışman', 'Dinamik KVK (%20 İhracat / %24 Üretim / %25 Genel) & VUK %10 FGK Vergi Kalkanı', () => {
      document.getElementById('selIndustryProfile').value = 'kimya';
      onIndustryProfileChange();
      setAccountingBasis('nominal');
      DATA.base_params.base_rev = 190;
      DATA.base_params.base_gm_pct = 26;
      DATA.base_params.base_cogs = 190 * 0.74;
      DATA.base_params.base_opex = 22;
      DATA.base_params.base_dso = 85;
      BASE_SIM = computeScenario(0, 0, 0, 55, 0, 0);
      document.getElementById('chkFgkEnabled').checked = false;
      document.getElementById('slCorpTaxRate').value = '20';
      const t20 = compute12mCashSummary(BASE_SIM).totalTaxOutflow;
      document.getElementById('slCorpTaxRate').value = '24';
      const t24 = compute12mCashSummary(BASE_SIM).totalTaxOutflow;
      document.getElementById('slCorpTaxRate').value = '25';
      const t25 = compute12mCashSummary(BASE_SIM).totalTaxOutflow;
      document.getElementById('chkFgkEnabled').checked = true;
      const t25fgk = compute12mCashSummary(BASE_SIM).totalTaxOutflow;
      document.getElementById('chkFgkEnabled').checked = false;
      assert(t20 > 0 && t24 > t20 && t25 > t24 && t25fgk > t25, 'KVK kademeleri ve VUK FGK vergi yükünü doğru artırmalı');
      return '12 Ay KVK Çıkışı: %20=' + t20.toFixed(1) + ' M₺ | %24=' + t24.toFixed(1) + ' M₺ | %25=' + t25.toFixed(1) + ' M₺ | %25+FGK=' + t25fgk.toFixed(1) + ' M₺ (+' + (t25fgk - t25).toFixed(2) + ' M₺)';
    });

    runCase('UAT-TAX-02', 'SMMM / YMM / Bağımsız Danışman', 'TMS 29 Enflasyon Düzeltmeli (ULKER) vs USD Fonksiyonel / TMS 29 Dışı (EREGL) Ayrımı', () => {
      loadBistBenchmark('ULKER');
      const ulkerBasis = ACCOUNTING_BASIS;
      const ulkerSim = computeScenario(20, 5, 12, 55, 0, 0);
      loadBistBenchmark('EREGL');
      const ereglBasis = ACCOUNTING_BASIS;
      const ereglSim = computeScenario(20, 5, 12, 55, 0, 0);
      assert(ulkerBasis === 'tms29_vuk' && ulkerSim.effPpiPct === 0 && Math.abs(ulkerSim.effFxPct - 8) < 1e-6, 'ULKER TMS 29 modunda çifte enflasyonu engellemeli');
      assert(ereglBasis === 'nominal' && ereglSim.effPpiPct === 12 && ereglSim.effFxPct === 20, 'EREGL nominal modda tam şoku uygulamalı');
      return 'ULKER (TMS 29): effFX=%' + ulkerSim.effFxPct.toFixed(1) + ', effUFE=%' + ulkerSim.effPpiPct.toFixed(1) + ' | EREGL (USD Fonk./Nominal): effFX=%' + ereglSim.effFxPct.toFixed(1) + ', effUFE=%' + ereglSim.effPpiPct.toFixed(1);
    });

    runCase('UAT-TAX-03', 'SMMM / YMM / Bağımsız Danışman', 'Çoklu Sektör Şablonu Geçişi (7 NACE Profili) & VUK KDV Metodoloji Notu', () => {
      const checked = [];
      for (const k of Object.keys(INDUSTRY_PROFILES)) {
        document.getElementById('selIndustryProfile').value = k;
        onIndustryProfileChange();
        checked.push(k + '(%' + Math.round(getCfoParams().corpTaxRate * 100) + ')');
      }
      renderMethodologyNote();
      const note = document.getElementById('methodologyNote').innerHTML;
      assert(checked.length === 7 && note.includes('VUK KDV') && note.includes('KVK'), '7 sektör ve VUK KDV/KVK metodoloji notu eksiksiz olmalı');
      return '7 Sektör Doğrulandı: ' + checked.join(', ') + ' | Metodoloji Notu: VUK KDV + KVK + FGK aktif';
    });

    // ================= ROL 5: YAZILIM MİMARI & VERİ BİLİMCİ =================
    runCase('UAT-ARC-01', 'Yazılım Mimarı & Veri Bilimci', '4 Farklı Sektör Gerçek BIST Şirketi Tek Tık Yükleme & Walk-Forward Backtest Metrikleri', () => {
      const summaries = [];
      for (const tk of ['AKSA', 'FROTO', 'EREGL', 'ULKER']) {
        const c = loadBistBenchmark(tk);
        assert(c && c.backtest_metrics && isFinite(c.backtest_metrics.ebitda_margin_mae_pp), tk + ' backtest verisi eksik');
        const m = c.backtest_metrics;
        summaries.push(tk + '(GM MAE=' + m.gross_margin_mae_pp.toFixed(2) + 'p, FAVÖK MAE=' + m.ebitda_margin_mae_pp.toFixed(2) + 'p, Yön=%' + m.directional_accuracy_pct.toFixed(0) + ')');
      }
      return summaries.join(' | ');
    });

    runCase('UAT-ARC-02', 'Yazılım Mimarı & Veri Bilimci', 'Tarayıcı OLS Sıfır Varyans & Spurious Regresyon Ekonomik Sınır Koruması', () => {
      const zeroVar = fitBrowserOlsHac([5,5,5,5,5,5,5,5], [[1],[2],[3],[4],[5],[6],[7],[8]], ['x']);
      assert(zeroVar === null, 'Sıfır varyanslı bağımlı değişken null dönmeli');
      const dsoCoef = DATA.base_params.dso_rate_coef;
      assert(isFinite(dsoCoef) && dsoCoef >= -0.5 && dsoCoef <= 2.5, 'DSO katsayısı ekonomik sınırda kalmalı');
      return 'Sıfır Varyans: null (güvenli çıkış) | Aktif DSO/Faiz Katsayısı: ' + dsoCoef.toFixed(3) + ' ([-0.5, 2.5] sınırı içinde)';
    });

    runCase('UAT-ARC-03', 'Yazılım Mimarı & Veri Bilimci', 'Uç Durum Dayanıklılığı (GM=-12%, DSO=300g) & Tek Dosya Bundle Güvenliği', () => {
      setAccountingBasis('nominal');
      DATA.base_params.base_gm_pct = -12;
      DATA.base_params.base_cogs = DATA.base_params.base_rev * 1.12;
      DATA.base_params.base_dso = 300;
      const sim = computeScenario(30, 8, 15, 50, 0, 5);
      assert(isFinite(sim.ocf) && isFinite(sim.ebitda) && sim.dso > 180 && sim.gmPct < 0, 'Uç değerlerde NaN/Infinity veya yapay kırpma olmamalı');
      return 'GM=-12%/DSO=300g Stres Çıktısı: GM=%' + sim.gmPct.toFixed(1) + ', DSO=' + sim.dso.toFixed(1) + 'g (kırpılmadı), OCF=' + sim.ocf.toFixed(1) + ' M₺ (NaN/Inf=0)';
    });

    return JSON.stringify(results);
  `;

  const outJson = (0, eval)('(function(){\n' + mainJs + '\n' + uatScript + '\n})()');
  const rows = JSON.parse(outJson);
  const passed = rows.filter(r => r.status === 'PASS').length;
  log('=== MakroView | Rol Bazlı UAT Sonuçları (' + passed + '/' + rows.length + ' PASS) ===');
  for (const r of rows) {
    log('[' + r.status + '] ' + r.id + ' | ' + r.role + ' | ' + r.title);
    log('       Gözlem: ' + r.observed);
  }
  if (passed !== rows.length) {
    throw new Error('Bazı UAT senaryoları başarısız oldu (' + passed + '/' + rows.length + ').');
  }
})();
