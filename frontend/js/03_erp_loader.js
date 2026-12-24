function buildSampleErpTableRows(limitMonths = 24) {
  const headers = ['Tarih', 'Satis_Hacmi_Ton', 'Ciro_TL', 'SMM_COGS_TL', 'Faaliyet_Giderleri_OPEX_TL', 'Ticari_Alacaklar_TL', 'Stoklar_TL', 'Ticari_Borclar_TL'];
  const src = (DATA.timeseries || []).slice(-limitMonths);
  const rows = src.map(r => {
    const rev = Math.round((r.revenue_mn_try || 150) * 1e6);
    const cogs = Math.round(rev * (1 - (r.gross_margin_pct || 23) / 100));
    const opex = Math.round(rev * Math.max(((r.gross_margin_pct || 23) - (r.ebitda_margin_pct || 8)) / 100, 0.08));
    const rec = Math.round((rev / 30) * (r.dso_days || 95));
    const inv = Math.round((cogs / 30) * 48);
    const pay = Math.round((cogs / 30) * 48);
    const vol = Math.round(rev / 110000);
    return [r.date.slice(0, 10), vol, rev, cogs, opex, rec, inv, pay];
  });
  return { headers, rows };
}

function downloadSampleCsv() {
  const { headers, rows } = buildSampleErpTableRows(48);
  const lines = [headers.join(';'), ...rows.map(r => r.join(';'))];
  const blob = new Blob(['\uFEFF' + lines.join('\n')], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'ornek_b2b_kimya_erp.csv';
  a.click();
  URL.revokeObjectURL(url);
  return { format: 'csv', filename: 'ornek_b2b_kimya_erp.csv', rowCount: rows.length };
}

function downloadSampleXlsx() {
  const { headers, rows } = buildSampleErpTableRows(24);
  if (typeof XLSX === 'undefined' || !XLSX.utils || typeof XLSX.writeFile !== 'function') {
    return downloadSampleCsv();
  }
  const wb = XLSX.utils.book_new();
  const dataAoA = [headers, ...rows];
  const wsData = XLSX.utils.aoa_to_sheet(dataAoA);
  wsData['!cols'] = [
    { wch: 13 }, { wch: 16 }, { wch: 18 }, { wch: 18 },
    { wch: 24 }, { wch: 20 }, { wch: 18 }, { wch: 20 },
  ];
  XLSX.utils.book_append_sheet(wb, wsData, 'Veri_Giris_Tablosu');

  const guideAoA = [
    ['MakroView — ERP Veri Giriş Taslağı ve Kullanım Talimatları', ''],
    ['', ''],
    ['1. Veri Gizliliği', 'Yüklediğiniz Excel/CSV dosyası hiçbir sunucuya gönderilmez; tüm finansal ve ekonometrik hesaplamalar yalnızca kendi tarayıcınızda çalışır.'],
    ['2. Zorunlu Kolonlar', 'Tarih, Ciro_TL, SMM_COGS_TL ve Faaliyet_Giderleri_OPEX_TL alanları zorunludur. En az 3 dönem (önerilen: 12-24 ay) veri girin.'],
    ['3. Opsiyonel Kolonlar', 'Satis_Hacmi_Ton, Ticari_Alacaklar_TL, Stoklar_TL ve Ticari_Borclar_TL girilirse DSO, DIO ve DPO otomatik hesaplanır.'],
    ['4. Para Birimi ve Ölçek', 'Tüm parasal değerleri tam TL (ör. 150000000) cinsinden girin; Bin TL veya Milyon TL karışımı kullanmayın.'],
    ['5. Veri Frekansı', 'Aylık (30 gün) veya Çeyreklik (90 gün) dönemler desteklenir; MakroView tarih aralığından frekansı otomatik algılar.'],
    ['6. TMS 29 / Enflasyon Muhasebesi', 'Tablolarınız TMS 29 / VUK enflasyon düzeltmeliyse yükleme sonrası Şirket Profili panelinden TMS 29 seçeneğini aktif edin.'],
    ['7. Farklı Kolon Adları', 'Logo, Mikro, SAP veya kendi Excel başlıklarınız farklıysa Kolon Eşleştirme penceresi otomatik açılır.'],
  ];
  const wsGuide = XLSX.utils.aoa_to_sheet(guideAoA);
  wsGuide['!cols'] = [{ wch: 30 }, { wch: 96 }];
  XLSX.utils.book_append_sheet(wb, wsGuide, 'Talimatlar_ve_Gizlilik');

  const filename = 'MakroView_Veri_Taslagi.xlsx';
  XLSX.writeFile(wb, filename);
  return { format: 'xlsx', filename, rowCount: rows.length, sheetNames: ['Veri_Giris_Tablosu', 'Talimatlar_ve_Gizlilik'] };
}

let PENDING_UPLOAD_TABLE = null;

const ERP_FIELD_DEFS = [
  { key: 'date', label: 'Tarih / Dönem', required: true, aliases: ['tarih', 'date', 'donem', 'ay', 'period', 'yil_ay', 'month'] },
  { key: 'rev', label: 'Aylık Ciro / Net Satışlar (TL)', required: true, aliases: ['ciro_tl', 'ciro', 'revenue_try', 'revenue', 'net_satislar_tl', 'net_satislar', 'hasilat', 'satis_geliri', 'brut_satislar'] },
  { key: 'cogs', label: 'SMM / COGS (TL)', required: true, aliases: ['smm_cogs_tl', 'cogs_try', 'smm_tl', 'smm', 'cogs', 'satilan_mal_maliyeti', 'satislarin_maliyeti', 'maliyet'] },
  { key: 'opex', label: 'Faaliyet Giderleri / OPEX (TL)', required: true, aliases: ['faaliyet_giderleri_opex_tl', 'opex_try', 'opex_tl', 'opex', 'faaliyet_giderleri', 'genel_yonetim_pazarlama'] },
  { key: 'vol', label: 'Satış Hacmi / Tonaj (Opsiyonel)', required: false, aliases: ['satis_hacmi_ton', 'sales_volume_ton', 'hacim_ton', 'tonaj', 'miktar', 'hacim', 'volume'] },
  { key: 'rec', label: 'Ticari Alacaklar (TL, Opsiyonel)', required: false, aliases: ['ticari_alacaklar_tl', 'receivables_try', 'alacaklar_tl', 'ticari_alacaklar', 'alacaklar', 'receivables'] },
  { key: 'inv', label: 'Stoklar (TL, Opsiyonel)', required: false, aliases: ['stoklar_tl', 'inventory_try', 'stok_tl', 'stoklar', 'stok', 'inventory'] },
  { key: 'pay', label: 'Ticari Borçlar (TL, Opsiyonel)', required: false, aliases: ['ticari_borclar_tl', 'payables_try', 'borclar_tl', 'ticari_borclar', 'borclar', 'payables'] },
];

function _normHeader(s) {
  return String(s ?? '').trim().toLowerCase()
    .replace(/ğ/g, 'g').replace(/ü/g, 'u').replace(/ş/g, 's')
    .replace(/ı/g, 'i').replace(/İ/g, 'i').replace(/ö/g, 'o').replace(/ç/g, 'c')
    .replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '');
}

