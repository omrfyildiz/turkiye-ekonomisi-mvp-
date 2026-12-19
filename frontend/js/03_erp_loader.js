function downloadSampleCsv() {
  const headers = ['Tarih', 'Satis_Hacmi_Ton', 'Ciro_TL', 'SMM_COGS_TL', 'Faaliyet_Giderleri_OPEX_TL', 'Ticari_Alacaklar_TL', 'Stoklar_TL', 'Ticari_Borclar_TL'];
  const lines = [headers.join(';')];
  DATA.timeseries.forEach(r => {
    const rev = Math.round((r.revenue_mn_try || 150) * 1e6);
    const cogs = Math.round(rev * (1 - (r.gross_margin_pct || 23) / 100));
    const opex = Math.round(rev * Math.max(((r.gross_margin_pct || 23) - (r.ebitda_margin_pct || 8)) / 100, 0.08));
    const rec = Math.round((rev / 30) * (r.dso_days || 95));
    const inv = Math.round((cogs / 30) * 48);
    const pay = Math.round((cogs / 30) * 48);
    const vol = Math.round(rev / 110000);
    lines.push([r.date.slice(0, 10), vol, rev, cogs, opex, rec, inv, pay].join(';'));
  });
  const blob = new Blob(['\uFEFF' + lines.join('\n')], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'ornek_b2b_kimya_erp.csv';
  a.click();
  URL.revokeObjectURL(url);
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

function parseRowsWithMapping(rawRows, colMap) {
  if (colMap.date < 0 || colMap.rev < 0 || colMap.cogs < 0 || colMap.opex < 0) {
    throw new Error('Zorunlu kolonlar eşleşmedi: Tarih, Ciro, SMM/COGS ve OPEX kolonlarını seçin.');
  }
  const parsed = [];
  for (let i = 0; i < rawRows.length; i++) {
    const parts = rawRows[i];
    if (!parts || parts.length === 0) continue;
    const dStr = _parseSmartDate(parts[colMap.date]);
    const rev = _parseSmartNumber(parts[colMap.rev]);
    const cogs = _parseSmartNumber(parts[colMap.cogs]);
    const opex = _parseSmartNumber(parts[colMap.opex]);
    if (!dStr || isNaN(rev) || rev <= 0 || isNaN(cogs) || isNaN(opex)) continue;
    const volRaw = colMap.vol >= 0 ? _parseSmartNumber(parts[colMap.vol]) : NaN;
    const recRaw = colMap.rec >= 0 ? _parseSmartNumber(parts[colMap.rec]) : NaN;
    const invRaw = colMap.inv >= 0 ? _parseSmartNumber(parts[colMap.inv]) : NaN;
    const payRaw = colMap.pay >= 0 ? _parseSmartNumber(parts[colMap.pay]) : NaN;
    const vol = !isNaN(volRaw) && volRaw > 0 ? volRaw : rev / 50000;
    const rec = !isNaN(recRaw) && recRaw >= 0 ? recRaw : (rev / 30) * 90;
    const inv = !isNaN(invRaw) && invRaw >= 0 ? invRaw : (cogs / 30) * 48;
    const pay = !isNaN(payRaw) && payRaw >= 0 ? payRaw : (cogs / 30) * 52;
    const gp = rev - cogs;
    const ebitda = gp - opex;
    parsed.push({
      date: dStr, rev, cogs, opex, vol, rec, inv, pay,
      gmPct: (gp / rev) * 100,
      ebitdaPct: (ebitda / rev) * 100,
      dso: Math.min(Math.max((rec / rev) * 30, 5), 365),
      dio: Math.min(Math.max((inv / Math.max(cogs, 1)) * 30, 0), 365),
      dpo: Math.min(Math.max((pay / Math.max(cogs, 1)) * 30, 0), 365),
    });
  }
  if (parsed.length < 3) throw new Error('Geçerli en az 3 aylık veri satırı bulunamadı. Kolon eşleştirmesini kontrol edin.');
  return parsed;
}

function extractCsvTable(text, fileName) {
  const clean = text.replace(/^\uFEFF/, '').trim();
  const rawLines = clean.split(/\r?\n/).filter(l => l.trim().length > 0);
  if (rawLines.length < 4) throw new Error('CSV dosyasında en az 3 aylık veri satırı olmalıdır.');
  const sep = (rawLines[0].split(';').length > rawLines[0].split(',').length) ? ';' : ',';
  const headers = rawLines[0].split(sep).map(h => h.trim().replace(/^"|"$/g, ''));
  const rows = rawLines.slice(1).map(l => l.split(sep).map(c => c.trim().replace(/^"|"$/g, '')));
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


function applyParsedErpRows(rows, fileName, sheetName = null) {
  const statusEl = document.getElementById('csvUploadStatus');
  LAST_PARSED_ERP_ROWS = rows;
  LAST_PARSED_ERP_META = { fileName, sheetName };
  const recent = rows.slice(-3);
  const avg = (arr, fn) => arr.reduce((s, r) => s + fn(r), 0) / arr.length;
  DATA.base_params.base_rev = avg(recent, r => r.rev) / 1e6;
  DATA.base_params.base_cogs = avg(recent, r => r.cogs) / 1e6;
  DATA.base_params.base_opex = avg(recent, r => r.opex) / 1e6;
  DATA.base_params.base_gm_pct = avg(recent, r => r.gmPct);
  DATA.base_params.base_dso = avg(recent, r => r.dso);
  DATA.base_params.base_dio = avg(recent, r => r.dio);
  DATA.base_params.base_dpo = avg(recent, r => r.dpo);
  DATA.base_params.base_vol = avg(recent, r => r.vol);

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

  // Şirket ciro ölçeğine göre bilanço, D&A, kredi limiti ve teklif parametre çubuklarını uyarla
  const revScale = Math.max(DATA.base_params.base_rev / DEFAULT_BASE_REV, 0.15);
  const scaledOpenFx = Math.min(Math.max(Math.round((5.0 * revScale) * 2) / 2, 0.5), 25);
  const scaledDa = Math.min(Math.max(Math.round((DATA.base_params.base_rev * 0.02) * 2) / 2, 0.5), 20);
  const scaledCreditLim = Math.min(Math.max(Math.round((450 * revScale) / 25) * 25, 100), 1200);
  const scaledInitCash = Math.min(Math.max(Math.round((50 * revScale) / 5) * 5, 5), 300);
  const scaledDebtRepay = Math.min(Math.max(Math.round(8 * revScale), 1), 50);
  const scaledDealAmt = Math.min(Math.max(Math.round((10 * revScale) * 2) / 2, 1), 50);
  ACTIVE_DEFAULT_OPEN_FX = scaledOpenFx;
  ACTIVE_DEFAULT_DA = scaledDa;
  DATA.base_params.base_da = scaledDa;
  document.getElementById('slOpenFx').value = scaledOpenFx;
  document.getElementById('slDa').value = scaledDa;
  document.getElementById('slCreditLimit').value = scaledCreditLim;
  document.getElementById('slInitCash').value = scaledInitCash;
  document.getElementById('slDebtRepay').value = scaledDebtRepay;
  document.getElementById('slDealAmt').value = scaledDealAmt;

  const olsNote = reestimateCustomOls(rows);
  const sheetTxt = sheetName ? ` [${sheetName}]` : '';
  if (statusEl) {
    statusEl.innerHTML = `<span class="pos"><strong>Yüklendi:</strong> ${escapeHtml(fileName)}${escapeHtml(sheetTxt)} (${rows.length} ay · Son 3 ay ort. Ciro ${fmt(DATA.base_params.base_rev, 1)} M₺ · Brüt Marj %${fmt(DATA.base_params.base_gm_pct, 1)} · DSO ${fmt(DATA.base_params.base_dso, 1)} gün · D&amp;A ${fmt(scaledDa, 1)} M₺, kredi limiti ${scaledCreditLim} M₺, açık FX ${fmt(scaledOpenFx, 1)} M$${olsNote})</span>`;
  }

  initHeaderAndAgent();
  initDealDefaults();
  renderTrendChart();
  onCfoParamChange();
  recalcDeal();
}

function applyUploadedCsv(file) {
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

function initCsvDropZone() {
  const dz = document.getElementById('csvDropZone');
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
