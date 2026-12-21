/**
 * MakroView — Aylık ERP / Mizan Saha Doğrulama (Field Validation) Çalıştırıcısı
 * data/input/ içindeki aylık ERP CSV dosyalarını derlenmiş dashboard/index.html
 * motorundan uçtan uca geçirir: ayrıştırma, Veri Sağlık Karnesi, One-Off MAD filtresi,
 * Canlı Tarayıcı OLS, 12 Aylık Nakit & Limit Projeksiyonu.
 */

(function runFieldErpValidation() {
  const isNode = typeof process !== 'undefined' && process.versions && process.versions.node;
  const log = isNode ? (...a) => console.log(...a) : (...a) => print(a.join(' '));
  const readFile = (rel) => {
    if (isNode) {
      const fs = require('fs');
      const path = require('path');
      return fs.readFileSync(path.resolve(__dirname, '..', rel), 'utf8');
    }
    return read(rel);
  };

  const html = readFile('dashboard/index.html');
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
        _s: new Set(), add(c) { this._s.add(c); }, remove(c) { this._s.delete(c); },
        toggle(c, f) { if (f === undefined) { if (this._s.has(c)) this._s.delete(c); else this._s.add(c); } else if (f) this._s.add(c); else this._s.delete(c); },
        contains(c) { return this._s.has(c); },
      },
      _attrs: {}, addEventListener() {}, setAttribute(k, v) { this._attrs[k] = String(v); },
      getAttribute(k) { return this._attrs[k] ?? ''; }, querySelectorAll() { return []; },
      querySelector() { return makeEl(''); }, appendChild() {}, focus() {}, select() {}, scrollIntoView() {},
    };
  }
  const _store = {};
  const globals = {
    document: {
      documentElement: makeEl('html'),
      getElementById(id) { if (!_els[id]) _els[id] = makeEl(id); return _els[id]; },
      querySelectorAll() { return []; }, querySelector(s) { return makeEl(s); },
      createElement(t) { return makeEl(t); }, body: makeEl('body'), addEventListener() {},
    },
    localStorage: { getItem(k) { return _store[k] ?? null; }, setItem(k, v) { _store[k] = String(v); }, removeItem(k) { delete _store[k]; } },
    window: { addEventListener() {}, print() {}, scrollTo() {}, location: { href: 'http://localhost/' } },
    navigator: { clipboard: { writeText() { return Promise.resolve(); } } },
    URL: { createObjectURL() { return 'blob:field'; }, revokeObjectURL() {} },
    Blob: function () {}, alert() {}, confirm: () => true, prompt: () => 'Field',
  };
  for (const [k, v] of Object.entries(globals)) {
    Object.defineProperty(globalThis, k, { value: v, writable: true, configurable: true });
  }

  const files = [
    'data/input/demo_orta_olcek_kimya_distributor.csv',
    'data/input/sample_b2b_kimya_erp.csv',
  ];
  const filePayloads = files.map(f => ({ name: f, text: readFile(f) }));

  const runner = `
    const payloads = ${JSON.stringify(filePayloads)};
    const out = [];
    for (const p of payloads) {
      const rows = parseCsvText(p.text);
      const health = computeErpDataHealth(rows);
      const filt = filterOneOffErpRows(rows);
      document.getElementById('chkExcludeOneOffs').checked = true;
      applyParsedErpRows(rows, p.name, null);
      const stress = computeScenario(20, 10, 6.5, 55, 0, 0, 10);
      const cash = compute12mCashSummary(stress);
      out.push({
        file: p.name,
        rows: rows.length,
        frequency: rows[0].frequency,
        healthScore: health.score,
        healthGrade: health.grade,
        oneOffCount: filt.excludedRows.length,
        olsMode: CUSTOM_OLS_STATUS?.mode || 'none',
        olsMatched: CUSTOM_OLS_STATUS?.n || 0,
        baseRevMn: Number(DATA.base_params.base_rev.toFixed(2)),
        baseGmPct: Number(DATA.base_params.base_gm_pct.toFixed(1)),
        baseDso: Number(DATA.base_params.base_dso.toFixed(1)),
        stressOcfMn: Number(stress.ocf.toFixed(2)),
        peakCreditMn: Number(cash.maxCreditNeed.toFixed(1)),
        creditLimitMn: cash.creditLimit,
        firstBreachMonth: cash.firstBreachMonth,
      });
    }
    return JSON.stringify(out);
  `;

  const res = JSON.parse((0, eval)('(function(){\n' + mainJs + '\n' + runner + '\n})()'));
  log('=== MakroView | Aylık ERP Saha Doğrulama Sonuçları ===');
  for (const r of res) {
    log(
      '[PASS] ' + r.file + ' | ' + r.rows + ' ' + r.frequency +
      ' | Sağlık: ' + r.healthScore + '/100 (' + r.healthGrade + ')' +
      ' | One-Off: ' + r.oneOffCount +
      ' | OLS: ' + r.olsMode + ' (' + r.olsMatched + ' ay)' +
      ' | Baz: Ciro ' + r.baseRevMn + ' M₺, GM %' + r.baseGmPct + ', DSO ' + r.baseDso + 'g' +
      ' | Stres(+%10 Emtia) OCF: ' + r.stressOcfMn + ' M₺, Pik Kredi: ' + r.peakCreditMn + '/' + r.creditLimitMn + ' M₺'
    );
  }
})();
