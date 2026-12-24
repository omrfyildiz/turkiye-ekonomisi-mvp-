function isDefaultCfoParams() {
  const cfo = getCfoParams();
  return ACTIVE_INDUSTRY_KEY === 'kimya'
    && ACCOUNTING_BASIS === 'nominal'
    && Math.round(cfo.importShare * 100) === 72
    && Math.round(cfo.creditShare * 100) === 55
    && cfo.nwcMonths === 3
    && Math.abs(cfo.openFxUsd - ACTIVE_DEFAULT_OPEN_FX) < 0.01
    && Math.abs(cfo.daMonthly - ACTIVE_DEFAULT_DA) < 0.05
    && Math.abs(cfo.fixedDebtInt) < 0.01
    && Math.round(cfo.exportShare * 100) === 15
    && Math.round(cfo.fxHedgeRatio * 100) === 0
    && Math.round(cfo.corpTaxRate * 100) === 24
    && !cfo.fgkEnabled;
}

function renderMethodologyNote() {
  const el = document.getElementById('methodologyNote');
  if (!el) return;
  const prof = getActiveProfile();
  const sec = resolveSectorSeries(prof);
  const models = DATA.stress?.econometric_models || {};
  const dsoM = models.dso_model || {};
  const diffM = models.dso_first_diff_check || {};
  const gmM = models.gross_margin_model || {};
  const volM = models.sales_volume_model || {};
  const r2Dso = dsoM.r_squared ?? dsoM.r2 ?? 0.93;
  const dwDso = dsoM.durbin_watson ?? 1.69;
  const r2Gm = gmM.r_squared ?? gmM.r2 ?? 0.43;
  const r2Vol = volM.r_squared ?? volM.r2 ?? 0.15;
  const diffCoef = diffM.coefficients?.loan_rate_lag1_diff;
  const diffP = diffM.p_values?.loan_rate_lag1_diff;
  const filteredDso = (dsoM.filtered_out_features || []).join(', ') || 'yok';
  const diffTxt = (diffCoef !== undefined && !isNaN(diffCoef))
    ? ` · 1. Fark sağlaması (ΔDSO/ΔFaiz<sub>t-1</sub>): <strong>+${fmt(diffCoef, 2)}</strong> (p=${fmt(diffP ?? 0, 3)})`
    : '';
  const tmsNote = ACCOUNTING_BASIS === 'tms29_vuk'
    ? `<div class="meth-status-note"><span class="warn"><strong>TMS 29 / VUK Modu Aktif:</strong> Çifte enflasyon sayımını önlemek için yerel Yİ-ÜFE/TÜFE şoku sıfırlandı ve reel kur şoku (Kur − Yİ-ÜFE) uygulandı.</span></div>`
    : '';
  const cfo = getCfoParams();
  const taxPctInt = Math.round(cfo.corpTaxRate * 100);
  const fgkTxt = cfo.fgkEnabled ? ' · <strong>VUK FGK (%10 KKEG) aktif</strong>' : '';
  let customOlsTxt = '';
  if (CUSTOM_OLS_STATUS?.mode === 'reestimated') {
    const warnHtml = (CUSTOM_OLS_STATUS.warnings && CUSTOM_OLS_STATUS.warnings.length)
      ? ` <span class="warn"><strong>Koruma:</strong> ${CUSTOM_OLS_STATUS.warnings.map(escapeHtml).join('; ')}.</span>`
      : '';
    customOlsTxt = `<div class="meth-status-note"><span class="pos"><strong>Özel ERP Canlı Kalibrasyon:</strong> Yüklenen verideki ${CUSTOM_OLS_STATUS.n} eşleşen ay üzerinden şirket katsayıları (<code>${sec.ufeMomKey}</code> / <code>${sec.sueKey}</code>) güncellendi.</span>${warnHtml}</div>`;
  } else if (CUSTOM_OLS_STATUS?.mode === 'sector_default') {
    customOlsTxt = `<div class="meth-status-note"><span class="warn"><strong>Not:</strong> Eşleşen ay sayısı (${CUSTOM_OLS_STATUS.n} &lt; 12) az olduğu için sektör varsayılan katsayıları kullanılıyor.</span></div>`;
  }
  el.innerHTML = `
    <div class="meth-head"><strong>Temel Hesaplama Kuralları (${prof.name} · ${prof.badge})</strong></div>
    <ul class="meth-list">
      <li><strong>Model Mantığı:</strong> Tarihsel veriden yalnızca istatistiksel olarak anlamlı kur ve faiz etkileri alınır; brüt kâr ve nakit hesabı doğrudan bilanço kurallarıyla yapılır.</li>
      <li><strong>Yenileme Maliyeti:</strong> Brüt marj eski stok maliyetine göre değil, bugünkü kur ve girdi fiyatıyla yeniden üretim maliyetine göre hesaplanır.</li>
      <li><strong>Nakit, Vergi ve Kur Farkı:</strong> Amortisman (D&amp;A) nakit çıkışı yaratmaz, yalnızca çeyreklik <strong>%${taxPctInt} KVK</strong> matrahını azaltır${fgkTxt}. Açık döviz kur farkı aylık akışa eklenmez, çeyreklik sonuca ayrı yansıtılır.</li>
      <li><strong>VUK KDV Hatırlatması:</strong> Tablo KDV hariçtir; ancak B2B alacak ve borçlardaki %10–%20 KDV, fiili kredi ihtiyacını bir miktar artırabilir.</li>
    </ul>
    ${customOlsTxt}${tmsNote}
    <details class="meth-tech-details">
      <summary>Teknik &amp; Ekonometrik Detaylar</summary>
      <div class="meth-tech-body">
        Katsayılar <strong>Newey-West (HAC)</strong> dirençli standart hatalar ve <strong>Student-t</strong> dağılımıyla tahmin edilir; <strong>p &gt; 0,10</strong> olan değişkenler (DSO filtrelenen: <code>${filteredDso}</code>) simülasyona sıfır ağırlıkla alınır. DSO seviye uyumu <strong>R² = ${fmt(r2Dso, 2)}</strong> (DW = ${fmt(dwDso, 2)})${diffTxt}. Brüt marj (<strong>R² = ${fmt(r2Gm, 2)}</strong>) ve satış hacmi (KKO/RKGE/${sec.sueLabel}, <strong>R² = ${fmt(r2Vol, 2)}</strong>) için yapısal muhasebe kimlikleri kullanılır.
      </div>
    </details>
  `;
}