function _parseSmartNumber(v) {
  if (typeof v === 'number') return isFinite(v) ? v : NaN;
  if (v === undefined || v === null) return NaN;
  let s = String(v).trim().replace(/^"|"$/g, '').replace(/[₺$€\s]/g, '');
  if (!s) return NaN;
  const hasComma = s.includes(',');
  const hasDot = s.includes('.');
  if (hasComma && hasDot) {
    // Son ayraç ondalık ayracıdır (1.234.567,89 -> TR; 1,234,567.89 -> US)
    if (s.lastIndexOf(',') > s.lastIndexOf('.')) {
      s = s.replace(/\./g, '').replace(',', '.');
    } else {
      s = s.replace(/,/g, '');
    }
  } else if (hasComma) {
    const parts = s.split(',');
    if (parts.length === 2 && parts[1].length <= 2) s = s.replace(',', '.');
    else s = s.replace(/,/g, '');
  } else if (hasDot) {
    const parts = s.split('.');
    if (parts.length > 2 || (parts.length === 2 && parts[1].length === 3 && parts[0].length <= 3)) {
      s = s.replace(/\./g, '');
    }
  }
  return Number(s);
}

function _parseSmartDate(v) {
  if (v instanceof Date && !isNaN(v.getTime())) {
    const y = v.getFullYear();
    const m = String(v.getMonth() + 1).padStart(2, '0');
    const d = String(v.getDate()).padStart(2, '0');
    return `${y}-${m}-${d}`;
  }
  if (typeof v === 'number' && v > 20000 && v < 80000) {
    // Excel seri tarihi (1899-12-30 baz)
    const dt = new Date(Math.round((v - 25569) * 86400 * 1000));
    if (!isNaN(dt.getTime())) {
      return `${dt.getUTCFullYear()}-${String(dt.getUTCMonth() + 1).padStart(2, '0')}-01`;
    }
  }
  const s = String(v ?? '').trim().replace(/^"|"$/g, '');
  if (!s) return '';
  let m = s.match(/^(\d{4})[-./](\d{1,2})(?:[-./](\d{1,2}))?$/);
  if (m) return `${m[1]}-${m[2].padStart(2, '0')}-${(m[3] || '01').padStart(2, '0')}`;
  m = s.match(/^(\d{1,2})[-./](\d{1,2})[-./](\d{4})$/);
  if (m) return `${m[3]}-${m[2].padStart(2, '0')}-${m[1].padStart(2, '0')}`;
  m = s.match(/^(\d{1,2})[-./](\d{4})$/);
  if (m) return `${m[2]}-${m[1].padStart(2, '0')}-01`;
  // Türkçe ay adları ("Ocak 2025", "Şub 2025" vb.)
  const trMonths = { oca: '01', sub: '02', mar: '03', nis: '04', may: '05', haz: '06', tem: '07', agu: '08', eyl: '09', eki: '10', kas: '11', ara: '12' };
  const norm = _normHeader(s);
  const ymMatch = norm.match(/([a-z]{3})[a-z]*_?(\d{4})/) || norm.match(/(\d{4})_?([a-z]{3})/);
  if (ymMatch) {
    const monKey = isNaN(Number(ymMatch[1])) ? ymMatch[1] : ymMatch[2];
    const yr = isNaN(Number(ymMatch[1])) ? ymMatch[2] : ymMatch[1];
    if (trMonths[monKey]) return `${yr}-${trMonths[monKey]}-01`;
  }
  return s;
}

function autoDetectColumns(headers) {
  const normHeaders = headers.map(_normHeader);
  const map = {};
  ERP_FIELD_DEFS.forEach(def => {
    let idx = normHeaders.findIndex(h => def.aliases.includes(h));
    if (idx < 0) {
      idx = normHeaders.findIndex(h => def.aliases.some(a => a.length >= 3 && (h.includes(a) || a.includes(h))));
    }
    map[def.key] = idx;
  });
  return map;
}

let ERP_FREQUENCY = 'auto';
let ACTIVE_ERP_FREQUENCY = 'monthly';
let ACTIVE_BIST_TICKER = null;

function setErpFrequency(mode) {
  ERP_FREQUENCY = (mode === 'quarterly' || mode === 'monthly') ? mode : 'auto';
  document.getElementById('btnFreqAuto')?.classList.toggle('active', ERP_FREQUENCY === 'auto');
  document.getElementById('btnFreqMonthly')?.classList.toggle('active', ERP_FREQUENCY === 'monthly');
  document.getElementById('btnFreqQuarterly')?.classList.toggle('active', ERP_FREQUENCY === 'quarterly');
  if (PENDING_UPLOAD_TABLE && IS_CUSTOM_COMPANY) {
    applyMappedTable();
  }
}

function detectErpFrequency(dates) {
  const ts = [...new Set(dates)]
    .map(d => Date.parse(String(d).slice(0, 10)))
    .filter(t => isFinite(t))
    .sort((a, b) => a - b);
  if (ts.length < 2) return 'monthly';
  const gaps = [];
  for (let i = 1; i < ts.length; i++) {
    const diffDays = (ts[i] - ts[i - 1]) / 86400000;
    if (diffDays > 0) gaps.push(diffDays);
  }
  if (!gaps.length) return 'monthly';
  gaps.sort((a, b) => a - b);
  const mid = Math.floor(gaps.length / 2);
  const medGap = gaps.length % 2 ? gaps[mid] : (gaps[mid - 1] + gaps[mid]) / 2;
  return medGap >= 75 ? 'quarterly' : 'monthly';
}

