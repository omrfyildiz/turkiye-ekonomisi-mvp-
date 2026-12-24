const SCENARIO_STORAGE_KEY = 'tr_ekonomi_saved_scenarios_v1';
let SAVED_SCENARIOS = [];

function loadStoredScenarios() {
  try {
    if (typeof localStorage === 'undefined') return [];
    const raw = localStorage.getItem(SCENARIO_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch (e) {
    return [];
  }
}

function persistScenarios() {
  try {
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem(SCENARIO_STORAGE_KEY, JSON.stringify(SAVED_SCENARIOS));
    }
  } catch (e) {}
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function getSeverityOf(sim) {
  const baseRev = Math.max(DATA.base_params.base_rev || 190.0, 1.0);
  const ocfRatio = sim.ocf / baseRev;
  if (ocfRatio <= -0.22) return 'KRİTİK';
  if (ocfRatio <= -0.10) return 'YÜKSEK';
  if (sim.ocf < 0 || sim.finCost > sim.ebitda) return 'ORTA';
  return 'DÜŞÜK';
}

function buildScenarioSnapshot(name, params, cfoOverride=null) {
  const cfo = cfoOverride || getCfoParams();
  const prevImport = document.getElementById('slImportShare').value;
  const prevCredit = document.getElementById('slCreditShare').value;
  const prevNwc = document.getElementById('slNwcMonths').value;
  const prevOpenFx = document.getElementById('slOpenFx').value;
  const prevDa = document.getElementById('slDa').value;
  const prevFixedInt = document.getElementById('slFixedDebtInt').value;
  const prevExport = document.getElementById('slExportShare').value;
  const prevHedge = document.getElementById('slFxHedge').value;
  const prevTax = document.getElementById('slCorpTaxRate')?.value ?? '24';
  const prevFgk = Boolean(document.getElementById('chkFgkEnabled')?.checked);
  if (cfoOverride) {
    document.getElementById('slImportShare').value = Math.round(cfo.importShare * 100);
    document.getElementById('slCreditShare').value = Math.round(cfo.creditShare * 100);
    document.getElementById('slNwcMonths').value = cfo.nwcMonths;
    document.getElementById('slOpenFx').value = cfo.openFxUsd;
    document.getElementById('slDa').value = cfo.daMonthly ?? ACTIVE_DEFAULT_DA;
    document.getElementById('slFixedDebtInt').value = cfo.fixedDebtInt ?? 0;
    document.getElementById('slExportShare').value = Math.round((cfo.exportShare ?? 0.15) * 100);
    document.getElementById('slFxHedge').value = Math.round((cfo.fxHedgeRatio ?? 0) * 100);
    const slTax = document.getElementById('slCorpTaxRate');
    if (slTax && cfo.corpTaxRate !== undefined) slTax.value = Math.round(cfo.corpTaxRate * 100);
    const chkFgk = document.getElementById('chkFgkEnabled');
    if (chkFgk && cfo.fgkEnabled !== undefined) chkFgk.checked = Boolean(cfo.fgkEnabled);
  }
  const sim = computeScenario(params.fx, params.rate, params.ppi, params.pass, params.dsoCut, params.churn, params.commodity ?? 0);
  if (cfoOverride) {
    document.getElementById('slImportShare').value = prevImport;
    document.getElementById('slCreditShare').value = prevCredit;
    document.getElementById('slNwcMonths').value = prevNwc;
    document.getElementById('slOpenFx').value = prevOpenFx;
    document.getElementById('slDa').value = prevDa;
    document.getElementById('slFixedDebtInt').value = prevFixedInt;
    document.getElementById('slExportShare').value = prevExport;
    document.getElementById('slFxHedge').value = prevHedge;
    const slTax = document.getElementById('slCorpTaxRate');
    if (slTax) slTax.value = prevTax;
    const chkFgk = document.getElementById('chkFgkEnabled');
    if (chkFgk) chkFgk.checked = prevFgk;
  }
  return {
    id: Date.now() + Math.floor(Math.random() * 10000),
    name: name,
    savedAt: new Date().toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' }),
    source: DATA.summary.company_data_source || 'varsayilan',
    industryProfile: ACTIVE_INDUSTRY_KEY,
    accountingBasis: ACCOUNTING_BASIS,
    params: { ...params },
    cfo: { ...cfo },
    severity: getSeverityOf(sim),
    metrics: {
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
    }
  };
}

function saveCurrentScenario() {
  const inputEl = document.getElementById('scenarioNameInput');
  const fx = Number(document.getElementById('slFx').value);
  const rate = Number(document.getElementById('slRate').value);
  const ppi = Number(document.getElementById('slPpi').value);
  const commodity = Number(document.getElementById('slCommodity')?.value ?? 0);
  const pass = Number(document.getElementById('slPass').value);
  const dsoCut = Number(document.getElementById('slDsoCut').value);
  const churn = Number(document.getElementById('slChurn').value);

  const rawName = (inputEl?.value || '').trim();
  const autoName = `Senaryo #${SAVED_SCENARIOS.length + 1} (Kur ${fx >= 0 ? '+' : ''}${fx}%, Faiz ${rate >= 0 ? '+' : ''}${rate}p)`;
  const snap = buildScenarioSnapshot(rawName || autoName, { fx, rate, ppi, commodity, pass, dsoCut, churn });
  SAVED_SCENARIOS.push(snap);
  persistScenarios();
  if (inputEl) inputEl.value = '';
  renderSavedScenarios();
}

function seedDefaultScenarios() {
  const presets = [
    { name: '1) Baz Senaryo', params: { fx: 0, rate: 0, ppi: 0, pass: 55, dsoCut: 0, churn: 0 } },
    { name: '2) C: Kombine Stres', params: { fx: 20, rate: 10, ppi: 6.5, pass: 55, dsoCut: 0, churn: 0 } },
    { name: '3) C + Aksiyon Paketi', params: { fx: 20, rate: 10, ppi: 6.5, pass: 75, dsoCut: -15, churn: 0 } },
  ];
  presets.forEach(p => {
    SAVED_SCENARIOS.push(buildScenarioSnapshot(p.name, p.params));
  });
  persistScenarios();
  renderSavedScenarios();
}

function loadSavedScenario(id) {
  const item = SAVED_SCENARIOS.find(s => s.id === id);
  if (!item) return;
  if (item.industryProfile && INDUSTRY_PROFILES[item.industryProfile]) {
    ACTIVE_INDUSTRY_KEY = item.industryProfile;
    const selProf = document.getElementById('selIndustryProfile');
    if (selProf) selProf.value = item.industryProfile;
  }
  if (item.accountingBasis) {
    ACCOUNTING_BASIS = item.accountingBasis === 'tms29_vuk' ? 'tms29_vuk' : 'nominal';
    const bNom = document.getElementById('btnBasisNominal');
    const bTms = document.getElementById('btnBasisTms29');
    if (bNom) bNom.classList.toggle('active', ACCOUNTING_BASIS === 'nominal');
    if (bTms) bTms.classList.toggle('active', ACCOUNTING_BASIS === 'tms29_vuk');
    const notice = document.getElementById('tms29NoticeBar');
    if (notice) notice.style.display = ACCOUNTING_BASIS === 'tms29_vuk' ? 'block' : 'none';
    const chk = document.getElementById('chkMapperTms29');
    if (chk) chk.checked = ACCOUNTING_BASIS === 'tms29_vuk';
  }
  document.getElementById('slImportShare').value = Math.round(item.cfo.importShare * 100);
  document.getElementById('slCreditShare').value = Math.round(item.cfo.creditShare * 100);
  document.getElementById('slNwcMonths').value = item.cfo.nwcMonths;
  document.getElementById('slOpenFx').value = item.cfo.openFxUsd;
  document.getElementById('slDa').value = item.cfo.daMonthly ?? ACTIVE_DEFAULT_DA;
  document.getElementById('slFixedDebtInt').value = item.cfo.fixedDebtInt ?? 0;
  document.getElementById('slExportShare').value = Math.round((item.cfo.exportShare ?? 0.15) * 100);
  document.getElementById('slFxHedge').value = Math.round((item.cfo.fxHedgeRatio ?? 0) * 100);
  const slTax = document.getElementById('slCorpTaxRate');
  if (slTax) slTax.value = Math.round((item.cfo.corpTaxRate ?? 0.24) * 100);
  const chkFgk = document.getElementById('chkFgkEnabled');
  if (chkFgk) chkFgk.checked = Boolean(item.cfo.fgkEnabled);
  document.getElementById('slFx').value = item.params.fx;
  document.getElementById('slRate').value = item.params.rate;
  document.getElementById('slPpi').value = item.params.ppi;
  const slCom = document.getElementById('slCommodity');
  if (slCom) slCom.value = item.params.commodity ?? 0;
  document.getElementById('slPass').value = item.params.pass;
  document.getElementById('slDsoCut').value = item.params.dsoCut;
  document.getElementById('slChurn').value = item.params.churn;
  document.querySelectorAll('.preset-btn').forEach(el => el.classList.remove('active'));
  document.getElementById('activeScenarioLabel').textContent = `Yüklendi: ${item.name}`;
  initHeaderAndAgent();
  onCfoParamChange();
}

function deleteSavedScenario(id) {
  SAVED_SCENARIOS = SAVED_SCENARIOS.filter(s => s.id !== id);
  persistScenarios();
  renderSavedScenarios();
}

function clearSavedScenarios() {
  SAVED_SCENARIOS = [];
  persistScenarios();
  renderSavedScenarios();
}

function renderSavedScenarios() {
  const container = document.getElementById('savedScenariosContainer');
  const insight = document.getElementById('savedScenariosInsight');
  if (!container || !insight) return;

  if (SAVED_SCENARIOS.length === 0) {
    container.innerHTML = `<div class="empty-state">Henüz kayıtlı senaryo yok. Yukarıdaki simülatörden <strong>Senaryoyu Kaydet</strong> butonuna basın veya tek tıkla <strong>Hazır 3 Senaryoyu Ekle</strong> seçeneğiyle yan yana karşılaştırmaya başlayın.</div>`;
    insight.style.display = 'none';
    return;
  }

  const rowsHtml = SAVED_SCENARIOS.map(s => {
    const m = s.metrics;
    const p = s.params;
    const qEbt = m.quarterlyEbtAfterFx ?? m.netAfterFx ?? 0;
    const daTxt = s.cfo.daMonthly !== undefined ? ` · D&A ${fmt(s.cfo.daMonthly, 1)}` : '';
    const basisTxt = s.accountingBasis === 'tms29_vuk' ? ' · TMS 29' : '';
    const profObj = s.industryProfile && INDUSTRY_PROFILES[s.industryProfile] ? INDUSTRY_PROFILES[s.industryProfile] : null;
    const profTxt = profObj && s.industryProfile !== 'kimya' ? ` · ${profObj.badge}` : '';
    const metaTxt = `Kur ${p.fx >= 0 ? '+' : ''}${p.fx}% · Faiz ${p.rate >= 0 ? '+' : ''}${p.rate}p · Geçiş %${p.pass} · DSO ${p.dsoCut}g · Churn -%${p.churn} · İthal %${Math.round(s.cfo.importShare * 100)}${daTxt}${profTxt}${basisTxt}`;
    const ocfCls = m.ocf >= 0 ? 'pos' : 'neg';
    const ebtCls = qEbt >= 0 ? 'pos' : 'neg';
    return `
      <tr>
        <td>
          <div style="font-weight:650;">${escapeHtml(s.name)}</div>
          <div class="scenario-meta">${metaTxt}</div>
        </td>
        <td><span class="pill pill-${s.severity}">${s.severity}</span></td>
        <td class="num">${fmt(m.rev, 1)}</td>
        <td class="num">%${fmt(m.gmPct, 1)}</td>
        <td class="num">${fmt(m.ebitda, 1)}</td>
        <td class="num">${fmt(m.dso, 1)}</td>
        <td class="num">${fmt(m.nwc, 0)}</td>
        <td class="num">${fmt(m.finCost, 1)}</td>
        <td class="num ${ocfCls}" style="font-weight:700;">${fmt(m.ocf, 1)}</td>
        <td class="num ${ebtCls}" style="font-weight:600;">${fmt(qEbt, 1)}</td>
        <td class="no-print" style="white-space:nowrap;text-align:right;">
          <button class="mini-btn" onclick="loadSavedScenario(${s.id})">Yükle</button>
          <button class="mini-btn mini-btn-del" onclick="deleteSavedScenario(${s.id})">Sil</button>
        </td>
      </tr>`;
  }).join('');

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
        <tbody>${rowsHtml}</tbody>
      </table>
    </div>`;

  if (SAVED_SCENARIOS.length >= 2) {
    let best = SAVED_SCENARIOS[0], worst = SAVED_SCENARIOS[0];
    SAVED_SCENARIOS.forEach(s => {
      if (s.metrics.ocf > best.metrics.ocf) best = s;
      if (s.metrics.ocf < worst.metrics.ocf) worst = s;
    });
    const spread = best.metrics.ocf - worst.metrics.ocf;
    insight.style.display = 'block';
    insight.innerHTML = `<strong>Karşılaştırma Özeti (${SAVED_SCENARIOS.length} senaryo):</strong> En güçlü aylık nakit akışı <strong>${escapeHtml(best.name)}</strong> (<strong>${fmt(best.metrics.ocf, 2)} M₺</strong>), en kırılgan tablo <strong>${escapeHtml(worst.name)}</strong> (<strong>${fmt(worst.metrics.ocf, 2)} M₺</strong>) senaryosunda. İki uç arasındaki aylık nakit farkı <strong>${fmtSigned(spread, 2, ' M₺/ay')}</strong> (yıllıklandırılmış ~<strong>${fmt(spread * 12, 1)} M₺</strong>).`;
  } else {
    insight.style.display = 'none';
  }
}

function csvCell(val) {
  let s = String(val ?? '');
  const trimmed = s.trimStart();
  const isPlainSignedNumber = /^[+-]\d+(?:[.,]\d+)?$/.test(trimmed);
  if (!isPlainSignedNumber && /^[=+\-@\t\r]/.test(trimmed)) {
    s = "'" + s;
  }
  const escaped = s.replace(/"/g, '""');
  return escaped.includes(';') || escaped.includes('"') || escaped.includes('\n') || escaped.includes('\r')
    ? `"${escaped}"`
    : escaped;
}

function numTr(n, d=2) {
  return Number(n).toFixed(d).replace('.', ',');
}

function triggerCsvDownload(filename, rows) {
  const content = '\uFEFF' + rows.map(r => r.map(csvCell).join(';')).join('\n');
  const blob = new Blob([content], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function exportCurrentSimCsv() {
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
    ['Sektör Profili / Muhasebe Bazı', `${getActiveProfile().name} (${getActiveProfile().badge}) / ${ACCOUNTING_BASIS === 'tms29_vuk' ? 'TMS 29 / VUK' : 'Nominal'}`],
    ['Kur Şoku (%)', numTr(fx, 1), 'Faiz Şoku (puan)', numTr(rate, 1), 'Yİ-ÜFE Şoku (%)', numTr(ppi, 1)],
    ['Kur Geçişkenliği (%)', numTr(pass, 0), 'DSO Hedefi (gün)', numTr(dsoCut, 0), 'Hacim Kaybı Churn (%)', numTr(churn, 0)],
    ['İthal Hammadde Payı (%)', numTr(cfo.importShare * 100, 0), 'NWC Kredi Fonlama (%)', numTr(cfo.creditShare * 100, 0), 'Açık Döviz Poz. (M$)', numTr(cfo.openFxUsd, 1)],
    ['Aylık Amortisman D&A (M TL)', numTr(cfo.daMonthly, 2), 'Mevcut Borç Faizi (M TL/ay)', numTr(cfo.fixedDebtInt, 2), 'İhracat Payı (%) / FX Hedge (%)', `${numTr(cfo.exportShare * 100, 0)} / ${numTr(cfo.fxHedgeRatio * 100, 0)}`],
    ['Kurumlar Vergisi Oranı (%)', numTr(cfo.corpTaxRate * 100, 0), 'VUK FGK (%10 KKEG)', cfo.fgkEnabled ? 'Aktif' : 'Pasif'],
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
}

function exportComparisonCsv() {
  if (SAVED_SCENARIOS.length === 0) {
    seedDefaultScenarios();
  }
  const header = [
    'Senaryo_Adi', 'Risk_Seviyesi', 'Kur_Soku_Pct', 'Faiz_Soku_Puan', 'UFE_Soku_Pct',
    'Kur_Geciskenligi_Pct', 'DSO_Hedefi_Gun', 'Churn_Pct', 'Ithal_Pay_Pct', 'NWC_Kredi_Pct',
    'Acik_Doviz_MUSD', 'DA_Aylik_MTL', 'Sabit_Borc_Faizi_MTL', 'Hacim_Ton', 'Ciro_MTL',
    'Brut_Marj_Pct', 'FAVOK_MTL', 'EBIT_MTL', 'DSO_Gun', 'NWC_MTL',
    'Finansman_Maliyeti_MTL', 'Aylik_EBT_Saf_Akis_MTL', 'Isletme_Nakit_Akisi_MTL',
    'Bilanco_Kur_Farki_Stok_MTL', 'Ceyreklik_Net_EBT_3Ay_FX_MTL'
  ];
  const rows = [header];
  SAVED_SCENARIOS.forEach(s => {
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
  });
  triggerCsvDownload('senaryo_karsilastirma_raporu.csv', rows);
}

let ACTIVE_MAIN_TAB = 'terminal';
const GUIDE_STORAGE_KEY = 'tr_ekonomi_guide_steps_v1';
let GUIDE_COMPLETED = [];

const GUIDE_STEPS = [
  {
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
  },
  {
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
  },
  {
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
  },
  {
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
  },
  {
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
  },
  {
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
  },
  {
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
  },
  {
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
  }
];

function loadGuideProgress() {
  try {
    if (typeof localStorage === 'undefined') return [];
    const raw = localStorage.getItem(GUIDE_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch (e) {
    return [];
  }
}

function persistGuideProgress() {
  try {
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem(GUIDE_STORAGE_KEY, JSON.stringify(GUIDE_COMPLETED));
    }
  } catch (e) {}
}

function toggleGuideStep(idx) {
  const pos = GUIDE_COMPLETED.indexOf(idx);
  if (pos >= 0) GUIDE_COMPLETED.splice(pos, 1);
  else GUIDE_COMPLETED.push(idx);
  persistGuideProgress();
  renderUserGuide();
}

function resetGuideProgress() {
  GUIDE_COMPLETED = [];
  persistGuideProgress();
  renderUserGuide();
}

let ACTIVE_WORKSPACE = 'overview';

const WS_BUTTON_MAP = {
  overview: 'btnWsOverview',
  cash: 'btnWsCash',
  sales: 'btnWsSales',
  trend: 'btnWsTrend',
  guide: 'btnTabGuide',
};

const SECTION_WORKSPACE_MAP = {
  tvTickerBar: 'overview',
  secSim: 'overview',
  secAgent: 'overview',
  secCash: 'cash',
  secScenarios: 'cash',
  secDeal: 'sales',
  secSeg: 'sales',
  secTrend: 'trend',
};

function openSettingsDrawer() {
  const drawer = document.getElementById('settingsDrawer');
  const backdrop = document.getElementById('settingsBackdrop');
  if (drawer) {
    drawer.classList.add('open');
    drawer.setAttribute('aria-hidden', 'false');
  }
  if (backdrop) {
    backdrop.classList.add('open');
    backdrop.setAttribute('aria-hidden', 'false');
  }
}

function closeSettingsDrawer() {
  const drawer = document.getElementById('settingsDrawer');
  const backdrop = document.getElementById('settingsBackdrop');
  if (drawer) {
    drawer.classList.remove('open');
    drawer.setAttribute('aria-hidden', 'true');
  }
  if (backdrop) {
    backdrop.classList.remove('open');
    backdrop.setAttribute('aria-hidden', 'true');
  }
}

function toggleSettingsDrawer() {
  const drawer = document.getElementById('settingsDrawer');
  if (drawer && drawer.classList.contains('open')) closeSettingsDrawer();
  else openSettingsDrawer();
}

function switchWorkspace(ws) {
  const valid = Object.prototype.hasOwnProperty.call(WS_BUTTON_MAP, ws) ? ws : 'overview';
  ACTIVE_WORKSPACE = valid;
  ACTIVE_MAIN_TAB = valid === 'guide' ? 'guide' : 'terminal';

  const wasEmptyUpload = UPLOAD_EMPTY_MODE;
  if (wasEmptyUpload) {
    UPLOAD_EMPTY_MODE = false;
  }

  const termEl = document.getElementById('tabViewTerminal');
  const guideEl = document.getElementById('tabViewGuide');
  const emptyEl = document.getElementById('emptyUploadStage');
  const isGuide = valid === 'guide';
  if (emptyEl) emptyEl.style.display = 'none';
  if (termEl) termEl.style.display = isGuide ? 'none' : 'block';
  if (guideEl) guideEl.style.display = isGuide ? 'block' : 'none';
  if (wasEmptyUpload && typeof initHeaderAndAgent === 'function') initHeaderAndAgent();

  Object.entries(WS_BUTTON_MAP).forEach(([key, btnId]) => {
    const btn = document.getElementById(btnId);
    if (btn) {
      const isAct = key === valid;
      btn.classList.toggle('active', isAct);
      btn.setAttribute('aria-selected', String(isAct));
    }
  });

  if (!isGuide) {
    document.querySelectorAll('.ws-panel').forEach(panel => {
      panel.classList.toggle('active', panel.dataset.ws === valid);
    });
  } else {
    renderUserGuide();
  }

  if (typeof window !== 'undefined' && typeof window.scrollTo === 'function') {
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }
}

function switchMainTab(tab) {
  if (tab === 'guide') switchWorkspace('guide');
  else switchWorkspace(ACTIVE_WORKSPACE === 'guide' ? 'overview' : ACTIVE_WORKSPACE);
}

function openTerminalSection(secId) {
  if (secId === 'secCfo') {
    if (ACTIVE_WORKSPACE === 'guide') switchWorkspace('overview');
    openSettingsDrawer();
    return;
  }
  const targetWs = SECTION_WORKSPACE_MAP[secId] || 'overview';
  switchWorkspace(targetWs);
  const target = document.getElementById(secId);
  if (target && typeof target.scrollIntoView === 'function') {
    target.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
}

const WELCOME_SESSION_KEY = 'makroview_welcomed_v1';
let UPLOAD_EMPTY_MODE = false;

function enterUploadEmptyState(triggerFilePicker = false) {
  UPLOAD_EMPTY_MODE = true;
  closeWelcomeModal();
  const termEl = document.getElementById('tabViewTerminal');
  const guideEl = document.getElementById('tabViewGuide');
  const emptyEl = document.getElementById('emptyUploadStage');
  const bannerEl = document.getElementById('sampleModeBanner');
  if (termEl) termEl.style.display = 'none';
  if (guideEl) guideEl.style.display = 'none';
  if (bannerEl) bannerEl.style.display = 'none';
  if (emptyEl) emptyEl.style.display = 'block';
  if (typeof initHeaderAndAgent === 'function') initHeaderAndAgent();
  if (triggerFilePicker) {
    const input = document.getElementById('csvFileInput');
    if (input) input.click();
  }
}

function exitUploadEmptyState(refreshHeader = true) {
  UPLOAD_EMPTY_MODE = false;
  const emptyEl = document.getElementById('emptyUploadStage');
  const termEl = document.getElementById('tabViewTerminal');
  const guideEl = document.getElementById('tabViewGuide');
  const isGuide = ACTIVE_WORKSPACE === 'guide';
  if (emptyEl) emptyEl.style.display = 'none';
  if (termEl) termEl.style.display = isGuide ? 'none' : 'block';
  if (guideEl) guideEl.style.display = isGuide ? 'block' : 'none';
  if (refreshHeader && typeof initHeaderAndAgent === 'function') initHeaderAndAgent();
}

function openWelcomeModal() {
  const modal = document.getElementById('welcomeModal');
  const backdrop = document.getElementById('welcomeBackdrop');
  const container = document.getElementById('mainContainer');
  if (container) container.classList.add('welcome-blurred');
  if (modal) {
    modal.classList.add('open');
    modal.setAttribute('aria-hidden', 'false');
  }
  if (backdrop) {
    backdrop.classList.add('open');
    backdrop.setAttribute('aria-hidden', 'false');
  }
}

function closeWelcomeModal() {
  const modal = document.getElementById('welcomeModal');
  const backdrop = document.getElementById('welcomeBackdrop');
  const container = document.getElementById('mainContainer');
  if (container) container.classList.remove('welcome-blurred');
  if (modal) {
    modal.classList.remove('open');
    modal.setAttribute('aria-hidden', 'true');
  }
  if (backdrop) {
    backdrop.classList.remove('open');
    backdrop.setAttribute('aria-hidden', 'true');
  }
  try {
    if (typeof sessionStorage !== 'undefined') sessionStorage.setItem(WELCOME_SESSION_KEY, '1');
  } catch (_) {}
}

function welcomeUploadExcel() {
  enterUploadEmptyState(false);
}

function welcomePickBist(ticker) {
  exitUploadEmptyState(false);
  if (typeof loadBistBenchmark === 'function') loadBistBenchmark(ticker);
  closeWelcomeModal();
}

function welcomePickSector(key) {
  exitUploadEmptyState(false);
  if (typeof ACTIVE_BIST_TICKER !== 'undefined') ACTIVE_BIST_TICKER = null;
  if (DATA?.base_params) DATA.base_params.base_da_addback = 0;
  if (typeof renderBistBacktestCard === 'function') renderBistBacktestCard(null);
  const sel = document.getElementById('selIndustryProfile');
  if (sel) sel.value = key;
  if (typeof onIndustryProfileChange === 'function') onIndustryProfileChange();
  if (typeof resetToBaselineScenario === 'function') resetToBaselineScenario();
  closeWelcomeModal();
}

function initWelcomeModal() {
  if (typeof window === 'undefined' || typeof document === 'undefined') return;
  openWelcomeModal();
}

if (typeof document !== 'undefined' && typeof document.addEventListener === 'function') {
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      closeSettingsDrawer();
      closeWelcomeModal();
    }
  });
}

function renderUserGuide() {
  const container = document.getElementById('tabViewGuide');
  if (!container) return;
  const doneCount = GUIDE_COMPLETED.length;
  const totalCount = GUIDE_STEPS.length;
  const pct = Math.round((doneCount / Math.max(totalCount, 1)) * 100);

  const stepsHtml = GUIDE_STEPS.map((step, idx) => {
    const isDone = GUIDE_COMPLETED.includes(idx);
    return `
      <div class="guide-step-card ${isDone ? 'done' : ''}">
        <div class="guide-step-head">
          <div class="guide-step-title-wrap">
            <span class="guide-step-num">${isDone ? '✓ ' : ''}${step.num}</span>
            <span class="guide-step-title">${step.title}</span>
            <span class="guide-step-tag">${step.tag}</span>
          </div>
          <div class="guide-step-actions">
            <button class="guide-check-btn ${isDone ? 'done' : ''}" onclick="toggleGuideStep(${idx})">${isDone ? '✓ Tamamlandı' : 'Adımı Tamamla'}</button>
            <button class="preset-btn active" onclick="openTerminalSection('${step.targetId}')">Modüle Git →</button>
          </div>
        </div>
        <p class="guide-step-summary">${step.summary}</p>
        <ul class="guide-step-bullets">
          ${step.bullets.map(b => `<li>${b}</li>`).join('')}
        </ul>
        <div class="guide-step-tip">${step.tip}</div>
      </div>`;
  }).join('');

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
        <span class="guide-progress-text" id="guideProgressText">${doneCount} / ${totalCount} adım tamamlandı (%${pct})</span>
        <div class="guide-progress-bar"><div class="guide-progress-fill" style="width:${pct}%;"></div></div>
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

    <div class="guide-steps-list">${stepsHtml}</div>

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
        <p>Katsayılar Newey-West (HAC) dirençli standart hatalar ve kesin Student-t testiyle tahmin edilir; p &gt; 0,10 değişkenler simülasyona sıfır ağırlıkla alınır. D&amp;A yalnızca EBIT ve KVK (%20–%25, isteğe bağlı VUK FGK %10 KKEG dahil) vergi kalkanını etkiler (OCF’den düşülmez); bilanço kur farkı ise aylık EBT akışından ayrı olarak çeyreklik net EBT’de izlenir.</p>
      </div>
    </div>
  `;
}

function buildBoardReportHtml() {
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
  const snap = DATA.summary?.latest_month_snapshot || {};
  const nowStr = new Date().toLocaleDateString('tr-TR', { year: 'numeric', month: 'long', day: 'numeric' });
  const prof = getActiveProfile();
  const basisLabel = ACCOUNTING_BASIS === 'tms29_vuk' ? 'TMS 29 / VUK Enflasyon Düzeltmeli' : 'Nominal (Tarihsel TL)';
  const srcName = DATA.summary?.company_data_source || prof.name;

  const diffCell = (v, suffix = '', invert = false) => {
    const good = invert ? v <= 0 : v >= 0;
    const cls = Math.abs(v) < 0.05 ? '' : (good ? 'bp-pos' : 'bp-neg');
    return `<td class="num ${cls}">${v > 0 ? '+' : ''}${fmt(v, 1)}${suffix}</td>`;
  };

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
  ].map(r => `<tr><td>${r[0]}</td><td class="num">${r[1]}</td><td class="num" style="font-weight:700;">${r[2]}</td>${r[3]}</tr>`).join('');

  const agentSummaryHtml = document.getElementById('agentSummaryBox')?.innerHTML || '';
  const actionRowsHtml = document.getElementById('actionPlanBody')?.innerHTML || '';
  const methHtml = document.getElementById('methodologyNote')?.innerHTML || '';

  let savedBlock = '';
  if (SAVED_SCENARIOS.length > 0) {
    const sRows = SAVED_SCENARIOS.slice(0, 6).map(s => {
      const m = s.metrics;
      const qEbt = m.quarterlyEbtAfterFx ?? m.netAfterFx ?? 0;
      return `<tr>
        <td><strong>${escapeHtml(s.name)}</strong></td>
        <td><span class="bp-pill bp-pill-${s.severity}">${s.severity}</span></td>
        <td class="num">${fmt(m.rev, 1)}</td>
        <td class="num">%${fmt(m.gmPct, 1)}</td>
        <td class="num">${fmt(m.ebitda, 1)}</td>
        <td class="num">${fmt(m.dso, 1)}</td>
        <td class="num ${m.ocf >= 0 ? 'bp-pos' : 'bp-neg'}">${fmt(m.ocf, 1)}</td>
        <td class="num ${qEbt >= 0 ? 'bp-pos' : 'bp-neg'}">${fmt(qEbt, 1)}</td>
      </tr>`;
    }).join('');
    savedBlock = `
      <div class="bp-section-title">Kayıtlı Senaryo Karşılaştırması</div>
      <table class="bp-table">
        <thead><tr><th>Senaryo</th><th>Risk</th><th class="num">Ciro</th><th class="num">Brüt Marj</th><th class="num">FAVÖK</th><th class="num">DSO</th><th class="num">OCF (M₺)</th><th class="num">Çeyrek EBT</th></tr></thead>
        <tbody>${sRows}</tbody>
      </table>`;
  }

  return `
    <div class="bp-header">
      <div>
        <h1 class="bp-title">MakroView — Yönetim Kurulu Stres Testi &amp; Nakit Raporu</h1>
        <p class="bp-sub">Senaryo: <strong>${escapeHtml(activeLabel)}</strong> · Sektör: <strong>${escapeHtml(prof.name)} (${escapeHtml(prof.badge)})</strong> · Baz: <strong>${basisLabel}</strong> · Kaynak: ${escapeHtml(srcName)}</p>
      </div>
      <div class="bp-meta">
        <div>Rapor Tarihi: <strong>${nowStr}</strong></div>
        <div>TCMB EVDS 3 Baz: USD ${fmt(snap.usd_try ?? 0, 2)} · Ticari Faiz %${fmt(snap.commercial_loan_rate_pct ?? DATA.base_params.base_loan_rate ?? 0, 1)}</div>
        <div style="margin-top:3px;">Risk Seviyesi: <span class="bp-pill bp-pill-${sev}">${sev}</span></div>
      </div>
    </div>

    <div class="bp-kpi-grid">
      <div class="bp-kpi">
        <div class="bp-kpi-lbl">Aylık Ciro</div>
        <div class="bp-kpi-val">${fmt(sim.rev, 1)} M₺</div>
        <div class="bp-kpi-sub">Baz: ${fmt(BASE_SIM.rev, 1)} M₺ · Hacim ${fmt(sim.vol, 0)} ton</div>
      </div>
      <div class="bp-kpi">
        <div class="bp-kpi-lbl">Brüt Marj / FAVÖK</div>
        <div class="bp-kpi-val">%${fmt(sim.gmPct, 1)}</div>
        <div class="bp-kpi-sub">FAVÖK: ${fmt(sim.ebitda, 1)} M₺ · EBIT: ${fmt(sim.ebit, 1)} M₺</div>
      </div>
      <div class="bp-kpi">
        <div class="bp-kpi-lbl">Aylık Nakit Akışı (OCF)</div>
        <div class="bp-kpi-val ${sim.ocf >= 0 ? 'bp-pos' : 'bp-neg'}">${fmt(sim.ocf, 1)} M₺</div>
        <div class="bp-kpi-sub">DSO: ${fmt(sim.dso, 1)} gün · NWC: ${fmt(sim.nwc, 0)} M₺</div>
      </div>
      <div class="bp-kpi">
        <div class="bp-kpi-lbl">Çeyreklik Net EBT (FX Dahil)</div>
        <div class="bp-kpi-val ${sim.quarterlyEbtAfterFx >= 0 ? 'bp-pos' : 'bp-neg'}">${fmt(sim.quarterlyEbtAfterFx, 1)} M₺</div>
        <div class="bp-kpi-sub">Aylık EBT: ${fmt(sim.ebt, 1)} M₺ · Kur Farkı: ${fmt(sim.fxBalanceImpact, 1)} M₺</div>
      </div>
    </div>

    <div class="bp-section-title">Aktif Makro Şok ve Bilanço / Hazine Varsayımları</div>
    <div class="bp-assump-grid">
      <div class="bp-box">
        <strong>Makro &amp; Ticari Şoklar:</strong><br/>
        Sepet Kur Şoku: <strong>${fx >= 0 ? '+' : ''}${fx}%</strong> · Ticari Kredi Faizi: <strong>${rate >= 0 ? '+' : ''}${rate} puan</strong><br/>
        Yİ-ÜFE Şoku: <strong>+${ppi}%</strong> · İç Piyasa Kur Geçişkenliği: <strong>%${pass}</strong> (Karma Efektif: <strong>%${fmt(sim.effectiveFxPassPct, 0)}</strong>)<br/>
        DSO Hedef Aksiyonu: <strong>${dsoCut} gün</strong> · Hacim Kaybı (Churn): <strong>-%${churn}</strong>
      </div>
      <div class="bp-box">
        <strong>Bilanço &amp; Hazine Profili:</strong><br/>
        Sektör: <strong>${escapeHtml(prof.name)}</strong> · Muhasebe: <strong>${basisLabel}</strong><br/>
        İthal Hammadde: <strong>%${Math.round(cfo.importShare * 100)}</strong> · İhracat (Doğal Hedge): <strong>%${Math.round(cfo.exportShare * 100)}</strong><br/>
        NWC Kredi Fonlama: <strong>%${Math.round(cfo.creditShare * 100)}</strong> (${cfo.nwcMonths} ay yayılım) · Aylık D&amp;A: <strong>${fmt(cfo.daMonthly, 1)} M₺</strong><br/>
        Açık FX: <strong>${fmt(cfo.openFxUsd, 1)} M$</strong> · Kur Hedge: <strong>%${Math.round(cfo.fxHedgeRatio * 100)}</strong> (Net Açık: <strong>${fmt(sim.netOpenFxUsd, 1)} M$</strong>) · Sabit Borç Faizi: <strong>${fmt(cfo.fixedDebtInt, 1)} M₺/ay</strong>
      </div>
    </div>

    <div class="bp-section-title">Aylık P&amp;L, Nakit Akışı ve Bilanço Kur Etkisi Tablosu</div>
    <table class="bp-table">
      <thead><tr><th>Finansal Metrik</th><th class="num">Baz Senaryo</th><th class="num">Stres Simülasyonu</th><th class="num">Baz Göre Fark</th></tr></thead>
      <tbody>${pnlRows}</tbody>
    </table>

    <div class="bp-page-break"></div>
    <div class="bp-header">
      <div>
        <h1 class="bp-title">CFO Karar Özeti &amp; Öncelikli Aksiyon Planı</h1>
        <p class="bp-sub">MakroView · ${escapeHtml(activeLabel)} · ${nowStr}</p>
      </div>
      <div class="bp-meta">Sayfa 2 / 2</div>
    </div>

    <div class="bp-section-title">Yönetici Değerlendirmesi</div>
    <div class="bp-box" style="margin-bottom:12px;">${agentSummaryHtml}</div>

    <div class="bp-section-title">Öncelikli Yönetim Aksiyon Planı</div>
    <table class="bp-table">
      <thead><tr><th>Öncelik</th><th>Sorumlu</th><th>Önerilen Aksiyon</th><th>Hedef Etki</th></tr></thead>
      <tbody>${actionRowsHtml}</tbody>
    </table>

    ${savedBlock}

    <div class="bp-footer">${methHtml}</div>
  `;
}

function printBoardReport() {
  const el = document.getElementById('boardPrintReport');
  if (el) el.innerHTML = buildBoardReportHtml();
  window.print();
}

const THEME_STORAGE_KEY = 'makroview_theme';

function applyTheme(theme, persist = true) {
  const mode = theme === 'dark' ? 'dark' : 'light';
  if (document.documentElement) {
    document.documentElement.setAttribute('data-theme', mode);
  }
  const btn = document.getElementById('btnThemeToggle');
  if (btn) {
    btn.setAttribute('aria-checked', mode === 'dark' ? 'true' : 'false');
    btn.classList.toggle('is-dark', mode === 'dark');
    btn.title = mode === 'dark' ? 'Açık Temaya Geç' : 'Koyu Temaya Geç';
  }
  if (persist) {
    try { localStorage.setItem(THEME_STORAGE_KEY, mode); } catch (_) {}
  }
}

function toggleTheme() {
  const cur = document.documentElement?.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
  applyTheme(cur === 'dark' ? 'light' : 'dark', true);
}

function initTheme() {
  let saved = 'light';
  try {
    const stored = localStorage.getItem(THEME_STORAGE_KEY);
    if (stored === 'dark' || stored === 'light') saved = stored;
  } catch (_) {}
  applyTheme(saved, false);
}

initTheme();
SAVED_SCENARIOS = loadStoredScenarios();
GUIDE_COMPLETED = loadGuideProgress();
initHeaderAndAgent();
populateBistDropdowns();
initDealDefaults();
initCsvDropZone();
renderLegend();
renderTrendChart();
onCfoParamChange();
recalcDeal();
renderSavedScenarios();
renderUserGuide();
initWelcomeModal();