function renderAgentSection(activeSim, activeParams) {
  const summaryBox = document.getElementById('agentSummaryBox');
  const tbody = document.getElementById('actionPlanBody');
  const pill = document.getElementById('agentModePill');
  if (!summaryBox || !tbody) return;

  const fx = activeParams ? activeParams.fx : Number(document.getElementById('slFx')?.value ?? 0);
  const rate = activeParams ? activeParams.rate : Number(document.getElementById('slRate')?.value ?? 0);
  const ppi = activeParams ? activeParams.ppi : Number(document.getElementById('slPpi')?.value ?? 0);
  const pass = activeParams ? activeParams.pass : Number(document.getElementById('slPass')?.value ?? 55);
  const dsoCut = activeParams ? activeParams.dsoCut : Number(document.getElementById('slDsoCut')?.value ?? 0);
  const churn = activeParams ? activeParams.churn : Number(document.getElementById('slChurn')?.value ?? 0);
  const commodity = activeParams ? (activeParams.commodity ?? 0) : Number(document.getElementById('slCommodity')?.value ?? 0);
  const sim = activeSim || computeScenario(fx, rate, ppi, pass, dsoCut, churn, commodity);
  const cash12m = compute12mCashSummary(sim);

  const isStressActive = Math.abs(fx) > 0.01 || Math.abs(rate) > 0.01 || Math.abs(ppi) > 0.01 || Math.abs(commodity) > 0.01
    || Math.abs(pass - 55) > 0.01 || Math.abs(dsoCut) > 0.01 || Math.abs(churn) > 0.01;
  const hasCashAlert = cash12m.firstBreachMonth !== null || cash12m.utilPct >= 85;
  const useDynamic = IS_CUSTOM_COMPANY || !isDefaultCfoParams() || isStressActive || hasCashAlert;

  if (!useDynamic) {
    const commentary = DATA.agent.cfo_commentary || DATA.agent.executive_summary;
    const modeRaw = DATA.agent.cfo_commentary_mode || '';
    const modeLabel = modeRaw.startsWith('gemini_live:')
      ? `Canlı AI Yorumu (${modeRaw.replace('gemini_live:', '')})`
      : 'Yapılandırılmış CFO Özeti';
    if (pill) {
      pill.className = 'pill pill-ORTA';
      pill.textContent = 'Canlı AI · Baz Görünüm';
    }
    summaryBox.innerHTML =
      `<div style="font-size:0.76rem;color:var(--accent);font-weight:700;margin-bottom:8px;text-transform:uppercase;">${modeLabel}</div><div>${commentary}</div>`;

    tbody.innerHTML = DATA.agent.action_plan_30_60_90.map(a => `
      <tr>
        <td style="white-space:nowrap;font-weight:600;">${a.horizon}</td>
        <td><span class="pill ${a.priority === 'P1' ? 'pill-KRİTİK' : 'pill-ORTA'}">${a.priority}</span></td>
        <td style="white-space:nowrap;">${a.owner}</td>
        <td>${a.action}</td>
        <td class="pos" style="font-weight:600;">${a.expected_impact}</td>
      </tr>
    `).join('');
    renderExecVerdictStrip(sim, cash12m, getSeverityOf(sim), DATA.agent.action_plan_30_60_90?.[0]?.action || '', 'Baz Senaryo (Stres Yok)');
    renderMethodologyNote();
    return;
  }

  const cfo = getCfoParams();
  const prof = getActiveProfile();
  const sevAct = getSeverityOf(sim);
  const netImportShare = Math.max(cfo.importShare - cfo.exportShare, 0);
  const unhedgedRatio = Math.max(1 - cfo.fxHedgeRatio, 0);
  const netOpenFxUsd = cfo.openFxUsd * unhedgedRatio;
  const candidates = [];

  // 1. Kredi Limiti & 12 Aylık Likidite Darboğazı
  if (cash12m.firstBreachMonth !== null || cash12m.utilPct >= 80 || sim.ocf < 0) {
    const isBreach = cash12m.firstBreachMonth !== null;
    const extraNeed = isBreach ? Math.ceil(cash12m.breachAmt * 1.15) : Math.ceil(Math.max(cash12m.maxCreditNeed * 0.15, 25));
    candidates.push({
      key: 'credit_limit',
      bottleneckLabel: isBreach ? `Kredi Limiti Aşımı (Ay ${cash12m.firstBreachMonth})` : 'Yüksek Kredi Limit Kullanımı',
      score: isBreach ? 100 : (cash12m.utilPct >= 85 ? 86 : 68),
      owner: 'CFO & Banka İlişkileri',
      action: isBreach
        ? `${cash12m.firstBreachMonth}. ayda öngörülen ${fmt(cash12m.breachAmt, 1)} M₺ kredi limiti aşımını kapatmak için en az ${fmt(extraNeed, 0)} M₺ ek rotatif/Eximbank limiti açın veya alacak/stok serbestisiyle köprü kurun.`
        : `12 aylık pik kredi limit kullanımı %${fmt(cash12m.utilPct, 0)} ile yüksek bölgede; yeni dönem öncesi en az ${fmt(extraNeed, 0)} M₺ yedek limit ve nakit tamponu tesis edin.`,
      impact: `Pik kullanım %${fmt(cash12m.utilPct, 0)} · 12. ay nakit ${fmt(cash12m.finalCash, 1)} M₺`,
      cashGain: 0,
    });
  }

  // 2. Tahsilat Vadesi (DSO) & Alacak Yönetimi
  const dsoSim = computeScenario(fx, rate, ppi, pass, dsoCut - 15, churn);
  const dsoCashGain = Math.max(dsoSim.ocf - sim.ocf, 0);
  const dsoNwcRelease = Math.max(sim.nwc - dsoSim.nwc, 0);
  if (sim.dso >= 45 || dsoNwcRelease >= 5) {
    const targetDso = Math.max(sim.dso - 15, 15);
    const dsoScore = (sim.dso >= 90 ? 84 : (sim.dso >= 70 ? 70 : 52)) + (rate >= 5 ? 8 : 0) + Math.min(dsoCashGain * 1.2, 12);
    candidates.push({
      key: 'dso',
      bottleneckLabel: 'Tahsilat Vadesi (DSO) & Finansman Yükü',
      score: dsoScore,
      owner: 'CFO & Satış Direktörü',
      action: `Büyük B2B hesaplarda DBS/faktoring geçişi ve %2–3 peşin iskontoyla ortalama DSO vadesini ${fmt(sim.dso, 0)} günden ${fmt(targetDso, 0)} güne (-15 gün) indirin.`,
      impact: `${fmt(dsoNwcRelease, 1)} M₺ NWC serbest · +${fmt(dsoCashGain, 2)} M₺/ay nakit`,
      cashGain: dsoCashGain,
    });
  }

  // 3. Fiyat Geçişkenliği & Sözleşme Eskalasyonu (Doğal ihracat hedge'i varsa atlanır)
  const hasCostShock = (fx > 0 && netImportShare >= 0.05) || ppi > 0 || sim.gmPct < BASE_SIM.gmPct - 0.5;
  if (pass < 90 && hasCostShock) {
    const targetPass = Math.min(pass + 20, 95);
    const passSim = computeScenario(fx, rate, ppi, targetPass, dsoCut, churn);
    const passCashGain = Math.max(passSim.ocf - sim.ocf, 0);
    const passGmGain = passSim.gmPct - sim.gmPct;
    if (passCashGain > 0.1 || passGmGain > 0.2) {
      const gmDrop = BASE_SIM.gmPct - sim.gmPct;
      const priceScore = (sim.gmPct < 15 ? 90 : (gmDrop >= 2 ? 80 : 62)) + Math.min(passCashGain * 1.2, 12);
      candidates.push({
        key: 'pricing',
        bottleneckLabel: 'Brüt Marj & Fiyat Geçişkenliği',
        score: priceScore,
        owner: 'Satış Direktörü & CFO',
        action: `${prof.name} çerçeve sözleşmelerinde maliyet geçişkenliğini %${Math.round(pass)}’ten %${Math.round(targetPass)}’e çıkarın; 7–14 günlük döviz/ÜFE endeksli fiyat revizyonuna geçin.`,
        impact: `+${fmt(passCashGain, 2)} M₺/ay nakit · Brüt marj +${fmt(passGmGain, 1)} puan`,
        cashGain: passCashGain,
      });
    }
  }

  // 4. Döviz Açık Pozisyonu & İthalat Hedge (Kur şoku veya açık FX yoksa atlanır)
  const fxRelevant = unhedgedRatio > 0.05 && (netOpenFxUsd >= 0.5 || (fx > 0 && netImportShare >= 0.15));
  if (fxRelevant) {
    const hedgeCashGain = fx > 0
      ? (DATA.base_params.base_cogs * netImportShare * (fx / 100.0) * 0.50 * unhedgedRatio) * 0.345
      : 0;
    const fxBalShield = Math.abs(sim.fxBalanceImpact) * 0.50;
    const fxScore = (fx >= 15 && (netOpenFxUsd >= 2 || netImportShare >= 0.30)) ? 82 : (netOpenFxUsd >= 3 ? 64 : 46);
    candidates.push({
      key: 'fx_hedge',
      bottleneckLabel: 'Açık Döviz Pozisyonu & İthal Girdi Riski',
      score: fxScore,
      owner: 'Hazine & CFO',
      action: `Hedgesiz ${fmt(netOpenFxUsd, 1)} M$ açık FX pozisyonu ve %${Math.round(netImportShare * 100)} net ithal maliyet için %50 kademeli FX forward/opsiyon koruması kurun.`,
      impact: fx > 0
        ? `+${fmt(hedgeCashGain, 2)} M₺/ay maliyet · ${fmt(fxBalShield, 1)} M₺ kur farkı kalkanı`
        : `${fmt(netOpenFxUsd * 0.5, 1)} M$ açık pozisyon olası kur şokuna karşı kilitlenir`,
      cashGain: hedgeCashGain,
    });
  }

  // 5. Tedarik Zinciri & Stok Optimizasyonu (Sektör-bağımsız)
  const loanRateAct = Math.max(DATA.base_params.base_loan_rate + rate, 10.0);
  const scNwcRelease = (sim.cogs / 30.0) * 12.0;
  const scCashGain = (scNwcRelease / cfo.nwcMonths) + scNwcRelease * cfo.creditShare * ((loanRateAct / 100.0) / 12.0);
  candidates.push({
    key: 'supply_chain',
    bottleneckLabel: 'Stok Devir Hızı & Tedarikçi Vadesi',
    score: 48 + (sim.nwc > BASE_SIM.nwc * 1.1 ? 14 : 0),
    owner: 'Tedarik Zinciri & Operasyon',
    action: 'Ana yurt içi/yurt dışı tedarikçilerle vade uzatımı (DPO +7 gün) ve ABC analiziyle yavaş dönen stoklarda devir hızlandırma (DIO -5 gün) uygulayın.',
    impact: `${fmt(scNwcRelease, 1)} M₺ NWC serbest · +${fmt(scCashGain, 2)} M₺/ay nakit`,
    cashGain: scCashGain,
  });

  candidates.sort((a, b) => b.score - a.score);
  const topBottleneck = candidates[0]?.bottleneckLabel || 'İşletme Sermayesi Dengesi';
  const dynPlan = candidates.map((item, idx) => {
    let priority = 'P3';
    let horizon = '61–90 Gün';
    if (item.score >= 75 || (idx === 0 && (sevAct === 'KRİTİK' || sevAct === 'YÜKSEK'))) {
      priority = 'P1';
      horizon = '0–30 Gün';
    } else if (item.score >= 55 || idx === 1) {
      priority = 'P2';
      horizon = '31–60 Gün';
    }
    return { ...item, priority, horizon };
  });

  const totalGain = dynPlan.reduce((acc, a) => acc + (a.cashGain || 0), 0);
  const postActionOcf = sim.ocf + totalGain;
  const pillClass = sevAct === 'KRİTİK' || cash12m.firstBreachMonth !== null
    ? 'pill-KRİTİK'
    : (sevAct === 'YÜKSEK' || cash12m.utilPct >= 85 ? 'pill-YÜKSEK' : 'pill-DÜŞÜK');
  if (pill) {
    pill.className = `pill ${pillClass}`;
    pill.textContent = `Dinamik CFO · ${prof.name}`;
  }

  const scenLabel = isStressActive
    ? `Aktif Senaryo (Kur ${fmtSigned(fx, 0, '%')}, Faiz ${fmtSigned(rate, 0, 'p')}, Yİ-ÜFE ${fmtSigned(ppi, 1, '%')})`
    : 'Baz Senaryo (Stres Yok)';
  const limitSentence = cash12m.firstBreachMonth !== null
    ? `12 aylık projeksiyonda <strong>${cash12m.firstBreachMonth}. ayda ${fmt(cash12m.breachAmt, 1)} M₺ kredi limiti aşımı</strong> oluşuyor.`
    : `12 aylık pik kredi limit kullanımı <strong>%${fmt(cash12m.utilPct, 0)}</strong> (yıl sonu nakit <strong>${fmt(cash12m.finalCash, 1)} M₺</strong>).`;
  const dynSummary = `<strong>${escapeHtml(prof.name)}</strong> profili ve <strong>${scenLabel}</strong> altında baskın darboğaz <strong>${topBottleneck}</strong> (Risk: <strong>${sevAct}</strong>). Aylık işletme nakit akışı <strong>${fmt(sim.ocf, 2)} M₺</strong>, brüt marj <strong>%${fmt(sim.gmPct, 1)}</strong>, DSO <strong>${fmt(sim.dso, 1)} gün</strong> seviyesinde; ${limitSentence} Önceliklendirilmiş ${dynPlan.length} kaldıraçlı plan uygulandığında aylık <strong>+${fmt(totalGain, 2)} M₺</strong> ek nakit yaratılarak OCF <strong>${fmtSigned(postActionOcf, 2, ' M₺/ay')}</strong> düzeyine taşınır.`;

  summaryBox.innerHTML =
    `<div style="font-size:0.76rem;color:var(--green);font-weight:700;margin-bottom:8px;text-transform:uppercase;">Dinamik CFO &amp; Satış Karar Motoru — Aktif Senaryo ve Darboğaza Göre Anlık Önceliklendirildi</div><div>${dynSummary}</div>`;

  tbody.innerHTML = dynPlan.map(a => `
    <tr>
      <td style="white-space:nowrap;font-weight:600;">${a.horizon}</td>
      <td><span class="pill ${a.priority === 'P1' ? 'pill-KRİTİK' : (a.priority === 'P2' ? 'pill-YÜKSEK' : 'pill-ORTA')}">${a.priority}</span></td>
      <td style="white-space:nowrap;">${a.owner}</td>
      <td>${a.action}</td>
      <td class="pos" style="font-weight:600;">${a.impact}</td>
    </tr>
  `).join('');
  renderExecVerdictStrip(sim, cash12m, sevAct, dynPlan[0]?.action || '', topBottleneck);
  renderMethodologyNote();
}

function termTip(tip) {
  if (!tip) return '';
  const safe = escapeHtml(tip);
  return `<span class="term-tip" tabindex="0" role="note" data-tip="${safe}" aria-label="${safe}">?</span>`;
}

function renderExecVerdictStrip(sim, cash12m, sevAct, topAction, topBottleneck) {
  const grid = document.getElementById('heroOutcomeGrid');
  if (!grid || !sim || !cash12m) return;
  const ocfDiff = sim.ocf - BASE_SIM.ocf;
  const gmDiff = sim.gmPct - BASE_SIM.gmPct;
  const ocfCls = sim.ocf < 0 ? 'ho-neg' : (ocfDiff < -0.5 ? 'ho-warn' : 'ho-pos');
  const gmCls = sim.gmPct < 15 ? 'ho-neg' : (gmDiff < -0.5 ? 'ho-warn' : 'ho-pos');
  const limCls = cash12m.firstBreachMonth !== null ? 'ho-neg' : (cash12m.utilPct >= 85 ? 'ho-warn' : 'ho-pos');
  const limVal = cash12m.firstBreachMonth !== null ? `Ay ${cash12m.firstBreachMonth} Aşım` : `%${fmt(cash12m.utilPct, 0)} Doluluk`;
  const limSub = cash12m.firstBreachMonth !== null ? `+${fmtTl(cash12m.breachAmt, 1)} açık` : `Limit güvenli`;
  const ocfDeltaTxt = Math.abs(ocfDiff) < 0.01 ? 'Baz durum (şok yok)' : `Baz’a göre: ${fmtTlSigned(ocfDiff, 2)}`;
  grid.innerHTML = `
    <div class="hero-outcome-card ${ocfCls}">
      <div class="ho-label">Aylık Nakit Akışı${termTip('FAVÖK’ten kredi faizi ve aylık işletme sermayesi (NWC) nakit bağlaması düşüldükten sonra kasada kalan gerçek nakit.')}</div>
      <div class="ho-value ${sim.ocf >= 0 ? 'pos' : 'neg'}">${fmtTl(sim.ocf, 2)}</div>
      <div class="ho-sub"><span>${ocfDeltaTxt}</span></div>
    </div>
    <div class="hero-outcome-card ${gmCls}">
      <div class="ho-label">Brüt Kâr Marjı${termTip('Stokları bugünkü kur ve girdi fiyatıyla yeniden yerine koyma (yenileme) maliyetine göre hesaplanan gerçek brüt kâr oranı.')}</div>
      <div class="ho-value ${gmDiff >= -0.01 ? 'pos' : 'neg'}">%${fmt(sim.gmPct, 1)}</div>
      <div class="ho-sub"><span>${formatDeltaText(gmDiff, 1, ' puan')}</span></div>
    </div>
    <div class="hero-outcome-card ${limCls}">
      <div class="ho-label">12 Ay Banka Limiti${termTip('Mevsimsellik, vergi ve kredi anapara ödemeleri dahil 12 ayda ulaşılacak en yüksek kredi ihtiyacının banka limitine oranı.')}</div>
      <div class="ho-value ${cash12m.firstBreachMonth !== null ? 'neg' : (cash12m.utilPct >= 85 ? 'warn' : 'pos')}">${limVal}</div>
      <div class="ho-sub"><span>${limSub}</span><button type="button" class="ho-link" onclick="switchWorkspace('cash')">Grafiği Gör →</button></div>
    </div>
  `;
}

let SIM_TABLE_EXPANDED = false;

function toggleSimTableDetails() {
  SIM_TABLE_EXPANDED = !SIM_TABLE_EXPANDED;
  const tbl = document.getElementById('simTable');
  const btn = document.getElementById('btnToggleSimDetails');
  const note = document.getElementById('simTableCountNote');
  if (tbl) tbl.classList.toggle('sim-table-compact', !SIM_TABLE_EXPANDED);
  if (btn) btn.textContent = SIM_TABLE_EXPANDED ? 'Özet Görünüme Dön (5 satır) ▴' : 'Tüm 12 Satırı Göster (+7 detay) ▾';
  if (note) note.textContent = SIM_TABLE_EXPANDED ? 'Tüm 12 P&L ve bilanço satırı gösteriliyor' : '5 ana yönetici satırı gösteriliyor';
}

function switchOutputView(mode) {
  const isChart = mode === 'chart';
  const tblWrap = document.getElementById('outViewTable');
  const chartWrap = document.getElementById('outViewChart');
  const btnT = document.getElementById('btnOutTable');
  const btnC = document.getElementById('btnOutChart');
  if (tblWrap) tblWrap.style.display = isChart ? 'none' : 'block';
  if (chartWrap) chartWrap.style.display = isChart ? 'block' : 'none';
  if (btnT) {
    btnT.classList.toggle('active', !isChart);
    btnT.setAttribute('aria-selected', isChart ? 'false' : 'true');
  }
  if (btnC) {
    btnC.classList.toggle('active', isChart);
    btnC.setAttribute('aria-selected', isChart ? 'true' : 'false');
  }
}