function parseRowsWithMapping(rawRows, colMap, freqOverride = null) {
  if (colMap.date < 0 || colMap.rev < 0 || colMap.cogs < 0 || colMap.opex < 0) {
    throw new Error('Zorunlu kolonlar eşleşmedi: Tarih, Ciro, SMM/COGS ve OPEX kolonlarını seçin.');
  }
  const rawItems = [];
  for (let i = 0; i < rawRows.length; i++) {
    const parts = rawRows[i];
    if (!parts || parts.length === 0) continue;
    const dStr = _parseSmartDate(parts[colMap.date]);
    const revRaw = _parseSmartNumber(parts[colMap.rev]);
    const cogsRaw = _parseSmartNumber(parts[colMap.cogs]);
    const opexRaw = _parseSmartNumber(parts[colMap.opex]);
    if (!dStr || isNaN(revRaw) || revRaw <= 0 || isNaN(cogsRaw) || isNaN(opexRaw)) continue;
    rawItems.push({
      dStr, revRaw, cogsRaw, opexRaw,
      volRaw: colMap.vol >= 0 ? _parseSmartNumber(parts[colMap.vol]) : NaN,
      recRaw: colMap.rec >= 0 ? _parseSmartNumber(parts[colMap.rec]) : NaN,
      invRaw: colMap.inv >= 0 ? _parseSmartNumber(parts[colMap.inv]) : NaN,
      payRaw: colMap.pay >= 0 ? _parseSmartNumber(parts[colMap.pay]) : NaN,
    });
  }
  if (rawItems.length < 3) throw new Error('Geçerli en az 3 dönemlik veri satırı bulunamadı. Kolon eşleştirmesini kontrol edin.');
  const mode = freqOverride || ERP_FREQUENCY;
  const resolvedFreq = mode === 'auto' ? detectErpFrequency(rawItems.map(x => x.dStr)) : mode;
  const dayMult = resolvedFreq === 'quarterly' ? 90 : 30;
  const pnlDiv = resolvedFreq === 'quarterly' ? 3 : 1;
  ACTIVE_ERP_FREQUENCY = resolvedFreq;

  return rawItems.map(it => {
    const vol = (!isNaN(it.volRaw) && it.volRaw > 0 ? it.volRaw : it.revRaw / 50000) / pnlDiv;
    const rec = !isNaN(it.recRaw) && it.recRaw >= 0 ? it.recRaw : (it.revRaw / dayMult) * 90;
    const inv = !isNaN(it.invRaw) && it.invRaw >= 0 ? it.invRaw : (it.cogsRaw / dayMult) * 48;
    const pay = !isNaN(it.payRaw) && it.payRaw >= 0 ? it.payRaw : (it.cogsRaw / dayMult) * 52;
    const gpRaw = it.revRaw - it.cogsRaw;
    const ebitdaRaw = gpRaw - it.opexRaw;
    return {
      date: it.dStr,
      frequency: resolvedFreq,
      dayMultiplier: dayMult,
      rawRev: it.revRaw,
      rev: it.revRaw / pnlDiv,
      cogs: it.cogsRaw / pnlDiv,
      opex: it.opexRaw / pnlDiv,
      vol, rec, inv, pay,
      gmPct: (gpRaw / it.revRaw) * 100,
      ebitdaPct: (ebitdaRaw / it.revRaw) * 100,
      dso: Math.min(Math.max((rec / it.revRaw) * dayMult, 5), 365),
      dio: Math.min(Math.max((inv / Math.max(it.cogsRaw, 1)) * dayMult, 0), 365),
      dpo: Math.min(Math.max((pay / Math.max(it.cogsRaw, 1)) * dayMult, 0), 365),
    };
  });
}

function _splitCsvLine(line, sep) {
  const out = [];
  let cur = '';
  let inQuotes = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (ch === '"') {
      if (inQuotes && line[i + 1] === '"') { cur += '"'; i++; }
      else inQuotes = !inQuotes;
    } else if (ch === sep && !inQuotes) {
      out.push(cur.trim());
      cur = '';
    } else {
      cur += ch;
    }
  }
  out.push(cur.trim());
  return out;
}

function extractCsvTable(text, fileName) {
  const clean = text.replace(/^\uFEFF/, '').trim();
  const rawLines = clean.split(/\r?\n/).filter(l => l.trim().length > 0);
  if (rawLines.length < 4) throw new Error('CSV dosyasında en az 3 aylık veri satırı olmalıdır.');
  const sep = (rawLines[0].split(';').length > rawLines[0].split(',').length) ? ';' : ',';
  const headers = _splitCsvLine(rawLines[0], sep).map(h => h.replace(/^"|"$/g, ''));
  const rows = rawLines.slice(1).map(l => _splitCsvLine(l, sep).map(c => c.replace(/^"|"$/g, '')));
  return { headers, rows, fileName, sheetName: null };
}

function extractExcelTable(arrayBuffer, fileName) {
  if (typeof XLSX === 'undefined') {
    throw new Error('Excel okuyucu (SheetJS) yüklenemedi. İnternet bağlantınızı kontrol edin veya dosyanızı CSV olarak yükleyin.');
  }
  const wb = XLSX.read(arrayBuffer, { type: 'array', cellDates: true });
  if (!wb.SheetNames || wb.SheetNames.length === 0) throw new Error('Excel dosyasında sayfa bulunamadı.');
  let bestSheet = wb.SheetNames[0];
  let bestAoA = [];
  for (const sn of wb.SheetNames) {
    const aoa = XLSX.utils.sheet_to_json(wb.Sheets[sn], { header: 1, raw: true, defval: '' });
    const nonEmpty = aoa.filter(r => r.some(c => String(c ?? '').trim() !== ''));
    if (nonEmpty.length > bestAoA.length) {
      bestSheet = sn;
      bestAoA = nonEmpty;
    }
  }
  if (bestAoA.length < 4) throw new Error('Excel sayfasında en az 3 aylık veri satırı bulunamadı.');
  // Başlık satırını bul (en az 3 metin hücresi içeren ilk satır)
  let headerRowIdx = 0;
  for (let i = 0; i < Math.min(bestAoA.length, 10); i++) {
    const strCount = bestAoA[i].filter(c => typeof c === 'string' && c.trim().length > 0).length;
    if (strCount >= 3) { headerRowIdx = i; break; }
  }
  const headers = bestAoA[headerRowIdx].map((h, idx) => String(h ?? '').trim() || `Kolon_${idx + 1}`);
  const rows = bestAoA.slice(headerRowIdx + 1).filter(r => r.some(c => String(c ?? '').trim() !== ''));
  return { headers, rows, fileName, sheetName: bestSheet };
}

function openColMapper(tableObj, detectedMap, reasonText = '') {
  PENDING_UPLOAD_TABLE = tableObj;
  const box = document.getElementById('colMapperBox');
  const titleEl = document.getElementById('colMapperTitle');
  const subEl = document.getElementById('colMapperSub');
  const gridEl = document.getElementById('colMapperGrid');
  const prevEl = document.getElementById('colMapperPreview');
  const btnEl = document.getElementById('btnToggleMapper');
  if (btnEl) btnEl.style.display = 'inline-block';
  if (!box || !gridEl || !prevEl) return;

  const sheetInfo = tableObj.sheetName ? ` · Sayfa: ${tableObj.sheetName}` : '';
  if (titleEl) titleEl.textContent = `Kolon Eşleştirme — ${tableObj.fileName}${sheetInfo} (${tableObj.rows.length} satır)`;
  if (subEl) subEl.textContent = reasonText || 'Otomatik eşleştirilen kolonları kontrol edin veya Logo/Mikro/SAP başlıklarınıza göre güncelleyin.';

  const optionsHtml = (selectedIdx) => {
    let opts = `<option value="-1" ${selectedIdx < 0 ? 'selected' : ''}>— Eşleştirilmedi —</option>`;
    tableObj.headers.forEach((h, idx) => {
      opts += `<option value="${idx}" ${idx === selectedIdx ? 'selected' : ''}>${escapeHtml(h)}</option>`;
    });
    return opts;
  };

  gridEl.innerHTML = ERP_FIELD_DEFS.map(def => `
    <div class="col-mapper-field">
      <label>${def.label} ${def.required ? '<span class="req">*</span>' : ''}</label>
      <select id="mapCol_${def.key}">${optionsHtml(detectedMap[def.key] ?? -1)}</select>
    </div>
  `).join('');

  const sampleRows = tableObj.rows.slice(0, 3);
  const headHtml = tableObj.headers.slice(0, 10).map(h => `<th>${escapeHtml(h)}</th>`).join('');
  const bodyHtml = sampleRows.map(r => `<tr>${tableObj.headers.slice(0, 10).map((_, idx) => `<td>${escapeHtml(String(r[idx] ?? '').slice(0, 24))}</td>`).join('')}</tr>`).join('');
  prevEl.innerHTML = `<table><thead><tr>${headHtml}</tr></thead><tbody>${bodyHtml}</tbody></table>`;
  box.classList.add('open');
  if (reasonText && typeof openSettingsDrawer === 'function') {
    openSettingsDrawer();
  }
}

function closeColMapper() {
  document.getElementById('colMapperBox')?.classList.remove('open');
}

function toggleColMapper() {
  if (!PENDING_UPLOAD_TABLE) return;
  const box = document.getElementById('colMapperBox');
  if (!box) return;
  if (box.classList.contains('open')) box.classList.remove('open');
  else box.classList.add('open');
}

function applyMappedTable() {
  const statusEl = document.getElementById('csvUploadStatus');
  if (!PENDING_UPLOAD_TABLE) return;
  try {
    const colMap = {};
    ERP_FIELD_DEFS.forEach(def => {
      colMap[def.key] = Number(document.getElementById(`mapCol_${def.key}`)?.value ?? -1);
    });
    const parsedRows = parseRowsWithMapping(PENDING_UPLOAD_TABLE.rows, colMap);
    applyParsedErpRows(parsedRows, PENDING_UPLOAD_TABLE.fileName, PENDING_UPLOAD_TABLE.sheetName);
    closeColMapper();
  } catch (err) {
    if (statusEl) statusEl.innerHTML = `<span class="neg"><strong>Hata:</strong> ${err.message}</span>`;
  }
}

function parseCsvText(text) {
  const tbl = extractCsvTable(text, 'csv');
  const map = autoDetectColumns(tbl.headers);
  return parseRowsWithMapping(tbl.rows, map);
}


let LAST_ERP_HEALTH = null;

function _median(arr) {
  if (!arr.length) return 0;
  const s = [...arr].sort((a, b) => a - b);
  const mid = Math.floor(s.length / 2);
  return s.length % 2 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
}