function focusStressSimulator() {
  switchWorkspace('overview');
  document.getElementById('secSim')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function renderTickerBar() {
  const bar = document.getElementById('tvTickerBar');
  if (!bar) return;
  const ts = DATA.timeseries || [];
  const last = ts[ts.length - 1] || DATA.summary.latest_month_snapshot || {};
  const prev = ts[ts.length - 2] || last;
  const pctDiff = (a, b) => (b && b !== 0) ? ((a - b) / b) * 100.0 : 0;
  const ppDiff = (a, b) => (a ?? 0) - (b ?? 0);
  const chgBadge = (val, suffix, invertGood=false) => {
    if (Math.abs(val) < 0.01) return `<span class="tv-tick-chg" style="color:var(--muted);">0,0${suffix}</span>`;
    const good = invertGood ? val < 0 : val > 0;
    const cls = good ? 'pos' : 'neg';
    const arrow = val > 0 ? '▲' : '▼';
    return `<span class="tv-tick-chg ${cls}">${arrow} ${fmt(Math.abs(val), 1)}${suffix}</span>`;
  };
  const usd = last.usd_try ?? 0;
  const eur = last.eur_try ?? 0;
  const pol = last.policy_rate ?? 0;
  const loan = last.commercial_loan_rate ?? DATA.base_params.base_loan_rate ?? 0;
  const ufe = last.yi_ufe_yoy_pct ?? DATA.summary.latest_month_snapshot?.yi_ufe_yoy_pct ?? null;
  const kko = last.kko_rate ?? DATA.summary.latest_month_snapshot?.kko_rate ?? null;
  const rkge = last.rkge_index ?? DATA.summary.latest_month_snapshot?.rkge_index ?? null;
  const prof = getActiveProfile();
  const sec = resolveSectorSeries(prof);
  const sueVal = last[sec.sueKey] ?? DATA.summary.latest_month_snapshot?.[sec.sueKey] ?? last.sue_total_index ?? null;
  const prevSueVal = prev[sec.sueKey] ?? sueVal;
  const bistComp = (typeof ACTIVE_BIST_TICKER !== 'undefined' && ACTIVE_BIST_TICKER)
    ? (DATA.bist_benchmarks?.companies || []).find(c => c.ticker === ACTIVE_BIST_TICKER)
    : null;
  const rawSrc = (DATA.summary.company_data_source || '').replace(/^tarayici_(csv|erp):/, '');
  const srcShort = bistComp
    ? escapeHtml(`${bistComp.ticker} — ${bistComp.name}`)
    : (IS_CUSTOM_COMPANY ? escapeHtml(rawSrc) : `${prof.name} (${prof.badge})`);
  const extraTicks = [
    ufe !== null ? `<span class="tv-tick-sep">|</span><span class="tv-tick"><span class="tv-tick-sym">Yİ-ÜFE (YoY)</span><span class="tv-tick-val">%${fmt(ufe, 1)}</span>${chgBadge(ppDiff(ufe, prev.yi_ufe_yoy_pct ?? ufe), 'p', true)}</span>` : '',
    kko !== null ? `<span class="tv-tick-sep">|</span><span class="tv-tick"><span class="tv-tick-sym">KKO</span><span class="tv-tick-val">%${fmt(kko, 1)}</span>${chgBadge(ppDiff(kko, prev.kko_rate ?? kko), 'p', false)}</span>` : '',
    rkge !== null ? `<span class="tv-tick-sep">|</span><span class="tv-tick"><span class="tv-tick-sym">RKGE</span><span class="tv-tick-val">${fmt(rkge, 1)}</span>${chgBadge(ppDiff(rkge, prev.rkge_index ?? rkge), '', false)}</span>` : '',
    sueVal !== null ? `<span class="tv-tick-sep">|</span><span class="tv-tick"><span class="tv-tick-sym">${sec.sueLabel}</span><span class="tv-tick-val">${fmt(sueVal, 1)}</span>${chgBadge(pctDiff(sueVal, prevSueVal), '%', false)}</span>` : '',
  ].join('');
  const ticksHtml = `
    <span class="tv-tick"><span class="tv-tick-sym">USD/TRY</span><span class="tv-tick-val">${fmt(usd, 2)} ₺</span>${chgBadge(pctDiff(usd, prev.usd_try), '%', true)}</span>
    <span class="tv-tick-sep">|</span>
    <span class="tv-tick"><span class="tv-tick-sym">EUR/TRY</span><span class="tv-tick-val">${fmt(eur, 2)} ₺</span>${chgBadge(pctDiff(eur, prev.eur_try), '%', true)}</span>
    <span class="tv-tick-sep">|</span>
    <span class="tv-tick"><span class="tv-tick-sym">TCMB POLİTİKA</span><span class="tv-tick-val">%${fmt(pol, 2)}</span>${chgBadge(ppDiff(pol, prev.policy_rate), 'p', true)}</span>
    <span class="tv-tick-sep">|</span>
    <span class="tv-tick"><span class="tv-tick-sym">TİCARİ KREDİ</span><span class="tv-tick-val">%${fmt(loan, 2)}</span>${chgBadge(ppDiff(loan, prev.commercial_loan_rate), 'p', true)}</span>
    ${extraTicks}
    <span class="tv-tick-sep">|</span>
  `;
  bar.innerHTML = `
    <span class="tv-live-pill"><span class="tv-live-dot"></span>EVDS 3 CANLI</span>
    <div class="tv-ticker-viewport" title="Durdurmak için üzerine gelin">
      <div class="tv-ticker-track">
        <div class="tv-ticker-group">${ticksHtml}</div>
        <div class="tv-ticker-group" aria-hidden="true">${ticksHtml}</div>
      </div>
    </div>
    <span class="tv-tick-src">Aktif Firma: <strong>${srcShort}</strong></span>
  `;
}

function initHeaderAndAgent() {
  const s = DATA.summary;
  const prof = getActiveProfile();
  const bistComp = (typeof ACTIVE_BIST_TICKER !== 'undefined' && ACTIVE_BIST_TICKER)
    ? (DATA.bist_benchmarks?.companies || []).find(c => c.ticker === ACTIVE_BIST_TICKER)
    : null;
  const badgeEl = document.getElementById('dataModeBadge');
  if (badgeEl) {
    if (bistComp) {
      badgeEl.textContent = `● BIST KAP (${bistComp.ticker} · ${CUSTOM_ROW_COUNT || s.rows} çeyrek)`;
      badgeEl.classList.remove('badge-warn');
    } else if (IS_CUSTOM_COMPANY) {
      badgeEl.textContent = `● Özel ERP Yüklendi (${CUSTOM_ROW_COUNT || s.rows} ay)`;
      badgeEl.classList.remove('badge-warn');
    } else if (s.data_mode === 'evds3_live') {
      badgeEl.textContent = '● TCMB EVDS 3 Canlı Veri';
      badgeEl.classList.remove('badge-warn');
    } else {
      badgeEl.textContent = '⚠ Offline Sentetik Veri Modu';
      badgeEl.classList.add('badge-warn');
    }
  }
  const basisTag = ACCOUNTING_BASIS === 'tms29_vuk' ? ' · TMS 29 / VUK' : '';
  document.getElementById('subtitle').textContent = bistComp
    ? `${bistComp.ticker} (${bistComp.name}) · ${bistComp.sector_label} · Makro Stres Testi, Nakit & Teklif Karar Terminali${basisTag}`
    : (IS_CUSTOM_COMPANY
      ? `${prof.name} · Makro Stres Testi, Nakit & Teklif Karar Terminali · Özel ERP Aktif${basisTag}`
      : `${prof.name} · Makro Stres Testi, Nakit & Teklif Karar Terminali${basisTag}`);
  const isEmptyUpload = typeof UPLOAD_EMPTY_MODE !== 'undefined' && UPLOAD_EMPTY_MODE;
  const shortEl = document.getElementById('activeCompanyShort');
  if (shortEl) {
    shortEl.textContent = isEmptyUpload
      ? 'Veri Bekleniyor'
      : (bistComp
        ? `${bistComp.ticker} — ${bistComp.sector_label}`
        : (IS_CUSTOM_COMPANY ? `${prof.name} (Özel ERP)` : `${prof.name} (Örnek)`));
  }
  const dotEl = document.getElementById('csStatusDot');
  if (dotEl) dotEl.classList.toggle('is-custom', !isEmptyUpload && Boolean(IS_CUSTOM_COMPANY));
  const sampleBanner = document.getElementById('sampleModeBanner');
  if (sampleBanner) {
    sampleBanner.style.display = (!isEmptyUpload && !IS_CUSTOM_COMPANY && !bistComp) ? 'flex' : 'none';
  }
  renderTickerBar();
  renderAgentSection();
}


function onCfoParamChange() {
  const cfo = getCfoParams();
  const impPct = Math.round(cfo.importShare * 100);
  document.getElementById('valImportShare').textContent = `%${impPct}`;
  document.getElementById('valCreditShare').textContent = `%${Math.round(cfo.creditShare * 100)}`;
  document.getElementById('valNwcMonths').textContent = `${cfo.nwcMonths} ay`;
  document.getElementById('valOpenFx').textContent = `${fmt(cfo.openFxUsd, 1)} M$`;
  const valDaEl = document.getElementById('valDa');
  if (valDaEl) valDaEl.textContent = `${fmt(cfo.daMonthly, 1)} M₺/ay`;
  const valFixedEl = document.getElementById('valFixedDebtInt');
  if (valFixedEl) valFixedEl.textContent = `${fmt(cfo.fixedDebtInt, 1)} M₺/ay`;
  const valExpEl = document.getElementById('valExportShare');
  if (valExpEl) valExpEl.textContent = `%${Math.round(cfo.exportShare * 100)}`;
  const valHedgeEl = document.getElementById('valFxHedge');
  if (valHedgeEl) valHedgeEl.textContent = `%${Math.round(cfo.fxHedgeRatio * 100)}`;
  const taxPctInt = Math.round(cfo.corpTaxRate * 100);
  const valTaxEl = document.getElementById('valCorpTaxRate');
  if (valTaxEl) valTaxEl.textContent = `%${taxPctInt}`;
  _syncQuickPills('slCorpTaxRate', taxPctInt);
  const hintImp = document.getElementById('hintImportSharePct');
  if (hintImp) hintImp.textContent = `%${impPct}`;
  BASE_SIM = computeScenario(0, 0, 0, 55, 0, 0);
  renderAgentSection();
  recalculate();
}

function resetCfoParams() {
  const prof = getActiveProfile();
  document.getElementById('slImportShare').value = prof.importShare;
  document.getElementById('slCreditShare').value = prof.creditShare;
  document.getElementById('slNwcMonths').value = 3;
  document.getElementById('slOpenFx').value = ACTIVE_DEFAULT_OPEN_FX;
  const slDa = document.getElementById('slDa');
  if (slDa) slDa.value = ACTIVE_DEFAULT_DA;
  const slFixed = document.getElementById('slFixedDebtInt');
  if (slFixed) slFixed.value = 0;
  const slExp = document.getElementById('slExportShare');
  if (slExp) slExp.value = prof.exportShare;
  const slHedge = document.getElementById('slFxHedge');
  if (slHedge) slHedge.value = 0;
  const slTax = document.getElementById('slCorpTaxRate');
  if (slTax) slTax.value = prof.corpTaxRate ?? 24;
  const chkFgk = document.getElementById('chkFgkEnabled');
  if (chkFgk) chkFgk.checked = false;
  onCfoParamChange();
}

function applyPreset(fx, rate, ppi, pass, dsoCut, btn) {
  document.getElementById('slFx').value = fx;
  document.getElementById('slRate').value = rate;
  document.getElementById('slPpi').value = ppi;
  const slCom = document.getElementById('slCommodity');
  if (slCom) slCom.value = 0;
  document.getElementById('slPass').value = pass;
  document.getElementById('slDsoCut').value = dsoCut;
  document.getElementById('slChurn').value = 0;
  const advAcc = document.getElementById('simAdvAccordion');
  if (advAcc && (pass !== 55 || dsoCut !== 0)) advAcc.open = true;
  document.querySelectorAll('.preset-btn').forEach(el => el.classList.remove('active'));
  if (btn) {
    btn.classList.add('active');
    const lbl = document.getElementById('activeScenarioLabel');
    if (lbl) lbl.textContent = `Aktif: ${btn.dataset?.name || 'Baz Senaryo'}`;
  }
  recalculate();
}

function resetToBaselineScenario() {
  const bazBtn = document.getElementById('btnPresetBaz');
  applyPreset(0, 0, 0, 55, 0, bazBtn);
  const lbl = document.getElementById('activeScenarioLabel');
  if (lbl) lbl.textContent = 'Aktif: Baz Senaryo';
}

function onManualSlider() {
  document.querySelectorAll('.preset-btn').forEach(el => el.classList.remove('active'));
  document.getElementById('activeScenarioLabel').textContent = 'Aktif: Özel Simülasyon';
  recalculate();
}

function _syncNumInput(numId, val) {
  const el = document.getElementById(numId);
  if (!el) return;
  if (typeof document !== 'undefined' && document.activeElement === el) return;
  el.value = String(val);
}

function _syncQuickPills(sliderId, val) {
  if (typeof document === 'undefined' || typeof document.querySelectorAll !== 'function') return;
  document.querySelectorAll(`.quick-pill[data-target="${sliderId}"]`).forEach(btn => {
    const bVal = Number(btn.dataset.val);
    btn.classList.toggle('active', Math.abs(bVal - Number(val)) < 1e-6);
  });
}

function syncNumericToSlider(sliderId, rawVal, mode) {
  const sl = document.getElementById(sliderId);
  if (!sl) return;
  const parsed = Number(rawVal);
  if (!Number.isFinite(parsed)) return;
  const lo = sl.min !== '' ? Number(sl.min) : -Infinity;
  const hi = sl.max !== '' ? Number(sl.max) : Infinity;
  const clamped = Math.min(Math.max(parsed, lo), hi);
  sl.value = String(clamped);
  if (mode === 'deal') recalcDeal();
  else if (mode === 'manual') onManualSlider();
  else recalculate();
}

function setSliderQuick(sliderId, val, mode) {
  const sl = document.getElementById(sliderId);
  if (!sl) return;
  sl.value = String(val);
  if (mode === 'deal') recalcDeal();
  else if (mode === 'manual') onManualSlider();
  else if (mode === 'cfo') onCfoParamChange();
  else recalculate();
}

function formatDeltaText(diff, digits, suffix) {
  if (Math.abs(diff) < 0.01) return 'Baz durum (şok yok)';
  return `Baz’a göre: ${fmtSigned(diff, digits, suffix)}`;
}

function recalculate() {
  const fx = Number(document.getElementById('slFx').value);
  const rate = Number(document.getElementById('slRate').value);
  const ppi = Number(document.getElementById('slPpi').value);
  const commodity = Number(document.getElementById('slCommodity')?.value ?? 0);
  const pass = Number(document.getElementById('slPass').value);
  const dsoCut = Number(document.getElementById('slDsoCut').value);
  const churn = Number(document.getElementById('slChurn').value);

  document.getElementById('valFx').textContent = fx === 0 ? 'Şok yok (0%)' : `${fx > 0 ? '+' : ''}${fx}%`;
  document.getElementById('valRate').textContent = rate === 0 ? 'Şok yok (0 puan)' : `${rate > 0 ? '+' : ''}${rate} puan`;
  document.getElementById('valPpi').textContent = ppi === 0 ? 'Şok yok (0%)' : `+${ppi.toFixed(1)}%`;
  const valComEl = document.getElementById('valCommodity');
  if (valComEl) valComEl.textContent = commodity === 0 ? 'Şok yok (%0)' : `${commodity > 0 ? '+' : ''}${commodity}%`;
  document.getElementById('valPass').textContent = `%${pass}`;
  document.getElementById('valDsoCut').textContent = dsoCut === 0 ? 'Değişiklik yok' : `${dsoCut} gün`;
  document.getElementById('valChurn').textContent = churn === 0 ? 'Kayıp yok (%0)' : `-%${churn} tonaj`;
  _syncNumInput('numFx', fx);
  _syncNumInput('numRate', rate);
  _syncNumInput('numPpi', ppi);
  _syncNumInput('numCommodity', commodity);
  _syncNumInput('numPass', pass);
  _syncNumInput('numDsoCut', dsoCut);
  _syncNumInput('numChurn', churn);
  _syncQuickPills('slCommodity', commodity);
  _syncQuickPills('slDsoCut', dsoCut);

  const sim = computeScenario(fx, rate, ppi, pass, dsoCut, churn, commodity);
  const noActionSim = computeScenario(fx, rate, ppi, 55, 0, 0, commodity);
  const actionCashGain = sim.ocf - noActionSim.ocf;
  const actionBox = document.getElementById('actionImpactBox');
  if (pass > 55 || dsoCut < 0 || churn > 0) {
    let breakEvenChurn = 0;
    for (let c = 0; c <= 40; c++) {
      const testSim = computeScenario(fx, rate, ppi, pass, dsoCut, c);
      if (testSim.ebitda >= noActionSim.ebitda) breakEvenChurn = c;
    }
    actionBox.style.display = 'block';
    const churnTxt = churn > 0 ? ` (-%${churn} hacim kaybı dahil)` : '';
    const beTxt = (pass > 55 || dsoCut < 0) ? ` <br/><span>FAVÖK başabaş hacim kaybı toleransı: <strong>%${breakEvenChurn}</strong>.</span>` : '';
    actionBox.innerHTML = `<strong>Karşı Aksiyon Kazanımı${churnTxt}:</strong> Seçtiğiniz fiyatlama (%${pass}) ve DSO (${dsoCut} gün) aksiyonları, aynı stres şoku altında aylık nakit akışını <strong>${fmtSigned(actionCashGain, 2, ' M₺')}</strong> etkiliyor.${beTxt}`;
  } else {
    actionBox.style.display = 'none';
  }

  const latest = DATA.summary.latest_month_snapshot;
  const cfo = getCfoParams();
  const sev = getSeverityOf(sim);
  const badge = document.getElementById('liveSeverityBadge');
  badge.className = `pill pill-${sev}`;
  badge.textContent = sev;

  const cfoStrip = document.getElementById('cfoLiveImpactStrip');
  if (cfoStrip) {
    const nwcMonthly = (sim.nwc - BASE_SIM.nwc) / cfo.nwcMonths;
    const zeroShockNote = (fx === 0 && rate === 0 && ppi === 0)
      ? ' · <em>Baz Senaryo (0 şok) seçili — kur ve NWC şok etkisini görmek için A, B veya C stres senaryosunu seçin.</em>'
      : '';
    const fixedNote = cfo.fixedDebtInt > 0 ? ` (+${fmt(cfo.fixedDebtInt, 1)} sabit borç)` : '';
    const tmsTag = sim.isTms29 ? ` · <span class="warn"><strong>TMS 29:</strong> Reel Kur ${fmtSigned(sim.effFxPct, 1, '%')} (Yİ-ÜFE çifte sayımı kapalı)</span>` : '';
    cfoStrip.innerHTML = `<strong>Aktif Bilanço Etkisi:</strong> İthal Girdi <strong>%${Math.round(cfo.importShare * 100)}</strong> · D&amp;A <strong>${fmt(cfo.daMonthly, 1)} M₺/ay</strong> · Toplam Fin. Maliyeti <strong>${fmt(sim.finCost, 2)} M₺/ay</strong>${fixedNote} · NWC Yayılımı <strong>${fmtSigned(-nwcMonthly, 2, ' M₺/ay')}</strong> (${cfo.nwcMonths} ay) · Bilanço FX Stok Etkisi <strong class="${sim.fxBalanceImpact < 0 ? 'neg' : 'pos'}">${fmtSigned(sim.fxBalanceImpact, 1, ' M₺')}</strong>${tmsTag}${zeroShockNote}`;
  }

  const u = getDisplayUnit();
  const kpiGridEl = document.getElementById('kpiGrid');
  if (kpiGridEl) {
    const ocfDiff = sim.ocf - BASE_SIM.ocf;
    const ocfDeltaKpi = Math.abs(ocfDiff) < 0.01 ? 'Baz durum (şok yok)' : `Baz’a göre: ${fmtTlSigned(ocfDiff, 2)}`;
    const kpis = [
      { label: 'Brüt Marj (Yenileme)', value: '%' + fmt(sim.gmPct, 1), delta: formatDeltaText(sim.gmPct - BASE_SIM.gmPct, 1, ' puan'), cls: Math.abs(sim.gmPct - BASE_SIM.gmPct) < 0.01 ? '' : (sim.gmPct >= BASE_SIM.gmPct ? 'pos' : 'neg') },
      { label: 'Simüle Aylık FAVÖK', value: fmtTl(sim.ebitda, 2), delta: 'EBIT (FAVÖK−D&A): ' + fmtTl(sim.ebit, 2), cls: Math.abs(sim.ebitda - BASE_SIM.ebitda) < 0.01 ? '' : (sim.ebitda >= BASE_SIM.ebitda ? 'pos' : 'neg') },
      { label: 'Simüle DSO Vadesi', value: fmt(sim.dso, 1) + ' gün', delta: formatDeltaText(sim.dso - BASE_SIM.dso, 1, ' gün'), cls: Math.abs(sim.dso - BASE_SIM.dso) < 0.01 ? '' : (sim.dso <= BASE_SIM.dso ? 'pos' : 'neg') },
      { label: 'İşletme Nakit Akışı', value: fmtTl(sim.ocf, 2), delta: ocfDeltaKpi, cls: sim.ocf >= 0 ? 'pos' : 'neg' },
    ];
    kpiGridEl.innerHTML = kpis.map(k => {
      const accentCls = k.cls === 'pos' ? 'kpi-pos' : (k.cls === 'neg' ? 'kpi-neg' : 'kpi-accent');
      return `
      <div class="kpi-card ${accentCls}">
        <div class="kpi-label">${k.label}</div>
        <div class="kpi-value ${k.cls}">${k.value}</div>
        <div class="kpi-delta">${k.delta}</div>
      </div>`;
    }).join('');
  }

  const volLabel = (typeof ACTIVE_BIST_TICKER !== 'undefined' && ACTIVE_BIST_TICKER) ? 'Satış Hacmi Endeksi' : 'Satış Hacmi (Ton)';
  const rows = [
    [volLabel, BASE_SIM.vol, sim.vol, true, false, ''],
    [`Aylık Ciro (${u.label})`, BASE_SIM.rev / u.div, sim.rev / u.div, true, true, ''],
    ['Brüt Kâr Marjı — Yenileme Maliyeti (%)', BASE_SIM.gmPct, sim.gmPct, true, true, 'Eski stok maliyeti yerine güncel kur ve girdi fiyatıyla yeniden üretim maliyetine göre hesaplanan gerçek brüt marj.'],
    [`Aylık FAVÖK (${u.label})`, BASE_SIM.ebitda / u.div, sim.ebitda / u.div, true, true, 'Faiz, vergi ve amortisman (D&A) öncesi operasyonel kâr; işin çekirdek nakit üretme gücünü gösterir.'],
    [`Aylık Faaliyet Kârı — EBIT (${u.label})`, BASE_SIM.ebit / u.div, sim.ebit / u.div, true, false, 'FAVÖK’ten nakit dışı amortisman (D&A) düşüldükten sonra kalan esas faaliyet kârı.'],
    ['Tahsilat Vadesi — DSO (Gün)', BASE_SIM.dso, sim.dso, false, true, 'Kesilen faturaların ortalama kaç günde tahsil edildiğini gösterir; her ek gün kredi ihtiyacını artırır.'],
    [`Net İşletme Sermayesi (${u.label})`, BASE_SIM.nwc / u.div, sim.nwc / u.div, false, false, 'Alacaklar + Stoklar − Ticari Borçlar; işi döndürmek için bilançoda bağlı tutulan toplam nakit sermaye.'],
    [`Toplam Aylık Finansman Maliyeti (${u.label})`, BASE_SIM.finCost / u.div, sim.finCost / u.div, false, false, 'İşletme sermayesinin krediyle fonlanan kısmına ödenen aylık faiz ile sabit borç faizlerinin toplamı.'],
    [`Aylık Vergi Öncesi Kâr — EBT (${u.label})`, BASE_SIM.ebt / u.div, sim.ebt / u.div, true, false, 'Faaliyet kârından (EBIT) aylık finansman giderleri düşüldükten sonra kalan tek seferlik kur farkı hariç kâr.'],
    [`İşletme Nakit Akışı — OCF (${u.label})`, BASE_SIM.ocf / u.div, sim.ocf / u.div, true, true, 'FAVÖK’ten aylık faiz ve NWC artışının nakit yükü düşüldükten sonra işletmenin ürettiği net nakit.'],
    [`Bilanço Kur Farkı — Tek Seferlik Stok (${u.label})`, BASE_SIM.fxBalanceImpact / u.div, sim.fxBalanceImpact / u.div, true, false, 'Açık döviz pozisyonunun kur şoku anında bilançoya yazdığı tek seferlik değerleme etkisi; aylık akışa eklenmez.'],
    [`Çeyreklik Net EBT — 3 Ay + Kur Farkı (${u.label})`, BASE_SIM.quarterlyEbtAfterFx / u.div, sim.quarterlyEbtAfterFx / u.div, true, false, '3 aylık vergi öncesi kâr toplamına tek seferlik bilanço kur farkının eklendiği çeyreklik görünüm.'],
  ];
  document.getElementById('simTableBody').innerHTML = rows.map(([label, bVal, sVal, higherBetter, isCore, tip]) => {
    const diff = sVal - bVal;
    const isZero = Math.abs(diff) < 0.01;
    const good = higherBetter ? diff >= -0.01 : diff <= 0.01;
    const cls = isZero ? '' : (good ? 'pos' : 'neg');
    const diffTxt = isZero ? '—' : fmtSigned(diff, 2);
    return `
      <tr class="${isCore ? 'sim-row-core' : 'sim-row-detail'}">
        <td>${label}${termTip(tip)}</td>
        <td class="num">${fmt(bVal, 2)}</td>
        <td class="num" style="font-weight:700;">${fmt(sVal, 2)}</td>
        <td class="num ${cls}" style="font-weight:700;">${diffTxt}</td>
      </tr>
    `;
  }).join('');

  renderBarChart(sim);
  renderSegments(sim, fx, rate, ppi, pass, dsoCut);
  renderCashProjection(sim);
  renderAgentSection(sim, { fx, rate, ppi, pass, dsoCut, churn, commodity });
}

const SEASONALITY_12M = [0.92, 0.95, 1.00, 1.04, 1.08, 1.10, 1.06, 1.03, 1.05, 1.01, 0.96, 0.90];

function compute12mCashSummary(sim) {
  const creditLimit = Number(document.getElementById('slCreditLimit')?.value ?? 450);
  const initCash = Number(document.getElementById('slInitCash')?.value ?? 50);
  const debtRepay = Number(document.getElementById('slDebtRepay')?.value ?? 8);
  const cfo = getCfoParams();

  const nwcDeltaTotal = sim.nwc - BASE_SIM.nwc;
  const nwcMonthlyShock = nwcDeltaTotal / cfo.nwcMonths;
  let cumCash = initCash;
  let qtrEbtAcc = 0;
  let qtrFinCostAcc = 0;
  let totalTaxOutflow = 0;
  const points = [];
  let maxCreditNeed = 0;
  let firstBreachMonth = null;
  let minCumCash = initCash;

  for (let m = 1; m <= 12; m++) {
    const seas = SEASONALITY_12M[m - 1];
    const mEbitda = sim.ebitda * seas;
    const mFinCost = sim.nwcFinCost * (0.85 + 0.15 * seas) + cfo.fixedDebtInt;
    const mEbt = (mEbitda - cfo.daMonthly) - mFinCost;
    qtrEbtAcc += mEbt;
    qtrFinCostAcc += mFinCost;
    let taxOutflow = 0;
    if (m % 3 === 0) {
      const fgkAddBack = cfo.fgkEnabled ? (qtrFinCostAcc * 0.10) : 0;
      const taxableQtrEbt = qtrEbtAcc + fgkAddBack;
      taxOutflow = taxableQtrEbt > 0 ? taxableQtrEbt * cfo.corpTaxRate : 0;
      totalTaxOutflow += taxOutflow;
      qtrEbtAcc = 0;
      qtrFinCostAcc = 0;
    }
    const shockThisMonth = m <= cfo.nwcMonths ? nwcMonthlyShock : 0;
    const mOcf = mEbitda - mFinCost - shockThisMonth;
    const netCf = mOcf - debtRepay - taxOutflow;
    cumCash += netCf;
    const activeNwc = BASE_SIM.nwc + (Math.min(m, cfo.nwcMonths) / cfo.nwcMonths) * nwcDeltaTotal;
    const creditNeed = activeNwc * cfo.creditShare + Math.max(-cumCash, 0);
    if (creditNeed > maxCreditNeed) maxCreditNeed = creditNeed;
    if (cumCash < minCumCash) minCumCash = cumCash;
    if (firstBreachMonth === null && creditNeed > creditLimit) firstBreachMonth = m;
    points.push({ m, netCf, cumCash, creditNeed, taxOutflow });
  }

  const utilPct = (maxCreditNeed / Math.max(creditLimit, 1)) * 100.0;
  const finalCash = points[11].cumCash;
  const breachAmt = Math.max(maxCreditNeed - creditLimit, 0);
  return { creditLimit, initCash, debtRepay, points, maxCreditNeed, firstBreachMonth, minCumCash, utilPct, finalCash, breachAmt, totalTaxOutflow };
}

function renderCashProjection(sim) {
  const svg = document.getElementById('cashProjChart');
  const kpiWrap = document.getElementById('cashProjKpis');
  const alertBox = document.getElementById('cashProjAlert');
  const pill = document.getElementById('creditLimitPill');
  if (!svg || !kpiWrap || !alertBox) return;

  const { creditLimit, initCash, debtRepay, points, maxCreditNeed, firstBreachMonth, minCumCash, utilPct, finalCash, breachAmt } = compute12mCashSummary(sim);

  const u = getDisplayUnit();
  const lblLim = document.getElementById('valCreditLimit');
  const lblCash = document.getElementById('valInitCash');
  const lblDebt = document.getElementById('valDebtRepay');
  if (lblLim) lblLim.textContent = fmtTl(creditLimit, creditLimit >= 1000 ? 1 : 0);
  if (lblCash) lblCash.textContent = fmtTl(initCash, initCash >= 1000 ? 1 : 0);
  if (lblDebt) lblDebt.textContent = `${fmtTl(debtRepay, debtRepay >= 1000 ? 1 : 0)}/ay`;
  _syncNumInput('numCreditLimit', creditLimit);
  _syncNumInput('numInitCash', initCash);
  _syncNumInput('numDebtRepay', debtRepay);

  if (pill) {
    if (firstBreachMonth !== null) {
      pill.className = 'pill pill-KRİTİK';
      pill.textContent = `LİMİT AŞIMI (AY ${firstBreachMonth})`;
    } else if (utilPct >= 85) {
      pill.className = 'pill pill-YÜKSEK';
      pill.textContent = `LİMİT SINIRDA (%${fmt(utilPct, 0)})`;
    } else {
      pill.className = 'pill pill-DÜŞÜK';
      pill.textContent = `LİMİT GÜVENLİ (%${fmt(utilPct, 0)})`;
    }
  }

  kpiWrap.innerHTML = [
    { label: '12. Ay Kümülatif Nakit', value: fmtTl(finalCash, 2), delta: `En düşük bakiye: ${fmtTl(minCumCash, 1)}`, cls: finalCash >= 0 ? 'pos' : 'neg' },
    { label: 'Pik Kredi İhtiyacı', value: fmtTl(maxCreditNeed, 2), delta: `Banka limiti: ${fmtTl(creditLimit, creditLimit >= 1000 ? 1 : 0)}`, cls: breachAmt > 0 ? 'neg' : 'pos' },
    { label: 'Maks. Limit Doluluğu', value: `%${fmt(utilPct, 0)}`, delta: breachAmt > 0 ? `+${fmtTl(breachAmt, 1)} ek limit gerekli` : `${fmtTl(creditLimit - maxCreditNeed, 1)} boş kapasite`, cls: utilPct > 100 ? 'neg' : (utilPct >= 85 ? 'warn' : 'pos') },
    { label: 'İlk Limit Aşımı', value: firstBreachMonth ? `${firstBreachMonth}. Ay` : 'Aşım Yok', delta: 'Mevsimsellik + D&A vergi kalkanı + itfa', cls: firstBreachMonth ? 'neg' : 'pos' },
  ].map(k => `
    <div class="deal-kpi">
      <div class="kpi-label">${k.label}</div>
      <div class="kpi-value ${k.cls}">${k.value}</div>
      <div class="kpi-delta">${k.delta}</div>
    </div>
  `).join('');

  // Render 12-month SVG: Credit Need bars vs Credit Limit dashed line + Cumulative Cash line
  const W = 1160, H = 240, padL = 52, padR = 24, padT = 22, padB = 34;
  const plotW = W - padL - padR, plotH = H - padT - padB;
  const allVals = [...points.map(p => p.creditNeed), ...points.map(p => p.cumCash), creditLimit, 0];
  const minV = Math.min(...allVals, -50);
  const maxV = Math.max(...allVals, creditLimit * 1.12);
  const yOf = v => padT + ((maxV - v) / Math.max(maxV - minV, 1)) * plotH;
  const y0 = yOf(0);
  const yLim = yOf(creditLimit);
  const colW = plotW / 12;

  let html = '';
  for (let g = 0; g <= 4; g++) {
    const v = minV + (g / 4) * (maxV - minV);
    const y = yOf(v);
    html += `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="var(--chart-grid)" />`;
    html += `<text x="${padL - 8}" y="${(y + 4).toFixed(1)}" text-anchor="end" fill="var(--muted)" font-size="10">${fmt(v / u.div, u.div > 1 ? 1 : 0)}</text>`;
  }
  html += `<line x1="${padL}" y1="${y0.toFixed(1)}" x2="${W - padR}" y2="${y0.toFixed(1)}" stroke="var(--chart-axis)" stroke-width="1.2" />`;

  const cashPts = [];
  points.forEach((p, i) => {
    const cx = padL + i * colW + colW / 2;
    const barW = Math.min(colW * 0.42, 34);
    const by = Math.min(yOf(p.creditNeed), y0);
    const bh = Math.max(Math.abs(yOf(p.creditNeed) - y0), 2);
    const barColor = p.creditNeed > creditLimit ? 'var(--red)' : 'var(--accent)';
    html += `<rect x="${(cx - barW / 2).toFixed(1)}" y="${by.toFixed(1)}" width="${barW.toFixed(1)}" height="${bh.toFixed(1)}" rx="3" fill="${barColor}" opacity="0.82" />`;
    html += `<text x="${cx.toFixed(1)}" y="${H - 10}" text-anchor="middle" fill="var(--muted)" font-size="11">Ay ${p.m}</text>`;
    cashPts.push(`${cx.toFixed(1)},${yOf(p.cumCash).toFixed(1)}`);
  });

  html += `<line x1="${padL}" y1="${yLim.toFixed(1)}" x2="${W - padR}" y2="${yLim.toFixed(1)}" stroke="var(--red)" stroke-width="1.8" stroke-dasharray="6,4" />`;
  html += `<text x="${W - padR - 4}" y="${(yLim - 6).toFixed(1)}" text-anchor="end" fill="var(--red)" font-size="11" font-weight="700">Banka Kredi Limiti: ${fmtTl(creditLimit, creditLimit >= 1000 ? 1 : 0)}</text>`;
  html += `<polyline fill="none" stroke="var(--green)" stroke-width="2.6" points="${cashPts.join(' ')}" />`;
  points.forEach((p, i) => {
    const cx = padL + i * colW + colW / 2;
    html += `<circle cx="${cx.toFixed(1)}" cy="${yOf(p.cumCash).toFixed(1)}" r="3.5" fill="var(--green)" />`;
  });
  svg.innerHTML = html;

  if (firstBreachMonth !== null) {
    alertBox.className = 'verdict-box verdict-bad';
    alertBox.innerHTML = `<strong>Banka Kredi Limiti Uyarısı:</strong> Mevcut stres ve mevsimsellik altında <strong>${firstBreachMonth}. ayda</strong> toplam kredi ihtiyacı <strong>${fmtTl(creditLimit, creditLimit >= 1000 ? 1 : 0)}</strong> banka limitini aşıyor (12 aylık pik: <strong>${fmtTl(maxCreditNeed, 1)}</strong>, açık: <strong>+${fmtTl(breachAmt, 1)}</strong>). Limit aşımını önlemek için <strong>DSO vadesini kısaltın</strong> veya en geç ${Math.max(firstBreachMonth - 1, 1)}. ay sonunda ek kredi/DBS limiti tanımlayın.`;
  } else if (utilPct >= 85) {
    alertBox.className = 'verdict-box verdict-warn';
    alertBox.innerHTML = `<strong>Likidite Tamponu Daralıyor:</strong> 12 ay boyunca limit aşımı yok ancak pik kredi kullanımı <strong>%${fmt(utilPct, 0)}</strong> (${fmtTl(maxCreditNeed, 1)}) seviyesine ulaşıyor. Beklenmeyen bir kur/tahsilat gecikmesine karşı en az <strong>${fmtTl(creditLimit * 0.15, 1)}</strong> yedek DBS/rotatif kredi hattı hazır tutulmalı.`;
  } else {
    alertBox.className = 'verdict-box verdict-ok';
    alertBox.innerHTML = `<strong>12 Aylık Likidite Dengesi Sağlıklı:</strong> Mevsimsellik, çeyreklik vergi çıkışı ve aylık ${fmtTl(debtRepay, debtRepay >= 1000 ? 1 : 0)} anapara itfası dahil edildiğinde pik kredi kullanımı <strong>${fmtTl(maxCreditNeed, 1)}</strong> (%${fmt(utilPct, 0)} doluluk) ile güvenli sınırlar içinde kalıyor.`;
  }
}

function renderBarChart(sim) {
  const svg = document.getElementById('barChart');
  if (!svg) return;
  const u = getDisplayUnit();
  const safeN = v => Number.isFinite(v) ? v / u.div : 0;
  const metrics = [
    { name: `FAVÖK (${u.short})`, base: safeN(BASE_SIM.ebitda), sim: safeN(sim.ebitda) },
    { name: `Aylık EBT (${u.short})`, base: safeN(BASE_SIM.ebt), sim: safeN(sim.ebt) },
    { name: `Nakit Akışı (${u.short})`, base: safeN(BASE_SIM.ocf), sim: safeN(sim.ocf) },
    { name: `Kur Farkı (${u.short})`, base: safeN(BASE_SIM.fxBalanceImpact), sim: safeN(sim.fxBalanceImpact) },
  ];
  const allVals = metrics.flatMap(m => [m.base, m.sim, 0]);
  const minV = Math.min(...allVals, -20);
  const maxV = Math.max(...allVals, 20);
  const span = Math.max(maxV - minV, 1e-6);
  const padT = 22, padB = 30, h = 190 - padT - padB;
  const yScale = v => padT + ((maxV - v) / span) * h;
  const y0 = yScale(0);

  let html = `<line x1="24" y1="${y0.toFixed(1)}" x2="620" y2="${y0.toFixed(1)}" stroke="var(--chart-axis)" stroke-dasharray="4,4" />`;
  metrics.forEach((m, i) => {
    const gx = 52 + i * 148;
    const bY = Math.min(yScale(m.base), y0), bH = Math.abs(yScale(m.base) - y0);
    const sY = Math.min(yScale(m.sim), y0), sH = Math.abs(yScale(m.sim) - y0);
    const sColor = m.sim >= 0 ? 'var(--green)' : 'var(--red)';
    const bLblY = Math.min(Math.max(m.base >= 0 ? bY - 5 : bY + bH + 12, 12), 166);
    const sLblY = Math.min(Math.max(m.sim >= 0 ? sY - 5 : sY + sH + 12, 12), 166);
    html += `
      <rect x="${gx}" y="${bY.toFixed(1)}" width="32" height="${Math.max(bH, 2).toFixed(1)}" rx="3" fill="var(--chart-bar-base)" />
      <rect x="${gx + 38}" y="${sY.toFixed(1)}" width="32" height="${Math.max(sH, 2).toFixed(1)}" rx="3" fill="${sColor}" />
      <text x="${gx + 16}" y="${bLblY.toFixed(1)}" text-anchor="middle" fill="var(--muted)" font-size="10">${fmt(m.base, 1)}</text>
      <text x="${gx + 54}" y="${sLblY.toFixed(1)}" text-anchor="middle" fill="var(--text-strong)" font-size="11" font-weight="700">${fmt(m.sim, 1)}</text>
      <text x="${gx + 35}" y="180" text-anchor="middle" fill="var(--text)" font-size="11" font-weight="600">${m.name}</text>
    `;
  });
  svg.innerHTML = html;
}

function renderLegend() {
  const el = document.getElementById('trendLegend');
  el.innerHTML = SERIES_META.map((m, idx) => `
    <button class="legend-btn ${m.visible ? '' : 'off'}" onclick="toggleSeries(${idx})">
      <span class="legend-dot" style="background:${m.color}"></span>${m.label}
    </button>
  `).join('');
}

function toggleSeries(idx) {
  SERIES_META[idx].visible = !SERIES_META[idx].visible;
  renderLegend();
  renderTrendChart();
}

function renderTrendChart() {
  const svg = document.getElementById('trendChart');
  const ts = DATA.timeseries;
  const W = 1200, H = 270, padL = 45, padR = 45, padT = 20, padB = 34;
  const plotW = W - padL - padR, plotH = H - padT - padB;
  const xOf = i => padL + (i / Math.max(ts.length - 1, 1)) * plotW;

  const ranges = {};
  SERIES_META.forEach(m => {
    const vals = ts.map(r => Number(r[m.key])).filter(v => !isNaN(v));
    if (!vals.length) { ranges[m.key] = [0, 100]; return; }
    const lo = m.min !== undefined ? Math.min(m.min, ...vals) : Math.min(...vals) * 0.94;
    const hi = m.key === 'gross_margin_pct' ? Math.max(32, ...vals) : Math.max(...vals) * 1.06;
    ranges[m.key] = [lo, Math.max(hi, lo + 1)];
  });

  const makePath = (key, color) => {
    const [minV, maxV] = ranges[key] || [0, 100];
    const pts = ts.map((r, i) => {
      const v = Number(r[key]);
      if (isNaN(v)) return null;
      const y = padT + ((maxV - v) / Math.max(maxV - minV, 1e-6)) * plotH;
      return `${xOf(i).toFixed(1)},${y.toFixed(1)}`;
    }).filter(Boolean).join(' ');
    return pts ? `<polyline fill="none" stroke="${color}" stroke-width="2.5" points="${pts}" />` : '';
  };

  let html = '';
  for (let g = 0; g <= 4; g++) {
    const y = padT + (g / 4) * plotH;
    html += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="var(--chart-grid)" />`;
  }
  ts.forEach((r, i) => {
    if (i % 6 === 0 || i === ts.length - 1) {
      html += `<text x="${xOf(i)}" y="${H - 10}" text-anchor="middle" fill="var(--muted)" font-size="11">${r.date.slice(0, 7)}</text>`;
    }
  });

  SERIES_META.forEach(m => {
    if (m.visible) html += makePath(m.key, m.color);
  });

  html += `<line id="hoverLine" x1="0" y1="${padT}" x2="0" y2="${H - padB}" stroke="var(--muted)" stroke-dasharray="3,3" visibility="hidden" />`;
  html += `<rect id="hoverOverlay" x="${padL}" y="${padT}" width="${plotW}" height="${plotH}" fill="transparent" style="cursor:crosshair;" />`;
  svg.innerHTML = html;

  const overlay = document.getElementById('hoverOverlay');
  const hoverLine = document.getElementById('hoverLine');
  const tooltip = document.getElementById('trendTooltip');
  const wrap = document.getElementById('trendWrap');

  const showTrendAt = (clientX) => {
    const rect = svg.getBoundingClientRect();
    const relX = ((clientX - rect.left) / rect.width) * W;
    const ratio = Math.min(Math.max((relX - padL) / plotW, 0), 1);
    const idx = Math.round(ratio * (ts.length - 1));
    const row = ts[idx];
    const cx = xOf(idx);

    hoverLine.setAttribute('x1', cx);
    hoverLine.setAttribute('x2', cx);
    hoverLine.setAttribute('visibility', 'visible');

    tooltip.innerHTML = `
      <div class="tooltip-title">${row.date.slice(0, 7)}</div>
      ${SERIES_META.map(m => `
        <div class="tooltip-row">
          <span style="color:${m.color};">${m.label}</span>
          <strong>${fmt(row[m.key], m.key === 'dso_days' ? 1 : 2)}${m.suffix}</strong>
        </div>
      `).join('')}
    `;
    tooltip.style.display = 'block';
    const wrapRect = wrap.getBoundingClientRect();
    let leftPx = clientX - wrapRect.left + 14;
    if (leftPx + 220 > wrapRect.width) leftPx = clientX - wrapRect.left - 220;
    tooltip.style.left = `${Math.max(leftPx, 8)}px`;
    tooltip.style.top = '12px';
  };
  const hideTrend = () => {
    hoverLine.setAttribute('visibility', 'hidden');
    tooltip.style.display = 'none';
  };
  overlay.addEventListener('mousemove', (evt) => showTrendAt(evt.clientX));
  overlay.addEventListener('mouseleave', hideTrend);
  overlay.addEventListener('touchstart', (evt) => {
    if (evt.touches && evt.touches[0]) showTrendAt(evt.touches[0].clientX);
  }, { passive: true });
  overlay.addEventListener('touchmove', (evt) => {
    if (evt.touches && evt.touches[0]) showTrendAt(evt.touches[0].clientX);
  }, { passive: true });
}

let DEAL_CURRENCY = 'TRY';

function setDealCurrency(cur) {
  DEAL_CURRENCY = cur;
  ['TRY', 'USD', 'EUR'].forEach(c => {
    const btn = document.getElementById('btnCur' + c);
    if (btn) btn.classList.toggle('active', c === cur);
  });
  const rateSlider = document.getElementById('slDealRate');
  const rateNum = document.getElementById('numDealRate');
  if (rateSlider) {
    if (cur === 'TRY') {
      rateSlider.min = 20; rateSlider.max = 75;
      rateSlider.value = Math.min(Math.max(Math.round(DATA.base_params.base_loan_rate * 2) / 2, 20), 75);
    } else if (cur === 'USD') {
      rateSlider.min = 4; rateSlider.max = 20;
      rateSlider.value = 9.5;
    } else {
      rateSlider.min = 4; rateSlider.max = 20;
      rateSlider.value = 8.5;
    }
    if (rateNum) {
      rateNum.min = rateSlider.min;
      rateNum.max = rateSlider.max;
    }
  }
  recalcDeal();
}

function initDealDefaults() {
  const b = DATA.base_params;
  const gmVal = Number.isFinite(b.base_gm_pct) ? b.base_gm_pct : 24.0;
  document.getElementById('slDealGm').value = Math.min(Math.max(Math.round(gmVal * 2) / 2, -20), 65);
  document.getElementById('slDealRate').value = Math.min(Math.max(Math.round((b.base_loan_rate || 45) * 2) / 2, 20), 75);
}

let LAST_DEAL_SNAPSHOT = null;

function recalcDeal() {
  const amt = Number(document.getElementById('slDealAmt').value);
  const gmPct = Number(document.getElementById('slDealGm').value);
  const stdDays = Number(document.getElementById('slDealStd').value);
  const reqDays = Number(document.getElementById('slDealReq').value);
  const upfrontPct = Number(document.getElementById('slDealUpfront')?.value ?? 0);
  const ratePct = Number(document.getElementById('slDealRate').value);
  const discPct = Number(document.getElementById('slDealDisc').value);
  const custLimit = Number(document.getElementById('slDealCustLimit')?.value ?? 25);

  const latest = DATA.summary.latest_month_snapshot || { usd_try: 51.0, eur_try: 55.0 };
  let curInfo = `${fmt(amt, 1)} M₺`;
  if (DEAL_CURRENCY === 'USD') {
    const fxAmt = (amt * 1000) / (latest.usd_try || 51.0);
    curInfo = `${fmt(amt, 1)} M₺ (≈ ${fmt(fxAmt, 1)} bin $)`;
  } else if (DEAL_CURRENCY === 'EUR') {
    const fxAmt = (amt * 1000) / (latest.eur_try || 55.0);
    curInfo = `${fmt(amt, 1)} M₺ (≈ ${fmt(fxAmt, 1)} bin €)`;
  }

  document.getElementById('valDealAmt').textContent = curInfo;
  document.getElementById('valDealGm').textContent = `%${fmt(gmPct, 1)}`;
  document.getElementById('valDealStd').textContent = `${stdDays} gün`;
  document.getElementById('valDealReq').textContent = `${reqDays} gün`;
  const upEl = document.getElementById('valDealUpfront');
  if (upEl) {
    const effPreview = reqDays * (1.0 - upfrontPct / 100.0);
    upEl.textContent = upfrontPct === 0 ? `%0 (Efektif: ${reqDays} gün)` : `%${upfrontPct} peşin (Efektif: ${fmt(effPreview, 0)} gün)`;
  }
  const rateLabelEl = document.getElementById('lblDealRate');
  if (rateLabelEl) {
    rateLabelEl.textContent = DEAL_CURRENCY === 'TRY'
      ? 'Yıllık TL Ticari Kredi Faizi (EVDS 3)'
      : `Yıllık ${DEAL_CURRENCY} Döviz Fonlama Maliyeti`;
  }
  document.getElementById('valDealRate').textContent = `%${fmt(ratePct, 1)}`;
  document.getElementById('valDealDisc').textContent = `%${fmt(discPct, 1)}`;
  const custLimEl = document.getElementById('valDealCustLimit');
  if (custLimEl) custLimEl.textContent = custLimit <= 0 ? 'Kontrol kapalı' : `${fmt(custLimit, 1)} M₺`;

  _syncNumInput('numDealAmt', amt);
  _syncNumInput('numDealGm', gmPct);
  _syncNumInput('numDealStd', stdDays);
  _syncNumInput('numDealReq', reqDays);
  _syncNumInput('numDealUpfront', upfrontPct);
  _syncNumInput('numDealRate', ratePct);
  _syncNumInput('numDealDisc', discPct);
  _syncNumInput('numDealCustLimit', custLimit);
  _syncQuickPills('slDealStd', stdDays);
  _syncQuickPills('slDealReq', reqDays);
  _syncQuickPills('slDealUpfront', upfrontPct);
  _syncQuickPills('slDealDisc', discPct);
  _syncQuickPills('slDealCustLimit', custLimit);

  // Parçalı ödeme sonrası efektif ortalama vade & vadeli risk tutarı
  const effectiveDays = reqDays * (1.0 - upfrontPct / 100.0);
  const creditExposure = amt * (1.0 - upfrontPct / 100.0);
  const limitBreach = custLimit > 0 && creditExposure > custLimit;
  const limitOverAmt = limitBreach ? (creditExposure - custLimit) : 0;
  const reqUpfrontForLimit = limitBreach ? Math.min(Math.ceil(((amt - custLimit) / Math.max(amt, 0.01)) * 100), 100) : upfrontPct;

  const extraDays = effectiveDays - stdDays;
  const extraFinPct = (ratePct / 100.0) * (extraDays / 365.0) * 100.0;
  const extraFinAmt = amt * (extraFinPct / 100.0);
  const realNetGmPct = gmPct - extraFinPct;

  // 0 gün tam peşin vs. mevcut parçalı/vadeli teklif karşılaştırması
  const fullTermRate = (ratePct / 100.0) * (effectiveDays / 365.0);
  const breakEvenDiscPct = (fullTermRate / (1.0 + fullTermRate)) * 100.0;
  const cashFinSavingAmt = amt * fullTermRate;
  const cashDiscCostAmt = amt * (discPct / 100.0);
  const cashNetBenefitAmt = cashFinSavingAmt - cashDiscCostAmt;

  // Döviz endeksli fatura ise TL vadeliye kıyasla kur/faiz koruma avantajı
  const tlRefRate = DATA.base_params.base_loan_rate || 48.0;
  const fxIndexingAdvantageAmt = DEAL_CURRENCY === 'TRY'
    ? 0
    : amt * Math.max((tlRefRate - ratePct) / 100.0, 0) * (effectiveDays / 365.0);

  const dealKpis = [
    {
      label: 'Ek Vade Finansman Maliyeti',
      value: `${extraDays >= 0 ? '' : '-'}${fmt(Math.abs(extraFinAmt), 2)} M₺`,
      delta: `Efektif ${fmt(effectiveDays, 0)}g (${extraDays >= 0 ? '+' : ''}${fmt(extraDays, 0)}g) = ${fmtSigned(-extraFinPct, 1, ' puan')}`,
      cls: extraDays > 0 ? 'neg' : 'pos'
    },
    {
      label: 'Vade Sonrası Gerçek Marj',
      value: `%${fmt(realNetGmPct, 1)}`,
      delta: DEAL_CURRENCY === 'TRY'
        ? `Liste marjı: %${fmt(gmPct, 1)}`
        : `${DEAL_CURRENCY} endeksli koruma: +${fmt(fxIndexingAdvantageAmt, 2)} M₺`,
      cls: realNetGmPct >= 20 ? 'pos' : (realNetGmPct >= 15 ? 'warn' : 'neg')
    },
    {
      label: 'Başabaş Maks. Peşin İskonto',
      value: `%${fmt(breakEvenDiscPct, 1)}`,
      delta: `${fmt(effectiveDays, 0)} gün efektif vade için tavan`,
      cls: 'pos'
    },
    {
      label: custLimit > 0 ? 'Müşteri Risk Limiti Durumu' : 'Tam Peşin Ödeme Net Kazanımı',
      value: custLimit > 0
        ? (limitBreach ? `+${fmt(limitOverAmt, 1)} M₺ AŞIM` : `%${fmt((creditExposure / custLimit) * 100, 0)} Doluluk`)
        : `${fmtSigned(cashNetBenefitAmt, 2, ' M₺')}`,
      delta: custLimit > 0
        ? `Vadeli risk: ${fmt(creditExposure, 1)} / ${fmt(custLimit, 1)} M₺ · Peşin kazanç: ${fmtSigned(cashNetBenefitAmt, 2, ' M₺')}`
        : `%${fmt(discPct, 1)} iskonto ile mevcut vadeye kıyasla`,
      cls: custLimit > 0 ? (limitBreach ? 'neg' : ((creditExposure / custLimit) >= 0.85 ? 'warn' : 'pos')) : (cashNetBenefitAmt >= 0 ? 'pos' : 'neg')
    }
  ];

  document.getElementById('dealKpiGrid').innerHTML = dealKpis.map(k => `
    <div class="deal-kpi">
      <div class="kpi-label">${k.label}</div>
      <div class="kpi-value ${k.cls}">${k.value}</div>
      <div class="kpi-delta">${k.delta}</div>
    </div>
  `).join('');

  const splitNote = upfrontPct > 0
    ? ` (%${upfrontPct} peşinat efektif vadeyi ${reqDays} günden <strong>${fmt(effectiveDays, 0)} güne</strong> düşürüyor)`
    : '';
  const fxNote = DEAL_CURRENCY !== 'TRY'
    ? ` <strong>${DEAL_CURRENCY} endeksli fatura</strong> sayesinde TL vadeliye kıyasla <strong>+${fmt(fxIndexingAdvantageAmt, 2)} M₺</strong> finansman/kur koruması sağlanıyor.`
    : '';
  const limitWarnHtml = limitBreach
    ? `<div style="margin-bottom:6px;padding-bottom:6px;border-bottom:1px solid var(--bad-border);"><strong>Müşteri Kredi Limiti Aşımı (+${fmt(limitOverAmt, 1)} M₺):</strong> Bu teklifteki vadeli risk (<strong>${fmt(creditExposure, 1)} M₺</strong>) müşterinin kalan <strong>${fmt(custLimit, 1)} M₺</strong> risk limitini aşıyor. Onay için en az <strong>%${reqUpfrontForLimit} peşinat</strong>, DBS/teminat mektubu veya CFO limit artırımı gerekir.</div>`
    : '';

  const badge = document.getElementById('dealVerdictBadge');
  const box = document.getElementById('dealVerdictBox');
  let verdictCode = 'ONAY';
  let verdictPlain = '';
  if (limitBreach) {
    verdictCode = 'LİMİT AŞIMI';
    badge.className = 'pill pill-KRİTİK';
    badge.textContent = verdictCode;
    box.className = 'verdict-box verdict-bad';
    box.innerHTML = `${limitWarnHtml}<strong>Finansal Marj Özeti:</strong> Vade sonrası gerçek brüt marj <strong>%${fmt(realNetGmPct, 1)}</strong> (tavan peşin iskonto %${fmt(breakEvenDiscPct, 1)}).${fxNote}`;
    verdictPlain = `Müşteri kredi limiti +${fmt(limitOverAmt, 1)} M₺ aşılıyor; en az %${reqUpfrontForLimit} peşinat veya DBS/teminat mektubu şart.`;
  } else if (discPct > breakEvenDiscPct && effectiveDays > 0) {
    verdictCode = 'İSKONTO FAZLA';
    badge.className = 'pill pill-KRİTİK';
    badge.textContent = verdictCode;
    box.className = 'verdict-box verdict-bad';
    box.innerHTML = `<strong>Satış Masası Kararı — İskontoyu Düşürün:</strong> Önerilen <strong>%${fmt(discPct, 1)}</strong> peşin iskonto, ${fmt(effectiveDays, 0)} günlük efektif vadenin <strong>%${fmt(breakEvenDiscPct, 1)}</strong> başabaş tavanını aşıyor. Bu oran şirkete <strong>${fmt(cashNetBenefitAmt, 2)} M₺</strong> net kayıp yazar.${fxNote}`;
    verdictPlain = `Peşin iskonto (%${fmt(discPct, 1)}) başabaş tavanını (%${fmt(breakEvenDiscPct, 1)}) aşıyor; iskontoyu düşürün.`;
  } else if (realNetGmPct < 15.0) {
    verdictCode = 'MARJ KRİTİK';
    badge.className = 'pill pill-KRİTİK';
    badge.textContent = verdictCode;
    box.className = 'verdict-box verdict-bad';
    box.innerHTML = `<strong>Satış Masası Kararı — Fiyat Artışı, Peşinat veya Dövizli Fatura Şart:</strong> Ek ${fmt(extraDays, 0)} gün vade${splitNote} gerçek brüt marjı <strong>%${fmt(realNetGmPct, 1)}</strong> seviyesine eritiyor. Onay için fiyatı en az <strong>+%${fmt(Math.max(extraFinPct, 0), 1)}</strong> artırın, peşinatı yükseltin veya <strong>%${fmt(discPct, 1)}</strong> peşin iskonto teklif ederek <strong>+${fmt(cashNetBenefitAmt, 2)} M₺</strong> kazanın.${fxNote}`;
    verdictPlain = `Gerçek marj %${fmt(realNetGmPct, 1)} ile kritik bölgede; en az +%${fmt(Math.max(extraFinPct, 0), 1)} fiyat revizyonu veya peşinat artırımı gerekir.`;
  } else if (extraDays > 30) {
    verdictCode = 'KOŞULLU ONAY';
    badge.className = 'pill pill-YÜKSEK';
    badge.textContent = verdictCode;
    box.className = 'verdict-box verdict-warn';
    box.innerHTML = `<strong>Satış Masası Kararı — Peşinat / DBS / Döviz Endeksi Önerin:</strong> ${fmt(effectiveDays, 0)} gün efektif vade${splitNote} marjdan <strong>${fmt(extraFinPct, 1)} puan</strong> yiyor. Müşteriyi <strong>%${fmt(discPct, 1)}</strong> peşin iskontoya (tavan %${fmt(breakEvenDiscPct, 1)}) veya %30 peşinatlı parçalı ödemeye ikna edin.${fxNote}`;
    verdictPlain = `Koşullu onay: ${fmt(effectiveDays, 0)} gün efektif vade marjdan ${fmt(extraFinPct, 1)} puan yiyor; %${fmt(discPct, 1)} peşin iskonto veya %30 peşinat önerilir.`;
  } else {
    verdictCode = 'ONAY';
    badge.className = 'pill pill-DÜŞÜK';
    badge.textContent = verdictCode;
    box.className = 'verdict-box verdict-ok';
    box.innerHTML = `<strong>Satış Masası Kararı — Sağlıklı Teklif:</strong> Vade sonrası gerçek brüt marj <strong>%${fmt(realNetGmPct, 1)}</strong> ile güvenli bölgede${splitNote}.${fxNote} Tam peşin seçenekte <strong>%${fmt(discPct, 1)}</strong> iskonto ile ek <strong>+${fmt(cashNetBenefitAmt, 2)} M₺</strong> nakit avantajı elde edilir.`;
    verdictPlain = `Sağlıklı teklif (gerçek marj %${fmt(realNetGmPct, 1)}); tam peşinde %${fmt(discPct, 1)} iskonto ile +${fmt(cashNetBenefitAmt, 2)} M₺ ek nakit kazanımı.`;
  }

  LAST_DEAL_SNAPSHOT = {
    amt, curInfo, currency: DEAL_CURRENCY, gmPct, stdDays, reqDays, upfrontPct,
    effectiveDays, ratePct, discPct, custLimit, creditExposure, limitBreach, limitOverAmt,
    reqUpfrontForLimit, extraFinPct, realNetGmPct, breakEvenDiscPct, cashNetBenefitAmt,
    verdictCode, verdictPlain,
  };
}

function buildDealOfferSummary() {
  const d = LAST_DEAL_SNAPSHOT;
  if (!d) return '';
  const payPlan = d.upfrontPct > 0
    ? `%${d.upfrontPct} peşin + %${100 - d.upfrontPct} ${d.reqDays} gün vade (Efektif: ${fmt(d.effectiveDays, 0)} gün)`
    : `${d.reqDays} gün vadeli (Peşinat %0)`;
  const limitLine = d.custLimit > 0
    ? `• Müşteri Risk Limiti: ${fmt(d.creditExposure, 1)} / ${fmt(d.custLimit, 1)} M₺ (${d.limitBreach ? `AŞIM +${fmt(d.limitOverAmt, 1)} M₺ — min. %${d.reqUpfrontForLimit} peşinat/DBS` : 'Limit içi'})`
    : '• Müşteri Risk Limiti: Kontrol kapalı';
  return [
    `MakroView — Teklif & Vade Revizyon Özeti [${d.verdictCode}]`,
    `• Teklif Tutarı & Para Birimi: ${d.curInfo} (${d.currency} bazlı · Fonlama %${fmt(d.ratePct, 1)})`,
    `• Ödeme Planı: ${payPlan} (Standart hedef: ${d.stdDays} gün)`,
    `• Brüt Marj: Liste %${fmt(d.gmPct, 1)} → Vade Sonrası Gerçek Marj %${fmt(d.realNetGmPct, 1)} (${fmtSigned(-d.extraFinPct, 1, ' puan')})`,
    `• Peşin İskonto Alternatifi: %${fmt(d.discPct, 1)} (Başabaş tavan: %${fmt(d.breakEvenDiscPct, 1)} · Net etki: ${fmtSigned(d.cashNetBenefitAmt, 2, ' M₺')})`,
    limitLine,
    `• Karar: ${d.verdictPlain}`,
  ].join('\n');
}

function copyDealOfferSummary() {
  const txt = buildDealOfferSummary();
  if (!txt) return;
  const statusEl = document.getElementById('dealCopyStatus');
  const done = () => {
    if (statusEl) {
      statusEl.innerHTML = '<span class="pos"><strong>✓ Kopyalandı</strong> — e-posta, WhatsApp veya CRM’e yapıştırabilirsiniz.</span>';
      if (typeof setTimeout === 'function') {
        setTimeout(() => {
          if (statusEl) statusEl.textContent = 'WhatsApp, e-posta veya CRM notuna yapıştırmaya hazır özet';
        }, 2800);
      }
    }
  };
  if (typeof navigator !== 'undefined' && navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
    navigator.clipboard.writeText(txt).then(done).catch(done);
  } else {
    done();
  }
}


let ACTIVE_SEG_VIEW = 'customer';
let SEG_EDIT_MODE = false;

const DEFAULT_CUSTOMER_SEGMENTS = [
  { name: 'A — Büyük Sanayi / OEM Hesaplar', share: 0.44, dsoOff: 16, gmOff: -2.2, passFactor: 0.85, action: 'DBS geçişi + 7–14 gün kur eskalasyonu' },
  { name: 'B — Orta Ölçekli Üreticiler', share: 0.31, dsoOff: -4, gmOff: 0.8, passFactor: 1.00, action: '%2–3 peşin iskonto & kademeli vade kısaltma' },
  { name: 'C — Bölgesel Dağıtıcı & KOBİ', share: 0.15, dsoOff: -24, gmOff: 3.4, passFactor: 1.10, action: 'Kredi limiti kontrolü + hızlı tahsilat koruma' },
  { name: 'İhracat / Döviz Endeksli Müşteriler', share: 0.10, dsoOff: -26, gmOff: 2.6, passFactor: 1.35, action: 'Öncelikli büyüme & doğal FX hedge payını artır' },
];

const DEFAULT_PRODUCT_SEGMENTS = [
  { name: 'Temel Solventler & Emtia Kimyasallar', share: 0.36, importShare: 0.85, gmOff: -4.5, dsoOff: 8, action: 'Fiyat revizyonunu haftalığa çek; düşük marjlı vadeyi kısalt' },
  { name: 'Polimerler & Reçineler', share: 0.30, importShare: 0.75, gmOff: -0.5, dsoOff: 4, action: 'USD/EUR (%60/%40) eskalasyon + %50 forward hedge' },
  { name: 'Özel Katkılar & Formülasyonlar', share: 0.22, importShare: 0.58, gmOff: 5.5, dsoOff: -10, action: 'Satış ekibi prim ağırlığını bu yüksek marjlı gruba kaydır' },
  { name: 'Yüzey İşlem & Teknik Kimyasallar', share: 0.12, importShare: 0.48, gmOff: 4.8, dsoOff: -14, action: 'Çapraz satış ve uzun dönemli teknik hizmet sözleşmesi' },
];

let CUSTOMER_SEGMENTS = DEFAULT_CUSTOMER_SEGMENTS.map(s => ({ ...s }));
let PRODUCT_SEGMENTS = DEFAULT_PRODUCT_SEGMENTS.map(s => ({ ...s }));

function toggleSegmentEditor() {
  SEG_EDIT_MODE = !SEG_EDIT_MODE;
  const btn = document.getElementById('btnSegEdit');
  if (btn) btn.textContent = SEG_EDIT_MODE ? 'Düzenlemeyi Bitir' : 'Segmentleri Düzenle';
  recalculate();
}

function resetSegments() {
  const prof = getActiveProfile();
  CUSTOMER_SEGMENTS = prof.customerSegments.map(s => ({ ...s }));
  PRODUCT_SEGMENTS = prof.productSegments.map(s => ({ ...s }));
  SEG_EDIT_MODE = false;
  const btn = document.getElementById('btnSegEdit');
  if (btn) btn.textContent = 'Segmentleri Düzenle';
  recalculate();
}

function updateSegField(kind, idx, field, rawVal) {
  const val = Number(rawVal);
  if (isNaN(val)) return;
  const list = kind === 'customer' ? CUSTOMER_SEGMENTS : PRODUCT_SEGMENTS;
  if (!list[idx]) return;
  if (field === 'share') list[idx].share = Math.max(val, 0) / 100.0;
  else if (field === 'importShare') list[idx].importShare = Math.min(Math.max(val, 0), 100) / 100.0;
  else list[idx][field] = val;
  recalculate();
}

function switchSegmentView(mode) {
  ACTIVE_SEG_VIEW = mode;
  document.getElementById('tabCustomer').classList.toggle('active', mode === 'customer');
  document.getElementById('tabProduct').classList.toggle('active', mode === 'product');
  const tabComm = document.getElementById('tabCommission');
  if (tabComm) tabComm.classList.toggle('active', mode === 'commission');
  const commBar = document.getElementById('commissionControls');
  if (commBar) commBar.style.display = mode === 'commission' ? 'grid' : 'none';
  recalculate();
}

function renderSegments(sim, fx, rate, ppi, pass, dsoCut) {
  const thead = document.getElementById('segmentTableHead');
  const tbody = document.getElementById('segmentTableBody');
  const insight = document.getElementById('segmentInsightBox');
  if (!thead || !tbody) return;

  const cfo = getCfoParams();
  const loanRate = Math.max(DATA.base_params.base_loan_rate + rate, 10.0);
  const monthlyRate = (loanRate / 100.0) / 12.0;

  if (ACTIVE_SEG_VIEW === 'customer') {
    const totalShare = CUSTOMER_SEGMENTS.reduce((s, x) => s + x.share, 0) || 1.0;
    thead.innerHTML = `
      <tr>
        <th>Müşteri Segmenti</th>
        <th class="num">Ciro Payı (%)</th>
        <th class="num">Aylık Ciro (M₺)</th>
        <th class="num">Simüle Brüt Marj</th>
        <th class="num">Simüle DSO</th>
        <th class="num">Bağlı Alacak (M₺)</th>
        <th class="num">Finansman Sonrası Katkı</th>
        <th>Önerilen Saha Aksiyonu</th>
      </tr>`;

    let maxRecSeg = null;
    let bestNetSeg = null;
    const rowsHtml = CUSTOMER_SEGMENTS.map((seg, idx) => {
      const normShare = seg.share / totalShare;
      const segRev = sim.rev * normShare;
      const fxDrag = (fx / 100.0) * (1 - seg.passFactor) * 14.0;
      const segGm = Math.max(Math.min(sim.gmPct + seg.gmOff - fxDrag, 85), -60);
      const segDso = Math.max(Math.min(sim.dso + seg.dsoOff, 365), 5);
      const segRec = (segRev / 30.0) * segDso;
      const segFinCost = segRec * cfo.creditShare * monthlyRate;
      const segFinPct = (segFinCost / Math.max(segRev, 0.01)) * 100.0;
      const netContribPct = segGm - segFinPct;

      if (!maxRecSeg || segRec > maxRecSeg.rec) maxRecSeg = { name: seg.name, rec: segRec, dso: segDso };
      if (!bestNetSeg || netContribPct > bestNetSeg.net) bestNetSeg = { name: seg.name, net: netContribPct };

      const gmCls = segGm >= 24 ? 'heat-good' : (segGm >= 19 ? 'heat-warn' : 'heat-bad');
      const dsoCls = segDso <= 85 ? 'heat-good' : (segDso <= 105 ? 'heat-warn' : 'heat-bad');
      const netCls = netContribPct >= 18 ? 'pos' : (netContribPct >= 13 ? 'warn' : 'neg');
      const shareCell = SEG_EDIT_MODE
        ? `<input type="number" min="0" max="100" step="1" value="${Math.round(seg.share * 100)}" onchange="updateSegField('customer', ${idx}, 'share', this.value)" style="width:58px;background:var(--surface-2);color:var(--text);border:1px solid var(--border);border-radius:6px;padding:3px 6px;text-align:right;" />`
        : `%${Math.round(normShare * 100)}`;
      const gmCell = SEG_EDIT_MODE
        ? `<input type="number" min="-15" max="15" step="0.5" value="${seg.gmOff}" onchange="updateSegField('customer', ${idx}, 'gmOff', this.value)" style="width:62px;background:var(--surface-2);color:var(--text);border:1px solid var(--border);border-radius:6px;padding:3px 6px;text-align:right;" title="Baz marja göre puan farkı" /> <span style="font-size:0.74rem;color:var(--muted);">(%${fmt(segGm,1)})</span>`
        : `<span class="heat-cell ${gmCls}">%${fmt(segGm, 1)}</span>`;
      const dsoCell = SEG_EDIT_MODE
        ? `<input type="number" min="-50" max="50" step="1" value="${seg.dsoOff}" onchange="updateSegField('customer', ${idx}, 'dsoOff', this.value)" style="width:58px;background:var(--surface-2);color:var(--text);border:1px solid var(--border);border-radius:6px;padding:3px 6px;text-align:right;" title="Baz DSO'ya göre gün farkı" /> <span style="font-size:0.74rem;color:var(--muted);">(${fmt(segDso,0)}g)</span>`
        : `<span class="heat-cell ${dsoCls}">${fmt(segDso, 1)} gün</span>`;
      return `
        <tr>
          <td style="font-weight:600;">${seg.name}</td>
          <td class="num">${shareCell}</td>
          <td class="num">${fmt(segRev, 1)}</td>
          <td class="num">${gmCell}</td>
          <td class="num">${dsoCell}</td>
          <td class="num">${fmt(segRec, 1)}</td>
          <td class="num ${netCls}" style="font-weight:700;">%${fmt(netContribPct, 1)}</td>
          <td style="font-size:0.82rem;color:var(--text);">${seg.action}</td>
        </tr>`;
    }).join('');
    tbody.innerHTML = rowsHtml;
    const normNote = Math.abs(totalShare - 1.0) > 0.005 ? ` <em>(Girilen paylar toplamı %${Math.round(totalShare * 100)}; hesaplamada %100’e normalize edildi.)</em>` : '';
    insight.innerHTML = `<strong>Saha Önceliği (Müşteri Kırılımı):</strong> En yüksek alacak yükü <strong>${maxRecSeg.name}</strong> segmentinde (<strong>${fmt(maxRecSeg.rec, 1)} M₺</strong> bağlı alacak · <strong>${fmt(maxRecSeg.dso, 1)} gün</strong> DSO). Finansman sonrası en yüksek net katkı <strong>${bestNetSeg.name}</strong> (<strong>%${fmt(bestNetSeg.net, 1)}</strong>) grubundan geliyor.${normNote}`;
  } else if (ACTIVE_SEG_VIEW === 'product') {
    const totalShare = PRODUCT_SEGMENTS.reduce((s, x) => s + x.share, 0) || 1.0;
    thead.innerHTML = `
      <tr>
        <th>Ürün Grubu</th>
        <th class="num">Ciro Payı (%)</th>
        <th class="num">Aylık Ciro (M₺)</th>
        <th class="num">İthal Girdi Payı</th>
        <th class="num">Simüle Brüt Marj</th>
        <th class="num">Aylık Brüt Kâr (M₺)</th>
        <th class="num">Finansman Sonrası Katkı</th>
        <th>Önerilen Ticari Strateji</th>
      </tr>`;

    let weakestProd = null;
    let bestProd = null;
    const rowsHtml = PRODUCT_SEGMENTS.map((seg, idx) => {
      const normShare = seg.share / totalShare;
      const segRev = sim.rev * normShare;
      const fxExtraHit = (seg.importShare - cfo.importShare) * (fx / 100.0) * 65.0;
      const segGm = Math.max(Math.min(sim.gmPct + seg.gmOff - fxExtraHit, 85), -60);
      const segGp = segRev * (segGm / 100.0);
      const segDso = Math.min(Math.max(sim.dso + seg.dsoOff, 5), 365);
      const segRec = (segRev / 30.0) * segDso;
      const segFinPct = ((segRec * cfo.creditShare * monthlyRate) / Math.max(segRev, 0.01)) * 100.0;
      const netContribPct = segGm - segFinPct;

      if (!weakestProd || netContribPct < weakestProd.net) weakestProd = { name: seg.name, net: netContribPct, gm: segGm };
      if (!bestProd || netContribPct > bestProd.net) bestProd = { name: seg.name, net: netContribPct };

      const gmCls = segGm >= 25 ? 'heat-good' : (segGm >= 19 ? 'heat-warn' : 'heat-bad');
      const netCls = netContribPct >= 18 ? 'pos' : (netContribPct >= 13 ? 'warn' : 'neg');
      const shareCell = SEG_EDIT_MODE
        ? `<input type="number" min="0" max="100" step="1" value="${Math.round(seg.share * 100)}" onchange="updateSegField('product', ${idx}, 'share', this.value)" style="width:58px;background:var(--surface-2);color:var(--text);border:1px solid var(--border);border-radius:6px;padding:3px 6px;text-align:right;" />`
        : `%${Math.round(normShare * 100)}`;
      const impCell = SEG_EDIT_MODE
        ? `<input type="number" min="0" max="100" step="1" value="${Math.round(seg.importShare * 100)}" onchange="updateSegField('product', ${idx}, 'importShare', this.value)" style="width:58px;background:var(--surface-2);color:var(--text);border:1px solid var(--border);border-radius:6px;padding:3px 6px;text-align:right;" />`
        : `%${Math.round(seg.importShare * 100)}`;
      return `
        <tr>
          <td style="font-weight:600;">${seg.name}</td>
          <td class="num">${shareCell}</td>
          <td class="num">${fmt(segRev, 1)}</td>
          <td class="num">${impCell}</td>
          <td class="num"><span class="heat-cell ${gmCls}">%${fmt(segGm, 1)}</span></td>
          <td class="num">${fmt(segGp, 1)}</td>
          <td class="num ${netCls}" style="font-weight:700;">%${fmt(netContribPct, 1)}</td>
          <td style="font-size:0.82rem;color:var(--text);">${seg.action}</td>
        </tr>`;
    }).join('');
    tbody.innerHTML = rowsHtml;
    insight.innerHTML = `<strong>Portföy Önceliği (Ürün Grubu):</strong> Stres altında en kırılgan grup <strong>${weakestProd.name}</strong> (brüt marj <strong>%${fmt(weakestProd.gm, 1)}</strong>, finansman sonrası net katkı <strong>%${fmt(weakestProd.net, 1)}</strong>). En güçlü kârlılık kalkanı <strong>${bestProd.name}</strong> (<strong>%${fmt(bestProd.net, 1)}</strong>) grubunda.`;
  } else {
    // Satış Primi & Vade Düzeltmeli Teşvik Simülasyonu
    const revCommPct = Number(document.getElementById('slRevComm')?.value ?? 1.0);
    const netCommPct = Number(document.getElementById('slNetComm')?.value ?? 5.5);
    const lblRevC = document.getElementById('valRevComm');
    const lblNetC = document.getElementById('valNetComm');
    if (lblRevC) lblRevC.textContent = `%${fmt(revCommPct, 1)} ciro`;
    if (lblNetC) lblNetC.textContent = `%${fmt(netCommPct, 1)} net katkı`;

    const totalShare = CUSTOMER_SEGMENTS.reduce((s, x) => s + x.share, 0) || 1.0;
    thead.innerHTML = `
      <tr>
        <th>Müşteri Segmenti</th>
        <th class="num">Aylık Ciro (M₺)</th>
        <th class="num">Vade Düzeltmeli Katkı (M₺)</th>
        <th class="num">Eski Model: Ciro Primi (Bin ₺)</th>
        <th class="num">Yeni Model: Net Katkı Primi (Bin ₺)</th>
        <th class="num">Satışçı Primi Farkı</th>
        <th>Saha Davranış Etkisi</th>
      </tr>`;

    let totalOldK = 0, totalNewK = 0;
    const rowsHtml = CUSTOMER_SEGMENTS.map(seg => {
      const normShare = seg.share / totalShare;
      const segRev = sim.rev * normShare;
      const fxDrag = (fx / 100.0) * (1 - seg.passFactor) * 14.0;
      const segGm = Math.max(Math.min(sim.gmPct + seg.gmOff - fxDrag, 85), -60);
      const segDso = Math.max(Math.min(sim.dso + seg.dsoOff, 365), 5);
      const segRec = (segRev / 30.0) * segDso;
      const segFinCost = segRec * cfo.creditShare * monthlyRate;
      const netContribAmt = Math.max(segRev * (segGm / 100.0) - segFinCost, 0);

      const oldCommK = segRev * (revCommPct / 100.0) * 1000.0;
      const newCommK = netContribAmt * (netCommPct / 100.0) * 1000.0;
      const diffK = newCommK - oldCommK;
      totalOldK += oldCommK;
      totalNewK += newCommK;

      const diffCls = diffK >= 0 ? 'pos' : 'neg';
      const behavior = diffK >= 0
        ? 'Kısa vade & yüksek marj primi artırıyor'
        : 'Uzun vade primi törpülüyor — DBS/peşine teşvik';
      return `
        <tr>
          <td style="font-weight:600;">${seg.name}</td>
          <td class="num">${fmt(segRev, 1)}</td>
          <td class="num">${fmt(netContribAmt, 2)}</td>
          <td class="num">${fmt(oldCommK, 0)}</td>
          <td class="num" style="font-weight:700;">${fmt(newCommK, 0)}</td>
          <td class="num ${diffCls}" style="font-weight:700;">${fmtSigned(diffK, 0, ' bin ₺')}</td>
          <td style="font-size:0.82rem;color:var(--text);">${behavior}</td>
        </tr>`;
    }).join('');
    tbody.innerHTML = rowsHtml;
    const totalDiffK = totalNewK - totalOldK;
    insight.innerHTML = `<strong>Satış-Finans Prim Hizalaması:</strong> Toplam aylık prim havuzu <strong>${fmt(totalOldK, 0)} bin ₺</strong>’den <strong>${fmt(totalNewK, 0)} bin ₺</strong>’ye (<strong>${fmtSigned(totalDiffK, 0, ' bin ₺')}</strong>) güncellenirken, prim ağırlığı uzun vadeli düşük katkılı hesaplardan hızlı tahsilatlı ve yüksek marjlı segmentlere kayıyor.`;
  }
}