function computeErpDataHealth(rows) {
  const sorted = [...rows].sort((a, b) => String(a.date).localeCompare(String(b.date)));
  const isQuarterly = (sorted[0]?.frequency === 'quarterly') || detectErpFrequency(sorted.map(r => r.date)) === 'quarterly';
  const stepMonths = isQuarterly ? 3 : 1;
  const unitLbl = isQuarterly ? 'çeyrek' : 'ay';
  const yms = sorted.map(r => String(r.date).slice(0, 7)).filter(ym => /^\d{4}-\d{2}$/.test(ym));
  const seen = new Set();
  const duplicateMonths = [];
  yms.forEach(ym => {
    if (seen.has(ym)) duplicateMonths.push(ym);
    else seen.add(ym);
  });
  const uniqueYms = [...seen].sort();
  const missingMonths = [];
  if (uniqueYms.length >= 2) {
    const [sy, sm] = uniqueYms[0].split('-').map(Number);
    const [ey, em] = uniqueYms[uniqueYms.length - 1].split('-').map(Number);
    let y = sy, m = sm;
    let guard = 0;
    while ((y < ey || (y === ey && m <= em)) && guard < 240) {
      const cur = `${y}-${String(m).padStart(2, '0')}`;
      if (!seen.has(cur)) missingMonths.push(cur);
      m += stepMonths;
      while (m > 12) { m -= 12; y++; }
      guard++;
    }
  }

  const scaleJumps = [];
  for (let i = 1; i < sorted.length; i++) {
    const prevRev = sorted[i - 1].rev;
    const curRev = sorted[i].rev;
    if (prevRev > 0 && curRev > 0) {
      const ratio = curRev / prevRev;
      if (ratio >= 8.0 || ratio <= 0.125) {
        scaleJumps.push({ date: sorted[i].date.slice(0, 7), ratio: Number(ratio.toFixed(2)) });
      }
    }
  }
  const maxRev = Math.max(...sorted.map(r => r.rev));
  const tinyUnitWarning = maxRev < 50000;

  const revs = sorted.map(r => r.rev);
  const medRev = _median(revs);
  const madRev = _median(revs.map(v => Math.abs(v - medRev))) || (medRev * 0.15) || 1;
  const outliers = [];
  sorted.forEach(r => {
    const ym = r.date.slice(0, 7);
    const robustZ = Math.abs(r.rev - medRev) / (1.4826 * madRev);
    if (robustZ > 3.5) {
      outliers.push({ date: ym, metric: 'Ciro', detail: `${ym}: Ciro medyanın ${(r.rev / Math.max(medRev, 1)).toFixed(1)}x katı` });
    }
    if (r.gmPct <= 0 || r.gmPct > 85) {
      outliers.push({ date: ym, metric: 'Brüt Marj', detail: `${ym}: Brüt marj %${fmt(r.gmPct, 1)}` });
    }
    if (r.dso > 210) {
      outliers.push({ date: ym, metric: 'DSO', detail: `${ym}: DSO ${fmt(r.dso, 0)} gün` });
    }
  });

  const meanRev = revs.reduce((s, v) => s + v, 0) / Math.max(revs.length, 1);
  const stdRev = Math.sqrt(revs.reduce((s, v) => s + Math.pow(v - meanRev, 2), 0) / Math.max(revs.length, 1));
  const cvRev = meanRev > 0 ? stdRev / meanRev : 0;
  const minSample = isQuarterly ? 4 : 12;
  const shortSample = sorted.length < minSample;
  const highVolatility = cvRev > 0.65;

  let score = 100;
  if (missingMonths.length > 0) score -= Math.min(missingMonths.length * 6, 24);
  if (duplicateMonths.length > 0) score -= Math.min(duplicateMonths.length * 5, 15);
  if (scaleJumps.length > 0) score -= Math.min(scaleJumps.length * 22, 35);
  if (tinyUnitWarning) score -= 20;
  if (outliers.length > 0) score -= Math.min(outliers.length * 6, 20);
  if (shortSample) score -= 12;
  if (highVolatility) score -= 10;
  score = Math.max(Math.min(Math.round(score), 100), 10);

  const grade = score >= 80 ? 'SAĞLIKLI' : (score >= 55 ? 'DİKKAT' : 'KRİTİK');
  const checks = [
    {
      label: isQuarterly ? 'Eksik / Yinelenen Çeyrek' : 'Eksik / Yinelenen Ay',
      status: (missingMonths.length === 0 && duplicateMonths.length === 0) ? 'ok' : (missingMonths.length <= 2 && duplicateMonths.length === 0 ? 'warn' : 'bad'),
      detail: (missingMonths.length === 0 && duplicateMonths.length === 0)
        ? `${uniqueYms.length} ardışık ${unitLbl} tam (${uniqueYms[0] || ''} – ${uniqueYms[uniqueYms.length - 1] || ''})`
        : `${missingMonths.length ? `${missingMonths.length} eksik ${unitLbl} (${missingMonths.slice(0, 3).join(', ')}${missingMonths.length > 3 ? '…' : ''})` : ''}${missingMonths.length && duplicateMonths.length ? ' · ' : ''}${duplicateMonths.length ? `${duplicateMonths.length} tekrar eden ${unitLbl}` : ''}`,
    },
    {
      label: 'Birim / Ölçek Tutarlılığı',
      status: (scaleJumps.length === 0 && !tinyUnitWarning) ? 'ok' : 'bad',
      detail: scaleJumps.length > 0
        ? `${scaleJumps.length} ani ölçek sıçraması (${scaleJumps.slice(0, 2).map(j => `${j.date}: ${j.ratio}x`).join(', ')}) — Bin TL / M TL karışmış olabilir`
        : (tinyUnitWarning ? 'Ciro değerleri 50 bin TL altında — veriyi TL cinsinden girin' : `Dönemler arası ölçek tutarlı (${isQuarterly ? 'Çeyreklik 90g → Aylık run-rate /3' : 'Aylık 30g TL bazında'})`),
    },
    {
      label: 'Aykırı Değer (Outlier)',
      status: outliers.length === 0 ? 'ok' : (outliers.length <= 2 ? 'warn' : 'bad'),
      detail: outliers.length === 0
        ? 'Ciro, brüt marj ve DSO serilerinde uç aykırı değer yok'
        : `${outliers.length} uyarı (${outliers.slice(0, 2).map(o => o.detail).join(' · ')})`,
    },
    {
      label: 'Mevsimsellik & Örneklem',
      status: (!shortSample && !highVolatility) ? 'ok' : 'warn',
      detail: shortSample
        ? `${sorted.length} ${unitLbl} (<${minSample} ${unitLbl}) — tam mevsimsellik için en az ${minSample} ${unitLbl} önerilir`
        : (highVolatility ? `Yüksek ciro oynaklığı (CV=${fmt(cvRev, 2)}) — mevsimsellik dağılımı bozulmuş olabilir` : `${sorted.length} ${unitLbl} dönemi yeterli (CV=${fmt(cvRev, 2)})`),
    },
  ];

  return { score, grade, frequency: isQuarterly ? 'quarterly' : 'monthly', rowCount: sorted.length, missingMonths, duplicateMonths, scaleJumps, tinyUnitWarning, outliers, cvRev, shortSample, checks };
}

function renderErpHealthCard(health) {
  const el = document.getElementById('erpHealthCard');
  if (!el) return;
  if (!health) {
    el.style.display = 'none';
    el.innerHTML = '';
    return;
  }
  const pillCls = health.grade === 'SAĞLIKLI' ? 'pill-DÜŞÜK' : (health.grade === 'DİKKAT' ? 'pill-YÜKSEK' : 'pill-KRİTİK');
  const itemsHtml = health.checks.map(c => {
    const dotCls = c.status === 'ok' ? 'pos' : (c.status === 'warn' ? 'warn' : 'neg');
    const mark = c.status === 'ok' ? '●' : (c.status === 'warn' ? '▲' : '✕');
    return `
      <div class="erp-health-item">
        <div class="erp-health-lbl"><span class="${dotCls}">${mark}</span> ${escapeHtml(c.label)}</div>
        <div class="erp-health-val">${escapeHtml(c.detail)}</div>
      </div>`;
  }).join('');
  el.style.display = 'block';
  el.innerHTML = `
    <div class="erp-health-head">
      <span><strong>ERP Veri Sağlık Karnesi</strong> (${health.rowCount} satır denetlendi)</span>
      <span class="pill ${pillCls}">${health.grade} · ${health.score}/100</span>
    </div>
    <div class="erp-health-grid">${itemsHtml}</div>
  `;
}

function filterOneOffErpRows(rows) {
  if (!rows || rows.length < 4) return { cleanRows: rows || [], excludedRows: [] };
  const ebs = rows.map(r => Number(r.ebitdaPct)).filter(v => isFinite(v));
  const med = _median(ebs);
  const mad = _median(ebs.map(v => Math.abs(v - med)));
  const thresh = Math.max(3.0 * 1.4826 * mad, 5.0);
  const cleanRows = [];
  const excludedRows = [];
  rows.forEach(r => {
    if (isFinite(r.ebitdaPct) && Math.abs(r.ebitdaPct - med) > thresh) excludedRows.push(r);
    else cleanRows.push(r);
  });
  if (cleanRows.length < 3) return { cleanRows: rows, excludedRows: [] };
  return { cleanRows, excludedRows };
}

function _setScaledSlider(sliderId, numId, value, defaultMax, defaultStep) {
  const sl = document.getElementById(sliderId);
  const num = numId ? document.getElementById(numId) : null;
  let maxVal = defaultMax;
  let stepVal = defaultStep;
  if (value > defaultMax * 0.75) {
    const rawMax = value * 2.5;
    const mag = Math.pow(10, Math.max(Math.floor(Math.log10(Math.max(rawMax, 1))) - 2, 0));
    stepVal = Math.max(defaultStep, mag);
    maxVal = Math.ceil(rawMax / stepVal) * stepVal;
  }
  if (sl) {
    sl.max = String(maxVal);
    sl.step = String(stepVal);
    sl.value = String(value);
  }
  if (num) {
    num.max = String(maxVal);
    num.step = String(stepVal);
    num.value = String(value);
  }
}

function onOneOffFilterToggle() {
  if (LAST_PARSED_ERP_ROWS && LAST_PARSED_ERP_META) {
    applyParsedErpRows(LAST_PARSED_ERP_ROWS, LAST_PARSED_ERP_META.fileName, LAST_PARSED_ERP_META.sheetName, LAST_PARSED_ERP_META.opts || {});
  }
}

function applyParsedErpRows(rows, fileName, sheetName = null, opts = {}) {
  const statusEl = document.getElementById('csvUploadStatus');
  LAST_PARSED_ERP_ROWS = rows;
  LAST_PARSED_ERP_META = { fileName, sheetName, opts };
  LAST_ERP_HEALTH = computeErpDataHealth(rows);
  renderErpHealthCard(LAST_ERP_HEALTH);
  const excludeOneOffs = Boolean(document.getElementById('chkExcludeOneOffs')?.checked);
  const filtered = excludeOneOffs ? filterOneOffErpRows(rows) : { cleanRows: rows, excludedRows: [] };
  const activeRows = filtered.cleanRows;
  const recent = activeRows.slice(-3);
  const avg = (arr, fn) => arr.reduce((s, r) => s + fn(r), 0) / arr.length;
  DATA.base_params.base_rev = avg(recent, r => r.rev) / 1e6;
  DATA.base_params.base_cogs = avg(recent, r => r.cogs) / 1e6;
  DATA.base_params.base_opex = avg(recent, r => r.opex) / 1e6;
  DATA.base_params.base_gm_pct = avg(recent, r => r.gmPct);
  DATA.base_params.base_dso = avg(recent, r => r.dso);
  DATA.base_params.base_dio = avg(recent, r => r.dio);
  DATA.base_params.base_dpo = avg(recent, r => r.dpo);
  DATA.base_params.base_vol = avg(recent, r => r.vol);
  DATA.base_params.base_da_addback = Math.max(Number(opts.daAddbackMonthlyMn) || 0.0, 0.0);

  const byYm = new Map(rows.map(r => [r.date.slice(0, 7), r]));
  DATA.timeseries.forEach(tsRow => {
    const match = byYm.get(tsRow.date.slice(0, 7));
    if (match) {
      tsRow.gross_margin_pct = Number(match.gmPct.toFixed(2));
      tsRow.ebitda_margin_pct = Number(match.ebitdaPct.toFixed(2));
      tsRow.dso_days = Number(match.dso.toFixed(1));
      tsRow.revenue_mn_try = Number((match.rev / 1e6).toFixed(2));
    }
  });

  DATA.summary.company_data_source = `tarayici_erp:${fileName}`;
  IS_CUSTOM_COMPANY = true;
  CUSTOM_ROW_COUNT = rows.length;

  // Şirket ciro ve NWC ölçeğine göre bilanço, D&A, kredi limiti ve teklif parametre çubuklarını uyarla
  // KOBİ ölçeğinde varsayılan slider aralıkları korunur; büyük BIST/kurumsal şirketlerde tavan dinamik genişler
  const revScale = Math.max(DATA.base_params.base_rev / DEFAULT_BASE_REV, 0.15);
  const roundNice = (v, baseUnit) => {
    if (v >= 10000) return Math.round(v / 500) * 500;
    if (v >= 2000) return Math.round(v / 100) * 100;
    return Math.round(v / baseUnit) * baseUnit;
  };
  const scaledOpenFx = Math.max(Math.round((5.0 * revScale) * 2) / 2, 0.5);
  const scaledDa = Math.max(Math.round((DATA.base_params.base_rev * 0.02) * 2) / 2, 0.5);
  const scaledInitCash = Math.max(roundNice(50 * revScale, 5), 5);
  const scaledDebtRepay = Math.max(roundNice(8 * revScale, 1), 1);
  const scaledDealAmt = Math.max(Math.round((10 * revScale) * 2) / 2, 1);
  const scaledDealCustLimit = Math.max(roundNice(scaledDealAmt * 2.5, 5), 25);

  const baseRec = (DATA.base_params.base_rev / 30.0) * DATA.base_params.base_dso;
  const baseInv = (DATA.base_params.base_cogs / 30.0) * DATA.base_params.base_dio;
  const basePay = (DATA.base_params.base_cogs / 30.0) * DATA.base_params.base_dpo;
  const estBaseNwc = baseRec + baseInv - basePay;
  const cfoCreditShare = Number(document.getElementById('slCreditShare')?.value ?? 55) / 100.0;
  const estCreditNeed = Math.max(estBaseNwc * cfoCreditShare, 0);
  const baseEbitdaEst = DATA.base_params.base_rev - DATA.base_params.base_cogs - DATA.base_params.base_opex + DATA.base_params.base_da_addback;
  const baseLoanRateEst = Math.max(DATA.base_params.base_loan_rate || 45, 10) / 100.0 / 12.0;
  const baseMonthlyNetEst = baseEbitdaEst - (estCreditNeed * baseLoanRateEst) - scaledDebtRepay;
  const estAnnualCashDrain = Math.max((-baseMonthlyNetEst) * 12 - scaledInitCash, 0);
  const rawCreditLim = Math.max(450 * revScale, (estCreditNeed + estAnnualCashDrain) * 1.45, 100);
  const scaledCreditLim = Math.max(roundNice(rawCreditLim, 25), 100);

  ACTIVE_DEFAULT_OPEN_FX = scaledOpenFx;
  ACTIVE_DEFAULT_DA = scaledDa;
  DATA.base_params.base_da = scaledDa;
  _setScaledSlider('slOpenFx', null, scaledOpenFx, 25, 0.5);
  _setScaledSlider('slDa', null, scaledDa, 20, 0.5);
  _setScaledSlider('slCreditLimit', 'numCreditLimit', scaledCreditLim, 1200, 25);
  _setScaledSlider('slInitCash', 'numInitCash', scaledInitCash, 300, 5);
  _setScaledSlider('slDebtRepay', 'numDebtRepay', scaledDebtRepay, 50, 1);
  _setScaledSlider('slDealAmt', 'numDealAmt', scaledDealAmt, 50, 0.5);
  _setScaledSlider('slDealCustLimit', 'numDealCustLimit', scaledDealCustLimit, 100, 1);

  const olsNote = reestimateCustomOls(activeRows);
  const sheetTxt = sheetName ? ` [${sheetName}]` : '';
  const isQ = rows[0]?.frequency === 'quarterly';
  const freqTag = isQ ? `${rows.length} çeyrek (90g → aylık /3)` : `${rows.length} ay (30g)`;
  const oneOffTag = filtered.excludedRows.length > 0 ? ` · ${filtered.excludedRows.length} one-off dönem dışlandı` : '';
  if (statusEl) {
    statusEl.innerHTML = `<span class="pos"><strong>Yüklendi:</strong> ${escapeHtml(fileName)}${escapeHtml(sheetTxt)} (${freqTag}${oneOffTag} · Aylık Run-Rate Ciro ${fmt(DATA.base_params.base_rev, 1)} M₺ · Brüt Marj %${fmt(DATA.base_params.base_gm_pct, 1)} · DSO ${fmt(DATA.base_params.base_dso, 1)} gün · D&amp;A ${fmt(scaledDa, 1)} M₺, kredi limiti ${scaledCreditLim} M₺${olsNote})</span>`;
  }

  if (typeof exitUploadEmptyState === 'function') exitUploadEmptyState(false);
  initHeaderAndAgent();
  initDealDefaults();
  renderTrendChart();
  onCfoParamChange();
  recalcDeal();
  if (typeof resetToBaselineScenario === 'function') resetToBaselineScenario();
}

function renderBistBacktestCard(comp) {
  const el = document.getElementById('bistBacktestCard');
  if (!el) return;
  if (!comp) {
    el.style.display = 'none';
    el.innerHTML = '';
    return;
  }
  const m = comp.backtest_metrics || {};
  const basisBadge = comp.accounting_basis === 'tms29_vuk'
    ? '<span class="pill pill-YÜKSEK">TMS 29 Aktif</span>'
    : '<span class="pill pill-ORTA">Nominal (Döviz Fonksiyonel)</span>';
  const oneOffNote = (m.one_off_quarters_detected || 0) > 0
    ? ` · <strong>One-Off Filtreli FAVÖK MAE:</strong> ${fmt(m.ebitda_margin_mae_clean_pp ?? m.ebitda_margin_mae_pp ?? 0, 2)} p (${escapeHtml((m.one_off_quarters || []).join(', '))} dışlandı)`
    : '';
  el.style.display = 'block';
  el.innerHTML = `
    <div class="bist-bt-head">
      <span><strong>${escapeHtml(comp.ticker)}</strong> — ${escapeHtml(comp.name)} (${escapeHtml(comp.sector_label)})</span>
      ${basisBadge}
    </div>
    <div class="bist-metric-grid">
      <div class="bist-metric"><div class="bist-metric-lbl">Brüt Marj MAE</div><div class="bist-metric-val">${fmt(m.gross_margin_mae_pp ?? 0, 2)} p</div></div>
      <div class="bist-metric"><div class="bist-metric-lbl">FAVÖK MAE</div><div class="bist-metric-val">${fmt(m.ebitda_margin_mae_pp ?? 0, 2)} p</div></div>
      <div class="bist-metric"><div class="bist-metric-lbl">FAVÖK RMSE</div><div class="bist-metric-val">${fmt(m.ebitda_margin_rmse_pp ?? 0, 2)} p</div></div>
      <div class="bist-metric"><div class="bist-metric-lbl">Yön Doğruluğu</div><div class="bist-metric-val">%${fmt(m.directional_accuracy_pct ?? 0, 1)}</div></div>
    </div>
    <div style="font-size:0.72rem;color:var(--muted);line-height:1.42;">
      <strong>Walk-Forward Backtest (${m.evaluated_quarters ?? 0} çeyrek geçişi${oneOffNote}):</strong> ${escapeHtml(comp.tms29_note || '')}
    </div>
  `;
}

function populateBistDropdowns() {
  const list = DATA.bist_benchmarks?.companies || [];
  const bist30 = list.filter(c => c.index_group === 'bist30').sort((a, b) => a.ticker.localeCompare(b.ticker));
  const others = list.filter(c => c.index_group !== 'bist30').sort((a, b) => a.ticker.localeCompare(b.ticker));
  const optHtml = (c) => `<option value="${escapeHtml(c.ticker)}">${escapeHtml(c.ticker)} — ${escapeHtml(c.name)} (${escapeHtml(c.sector_label)})</option>`;
  const buildInner = (placeholder) => {
    let html = `<option value="">${placeholder}</option>`;
    if (bist30.length) {
      html += `<optgroup label="BIST 30 — Reel Sektör (${bist30.length} Şirket)">${bist30.map(optHtml).join('')}</optgroup>`;
    }
    if (others.length) {
      html += `<optgroup label="Diğer BIST Referansları (${others.length} Şirket)">${others.map(optHtml).join('')}</optgroup>`;
    }
    return html;
  };
  const selDrawer = document.getElementById('selBistCompany');
  if (selDrawer) {
    selDrawer.innerHTML = buildInner('— BIST 30 Reel Sektör veya Referans Şirket Seçin —');
    if (ACTIVE_BIST_TICKER) selDrawer.value = ACTIVE_BIST_TICKER;
  }
  const selWelcome = document.getElementById('welcomeBistSelect');
  if (selWelcome) {
    selWelcome.innerHTML = buildInner('— BIST 30 Şirketi Seçin —');
    if (ACTIVE_BIST_TICKER) selWelcome.value = ACTIVE_BIST_TICKER;
  }
  return { total: list.length, bist30: bist30.length, others: others.length };
}

function loadBistBenchmark(ticker) {
  const list = DATA.bist_benchmarks?.companies || [];
  const comp = list.find(c => c.ticker === ticker);
  if (!comp) return null;
  ACTIVE_BIST_TICKER = comp.ticker;
  const selDrawer = document.getElementById('selBistCompany');
  if (selDrawer) selDrawer.value = comp.ticker;
  const selWelcome = document.getElementById('welcomeBistSelect');
  if (selWelcome) selWelcome.value = comp.ticker;

  const sel = document.getElementById('selIndustryProfile');
  if (sel && INDUSTRY_PROFILES[comp.sector_key]) {
    sel.value = comp.sector_key;
    onIndustryProfileChange();
  }
  setAccountingBasis(comp.accounting_basis === 'tms29_vuk' ? 'tms29_vuk' : 'nominal');
  const setSl = (id, v) => { const e = document.getElementById(id); if (e) e.value = v; };
  setSl('slImportShare', comp.import_share_pct ?? 55);
  setSl('slExportShare', comp.export_share_pct ?? 20);
  setSl('slCreditShare', comp.credit_share_pct ?? 50);
  setSl('slCorpTaxRate', comp.corp_tax_rate_pct ?? 24);

  const rawRows = comp.quarters.map(q => [
    q.date,
    Math.round(q.revenue_mn * 1e6),
    Math.round(q.cogs_mn * 1e6),
    Math.round(q.opex_mn * 1e6),
    Math.round((q.revenue_mn * 1e6) / 100000),
    Math.round(q.receivables_mn * 1e6),
    Math.round(q.inventory_mn * 1e6),
    Math.round(q.payables_mn * 1e6),
  ]);
  const colMap = { date: 0, rev: 1, cogs: 2, opex: 3, vol: 4, rec: 5, inv: 6, pay: 7 };
  const parsed = parseRowsWithMapping(rawRows, colMap, 'quarterly');
  const recentQ = (comp.quarters || []).slice(-3);
  const daAddbackMonthlyMn = recentQ.length > 0
    ? (recentQ.reduce((s, q) => s + (Number(q.da_addback_mn) || 0), 0) / recentQ.length) / 3.0
    : 0.0;
  applyParsedErpRows(parsed, `BIST:${comp.ticker}_KAP`, comp.sector_label, { daAddbackMonthlyMn });
  renderBistBacktestCard(comp);
  return comp;
}

function applyUploadedCsv(file) {
  ACTIVE_BIST_TICKER = null;
  const selDrawer = document.getElementById('selBistCompany');
  if (selDrawer) selDrawer.value = '';
  const selWelcome = document.getElementById('welcomeBistSelect');
  if (selWelcome) selWelcome.value = '';
  renderBistBacktestCard(null);
  const statusEl = document.getElementById('csvUploadStatus');
  const isExcel = /\.(xlsx|xls)$/i.test(file.name);
  const reader = new FileReader();
  reader.onload = (e) => {
    try {
      const tableObj = isExcel
        ? extractExcelTable(e.target.result, file.name)
        : extractCsvTable(e.target.result, file.name);
      const detected = autoDetectColumns(tableObj.headers);
      PENDING_UPLOAD_TABLE = tableObj;
      const btnEl = document.getElementById('btnToggleMapper');
      if (btnEl) btnEl.style.display = 'inline-block';

      const missingReq = ERP_FIELD_DEFS.filter(d => d.required && detected[d.key] < 0);
      if (missingReq.length > 0) {
        openColMapper(
          tableObj,
          detected,
          `Bazı zorunlu kolonlar otomatik eşleşmedi (${missingReq.map(d => d.label).join(', ')}). Aşağıdan seçip "Eşleştirmeyi Uygula" butonuna basın.`
        );
        if (statusEl) {
          statusEl.innerHTML = `<span class="warn"><strong>Kolon Eşleştirme Gerekli:</strong> ${escapeHtml(file.name)} okundu (${tableObj.rows.length} satır). Aşağıdaki panelden kolonları seçip uygulayın.</span>`;
        }
        return;
      }
      // Tüm zorunlu kolonlar eşleşti: hemen uygula, yine de düzenleme panelini hazır tut
      openColMapper(tableObj, detected);
      closeColMapper();
      const parsedRows = parseRowsWithMapping(tableObj.rows, detected);
      applyParsedErpRows(parsedRows, tableObj.fileName, tableObj.sheetName);
    } catch (err) {
      if (statusEl) statusEl.innerHTML = `<span class="neg"><strong>Hata:</strong> ${err.message}</span>`;
    }
  };
  if (isExcel) reader.readAsArrayBuffer(file);
  else reader.readAsText(file, 'utf-8');
}

function handleCsvUpload(evt) {
  const file = evt.target.files?.[0];
  if (file) applyUploadedCsv(file);
  evt.target.value = '';
}

function _bindDropZone(dz) {
  if (!dz) return;
  dz.addEventListener('dragover', (e) => { e.preventDefault(); dz.classList.add('dragover'); });
  dz.addEventListener('dragleave', () => dz.classList.remove('dragover'));
  dz.addEventListener('drop', (e) => {
    e.preventDefault();
    dz.classList.remove('dragover');
    const file = e.dataTransfer?.files?.[0];
    if (file) applyUploadedCsv(file);
  });
}

function initCsvDropZone() {
  _bindDropZone(document.getElementById('csvDropZone'));
  _bindDropZone(document.getElementById('emptyUploadDropZone'));
}
