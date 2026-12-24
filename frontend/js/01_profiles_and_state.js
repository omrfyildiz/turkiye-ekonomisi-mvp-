const fmt = (n, d=2) => Number(n).toLocaleString('tr-TR', { minimumFractionDigits: d, maximumFractionDigits: d });
const fmtSigned = (n, d=2, suffix='') => `${n >= 0 ? '+' : ''}${fmt(n, d)}${suffix}`;
const fmtTl = (mnVal, d=2) => {
  const n = Number(mnVal) || 0;
  return Math.abs(n) >= 1000 ? `${fmt(n / 1000, d)} Milyar ₺` : `${fmt(n, d)} M₺`;
};
const fmtTlSigned = (mnVal, d=2, tail='') => {
  const n = Number(mnVal) || 0;
  const sign = n >= 0 ? '+' : '';
  return Math.abs(n) >= 1000 ? `${sign}${fmt(n / 1000, d)} Milyar ₺${tail}` : `${sign}${fmt(n, d)} M₺${tail}`;
};
const getDisplayUnit = () => {
  const rev = Number(DATA?.base_params?.base_rev) || 0;
  return rev >= 2000 ? { div: 1000, label: 'Milyar TL', short: 'Milyar ₺' } : { div: 1, label: 'M TL', short: 'M₺' };
};

const SERIES_META = [
  { key: 'usd_try', label: 'USD/TRY Kuru', color: '#5b9cf6', suffix: ' ₺', min: 15, visible: true },
  { key: 'commercial_loan_rate', label: 'Ticari Kredi Faizi', color: '#ff9800', suffix: '%', min: 10, visible: true },
  { key: 'gross_margin_pct', label: 'Brüt Kâr Marjı', color: '#089981', suffix: '%', min: 15, visible: true },
  { key: 'dso_days', label: 'Tahsilat Vadesi (DSO)', color: '#ab47bc', suffix: ' gün', min: 55, visible: true },
  { key: 'yi_ufe_yoy_pct', label: 'Yİ-ÜFE (Yıllık %)', color: '#f23645', suffix: '%', visible: false },
  { key: 'yi_ufe_chem_yoy_pct', label: 'Kimya Yİ-ÜFE (Yıllık %)', color: '#ec407a', suffix: '%', visible: false },
  { key: 'kko_rate', label: 'Kapasite Kullanımı (KKO)', color: '#26c6da', suffix: '%', visible: false },
  { key: 'rkge_index', label: 'Reel Kesim Güven (RKGE)', color: '#66bb6a', suffix: '', visible: false },
  { key: 'sue_chem_index', label: 'Kimya Sanayi Üretimi (C20)', color: '#ffa726', suffix: '', visible: false },
];

const INDUSTRY_PROFILES = {
  kimya: {
    key: 'kimya', name: 'B2B Kimya', badge: 'NACE C20', importShare: 72, exportShare: 15, creditShare: 55, corpTaxRate: 24,
    ufeMomKey: 'yi_ufe_chem_mom_pct', ufeYoyKey: 'yi_ufe_chem_yoy_pct', sueKey: 'sue_chem_index', sueLabel: 'KİMYA SÜE',
    customerSegments: [
      { name: 'A — Büyük Sanayi / OEM Hesaplar', share: 0.44, dsoOff: 16, gmOff: -2.2, passFactor: 0.85, action: 'DBS geçişi + 7–14 gün kur eskalasyonu' },
      { name: 'B — Orta Ölçekli Üreticiler', share: 0.31, dsoOff: -4, gmOff: 0.8, passFactor: 1.00, action: '%2–3 peşin iskonto & kademeli vade kısaltma' },
      { name: 'C — Bölgesel Dağıtıcı & KOBİ', share: 0.15, dsoOff: -24, gmOff: 3.4, passFactor: 1.10, action: 'Kredi limiti kontrolü + hızlı tahsilat koruma' },
      { name: 'İhracat / Döviz Endeksli Müşteriler', share: 0.10, dsoOff: -26, gmOff: 2.6, passFactor: 1.35, action: 'Öncelikli büyüme & doğal FX hedge payını artır' },
    ],
    productSegments: [
      { name: 'Temel Solventler & Emtia Kimyasallar', share: 0.36, importShare: 0.85, gmOff: -4.5, dsoOff: 8, action: 'Fiyat revizyonunu haftalığa çek; düşük marjlı vadeyi kısalt' },
      { name: 'Polimerler & Reçineler', share: 0.30, importShare: 0.75, gmOff: -0.5, dsoOff: 4, action: 'USD/EUR (%60/%40) eskalasyon + %50 forward hedge' },
      { name: 'Özel Katkılar & Formülasyonlar', share: 0.22, importShare: 0.58, gmOff: 5.5, dsoOff: -10, action: 'Satış ekibi prim ağırlığını bu yüksek marjlı gruba kaydır' },
      { name: 'Yüzey İşlem & Teknik Kimyasallar', share: 0.12, importShare: 0.48, gmOff: 4.8, dsoOff: -14, action: 'Çapraz satış ve uzun dönemli teknik hizmet sözleşmesi' },
    ],
  },
  genel: {
    key: 'genel', name: 'Genel Sanayi / B2B', badge: 'Genel EVDS', importShare: 55, exportShare: 20, creditShare: 50, corpTaxRate: 25,
    ufeMomKey: 'yi_ufe_mom_pct', ufeYoyKey: 'yi_ufe_yoy_pct', sueKey: 'sue_total_index', sueLabel: 'SANAYİ SÜE',
    customerSegments: [
      { name: 'A — Kurumsal & Ana Hesaplar', share: 0.45, dsoOff: 14, gmOff: -1.8, passFactor: 0.90, action: 'DBS + endeksli fiyat revizyon maddesi' },
      { name: 'B — Orta Ölçekli B2B Müşteriler', share: 0.30, dsoOff: -3, gmOff: 0.7, passFactor: 1.00, action: 'Erken ödeme iskontosu & vade disiplini' },
      { name: 'C — KOBİ & Bayi Kanalı', share: 0.15, dsoOff: -18, gmOff: 2.5, passFactor: 1.08, action: 'Teminat/limit takibi ve peşin satış teşviki' },
      { name: 'İhracat / Dövizli Hesaplar', share: 0.10, dsoOff: -20, gmOff: 2.2, passFactor: 1.35, action: 'Doğal FX hedge payını büyüt' },
    ],
    productSegments: [
      { name: 'Standart Seri Üretim Ürünleri', share: 0.40, importShare: 0.62, gmOff: -3.0, dsoOff: 6, action: 'Maliyet geçişkenliğini kısalt ve stok devrini hızlandır' },
      { name: 'Yarı Mamul & Endüstriyel Bileşenler', share: 0.30, importShare: 0.55, gmOff: 0.5, dsoOff: 2, action: 'Sözleşme bazlı kur/Yİ-ÜFE eskalasyonu uygula' },
      { name: 'Katma Değerli Özel Çözümler', share: 0.20, importShare: 0.42, gmOff: 4.5, dsoOff: -8, action: 'Satış primini bu yüksek marjlı segmente yönlendir' },
      { name: 'Servis, Yedek Parça & Bakım', share: 0.10, importShare: 0.35, gmOff: 6.0, dsoOff: -15, action: 'Yıllık bakım/servis abonelikleriyle nakit akışı sabitle' },
    ],
  },
  otomotiv: {
    key: 'otomotiv', name: 'Otomotiv Yan Sanayi', badge: 'NACE C29', importShare: 62, exportShare: 45, creditShare: 50, corpTaxRate: 24,
    ufeMomKey: 'yi_ufe_c29_mom_pct', ufeYoyKey: 'yi_ufe_c29_yoy_pct', sueKey: 'sue_c29_index', sueLabel: 'OTO SÜE (C29)',
    customerSegments: [
      { name: 'Yurt İçi OEM & Ana Sanayi', share: 0.35, dsoOff: 15, gmOff: -2.0, passFactor: 0.95, action: 'EUR endeksli fiyat + tedarikçi finansmanı (SCF)' },
      { name: 'İhracat Tier-1 / AB OEM', share: 0.45, dsoOff: -8, gmOff: 1.5, passFactor: 1.35, action: 'Doğal EUR hedge koru; navlun ve enerji eskalasyonu ekle' },
      { name: 'Yedek Parça (Aftermarket) Yurt İçi', share: 0.15, dsoOff: -12, gmOff: 3.8, passFactor: 1.05, action: 'Yüksek marjlı aftermarket payını büyüt' },
      { name: 'Özel Proje & Kalıp Müşterileri', share: 0.05, dsoOff: -20, gmOff: 4.5, passFactor: 1.10, action: 'Kalıp/proje başlangıcında %40 avans şartı koru' },
    ],
    productSegments: [
      { name: 'Metal & Şasi Parçaları', share: 0.35, importShare: 0.68, gmOff: -2.2, dsoOff: 5, action: 'Sac/çelik endeksli çeyreklik fiyat güncellemesi' },
      { name: 'Plastik, Kauçuk & Trim Sistemleri', share: 0.30, importShare: 0.65, gmOff: -0.5, dsoOff: 2, action: 'Polimer kur geçişkenliğini aylık revizyona bağla' },
      { name: 'Elektrik / Elektronik Alt Montaj', share: 0.20, importShare: 0.72, gmOff: 2.8, dsoOff: -4, action: 'Yarı iletken/komponent stok tamponunu optimize et' },
      { name: 'Yüksek Hassasiyetli Talaşlı İmalat', share: 0.15, importShare: 0.45, gmOff: 4.2, dsoOff: -8, action: 'Kapasiteyi yüksek katma değerli ihracat siparişlerine ayır' },
    ],
  },
  tekstil: {
    key: 'tekstil', name: 'Tekstil & Hazır Giyim', badge: 'NACE C13', importShare: 48, exportShare: 55, creditShare: 60, corpTaxRate: 24,
    ufeMomKey: 'yi_ufe_c13_mom_pct', ufeYoyKey: 'yi_ufe_c13_yoy_pct', sueKey: 'sue_c13_index', sueLabel: 'TEKSTİL SÜE',
    customerSegments: [
      { name: 'Avrupa / Global İhracat Markaları', share: 0.55, dsoOff: -10, gmOff: 1.2, passFactor: 1.35, action: 'EUR/USD fiyatlama + TL işçilik enflasyonu farkını izle' },
      { name: 'Yurt İçi Perakende Zincirleri', share: 0.25, dsoOff: 22, gmOff: -1.8, passFactor: 0.80, action: 'Çek vadelerini kısalt; DBS ve faktoring maliyeti yansıt' },
      { name: 'Toptan & Merter / Laleli Kanalı', share: 0.12, dsoOff: 8, gmOff: 0.8, passFactor: 0.95, action: 'Kredi sigortası ve peşinat oranını artır' },
      { name: 'Teknik Tekstil & Kurumsal', share: 0.08, dsoOff: -14, gmOff: 4.0, passFactor: 1.15, action: 'Yüksek marjlı teknik kumaş portföyünü genişlet' },
    ],
    productSegments: [
      { name: 'Temel İplik & Ham Kumaş', share: 0.35, importShare: 0.60, gmOff: -3.2, dsoOff: 8, action: 'Pamuk/elyaf vadeli alım + stok devir hızını artır' },
      { name: 'Boyalı & Apreli Kumaş', share: 0.30, importShare: 0.48, gmOff: 0.6, dsoOff: 2, action: 'Enerji ve kimyasal maliyet artışlarını fiyata yansıt' },
      { name: 'Hazır Giyim / Konfeksiyon İhracat', share: 0.25, importShare: 0.35, gmOff: 2.2, dsoOff: -6, action: 'İşçilik (TÜFE) baskısına karşı verimlilik ve tasarım primi' },
      { name: 'Teknik & Fonksiyonel Tekstil', share: 0.10, importShare: 0.45, gmOff: 5.5, dsoOff: -10, action: 'Niş ürünlerde uzun vadeli EUR sözleşmeler kur' },
    ],
  },
  gida: {
    key: 'gida', name: 'Gıda & İçecek', badge: 'NACE C10', importShare: 35, exportShare: 15, creditShare: 45, corpTaxRate: 24,
    ufeMomKey: 'yi_ufe_c10_mom_pct', ufeYoyKey: 'yi_ufe_c10_yoy_pct', sueKey: 'sue_c10_index', sueLabel: 'GIDA SÜE (C10)',
    customerSegments: [
      { name: 'Ulusal Organize Zincir Marketler', share: 0.42, dsoOff: 18, gmOff: -2.4, passFactor: 0.78, action: 'Listeleme/raf vadesini optimize et; promosyon marjını koru' },
      { name: 'Bölgesel Distribütörler & Toptan', share: 0.28, dsoOff: -6, gmOff: 0.8, passFactor: 0.95, action: 'DBS ile vade disiplini + erken ödeme iskontosu' },
      { name: 'HORECA & Ev Dışı Tüketim', share: 0.15, dsoOff: -14, gmOff: 2.6, passFactor: 1.05, action: 'Hızlı tahsilatlı paket ürün karmasını büyüt' },
      { name: 'İhracat & Private Label', share: 0.15, dsoOff: -18, gmOff: 2.0, passFactor: 1.30, action: 'Dövizli ihracat payıyla ambalaj/hammadde kur riskini dengele' },
    ],
    productSegments: [
      { name: 'Temel Tüketim & Emtia Gıda', share: 0.40, importShare: 0.38, gmOff: -3.0, dsoOff: 4, action: 'Tarımsal hammadde alımlarında sezonluk stok planı yap' },
      { name: 'Ambalajlı Markalı Ürünler', share: 0.32, importShare: 0.35, gmOff: 1.8, dsoOff: -2, action: 'Gramaj/fiyat mimarisi ile enflasyon geçişkenliğini koru' },
      { name: 'Katma Değerli / Fonksiyonel Gıda', share: 0.18, importShare: 0.30, gmOff: 4.8, dsoOff: -8, action: 'Yüksek marjlı SKU’lara pazarlama ağırlığı ver' },
      { name: 'Endüstriyel B2B Gıda Girdileri', share: 0.10, importShare: 0.42, gmOff: 1.2, dsoOff: -4, action: 'Hammadde endeksli aylık fiyat formülü uygula' },
    ],
  },
  metal: {
    key: 'metal', name: 'Metal & Makine', badge: 'NACE C24/C28', importShare: 65, exportShare: 30, creditShare: 55, corpTaxRate: 24,
    ufeMomKey: 'yi_ufe_c24_mom_pct', ufeYoyKey: 'yi_ufe_c24_yoy_pct', sueKey: 'sue_c24_index', sueLabel: 'METAL SÜE',
    customerSegments: [
      { name: 'Büyük İnşaat & Altyapı Müteahhitleri', share: 0.35, dsoOff: 24, gmOff: -2.0, passFactor: 0.85, action: 'Teminat mektubu / DBS zorunluluğu ve hakediş takibi' },
      { name: 'Sanayi & Makine Üreticileri', share: 0.35, dsoOff: 4, gmOff: 0.5, passFactor: 1.00, action: 'LME/HRC endeksli fiyatlama + sipariş avansı' },
      { name: 'İhracat Proje & Ekipman', share: 0.22, dsoOff: -16, gmOff: 2.8, passFactor: 1.35, action: 'Akreditifli/dövizli proje teslimatlarını büyüt' },
      { name: 'Servis & Yedek Parça', share: 0.08, dsoOff: -22, gmOff: 5.5, passFactor: 1.15, action: 'Yüksek marjlı yedek parça nakit akışını genişlet' },
    ],
    productSegments: [
      { name: 'Yassı / Uzun Metal & Profil', share: 0.40, importShare: 0.78, gmOff: -3.5, dsoOff: 10, action: 'Stok kur riskine karşı back-to-back sipariş ve hedge' },
      { name: 'Çelik Konstrüksiyon & Yarı Mamul', share: 0.25, importShare: 0.62, gmOff: 0.4, dsoOff: 4, action: 'Proje bazlı %30 peşinat + kur farkı maddesi' },
      { name: 'Endüstriyel Makine & Hatlar', share: 0.25, importShare: 0.55, gmOff: 3.6, dsoOff: -6, action: 'Eximbank / döviz bazlı uzun vadeli proje finansmanı' },
      { name: 'Otomasyon & Teknik Servis', share: 0.10, importShare: 0.45, gmOff: 6.2, dsoOff: -14, action: 'Periyodik bakım sözleşmeleriyle nakit istikrarı sağla' },
    ],
  },
  toptan: {
    key: 'toptan', name: 'Toptan Ticaret & Dağıtım', badge: 'Genel EVDS', importShare: 50, exportShare: 5, creditShare: 65, corpTaxRate: 25,
    ufeMomKey: 'yi_ufe_mom_pct', ufeYoyKey: 'yi_ufe_yoy_pct', sueKey: 'sue_total_index', sueLabel: 'SANAYİ SÜE',
    customerSegments: [
      { name: 'Büyük Bayiler & Zincir Noktalar', share: 0.42, dsoOff: 18, gmOff: -2.5, passFactor: 0.85, action: 'DBS limiti bağla; vade aşımında otomatik fiyat farkı uygula' },
      { name: 'Bölgesel Toptancılar', share: 0.30, dsoOff: 2, gmOff: 0.4, passFactor: 0.98, action: 'Kademeli erken ödeme iskontosu ile nakit döngüsünü kısalt' },
      { name: 'Bağımsız Perakende & KOBİ', share: 0.23, dsoOff: -16, gmOff: 3.2, passFactor: 1.08, action: 'Kredi kartı / DBS tahsilatıyla risk primini koru' },
      { name: 'Kurumsal / İhracat Tedarik', share: 0.05, dsoOff: -18, gmOff: 2.0, passFactor: 1.25, action: 'Dövizli kurumsal tedarik kontratlarını artır' },
    ],
    productSegments: [
      { name: 'Yüksek Devirli İthal Dağıtım Ürünleri', share: 0.45, importShare: 0.82, gmOff: -2.8, dsoOff: 6, action: 'Fiyat listesini döviz bazlı günlük güncelle' },
      { name: 'Yerli Marka Dağıtım Portföyü', share: 0.30, importShare: 0.25, gmOff: 0.8, dsoOff: 0, action: 'Tedarikçi vadesi (DPO) ile müşteri vadesini (DSO) eşleştir' },
      { name: 'Özel Marka (Private Label) Ürünler', share: 0.15, importShare: 0.40, gmOff: 4.2, dsoOff: -6, action: 'Yüksek marjlı özel marka payını büyüt' },
      { name: 'Lojistik & Katma Değerli Hizmetler', share: 0.10, importShare: 0.15, gmOff: 5.0, dsoOff: -12, action: 'Teslimat ve depolama hizmetlerini ayrı fiyatla' },
    ],
  },
};

let ACTIVE_INDUSTRY_KEY = 'kimya';
let ACCOUNTING_BASIS = 'nominal';
let LAST_PARSED_ERP_ROWS = null;
let LAST_PARSED_ERP_META = null;
let IS_CUSTOM_COMPANY = false;
let CUSTOM_ROW_COUNT = 0;
const DEFAULT_BASE_REV = DATA.base_params.base_rev || 190.13;
let ACTIVE_DEFAULT_OPEN_FX = 5.0;
let ACTIVE_DEFAULT_DA = DATA.base_params.base_da || 3.8;
let CUSTOM_OLS_STATUS = null;

function getActiveProfile() {
  return INDUSTRY_PROFILES[ACTIVE_INDUSTRY_KEY] || INDUSTRY_PROFILES.kimya;
}

function resolveSectorSeries(profile) {
  const sample = (DATA.timeseries && DATA.timeseries[0]) || {};
  const ufeMomKey = (profile.ufeMomKey in sample) ? profile.ufeMomKey : (('yi_ufe_mom_pct' in sample) ? 'yi_ufe_mom_pct' : 'yi_ufe_chem_mom_pct');
  const ufeYoyKey = (profile.ufeYoyKey in sample) ? profile.ufeYoyKey : 'yi_ufe_yoy_pct';
  const sueKey = (profile.sueKey in sample) ? profile.sueKey : 'sue_total_index';
  const sueLabel = (profile.sueKey in sample) ? profile.sueLabel : 'SANAYİ SÜE';
  return { ufeMomKey, ufeYoyKey, sueKey, sueLabel };
}

function setAccountingBasis(basis) {
  ACCOUNTING_BASIS = basis === 'tms29_vuk' ? 'tms29_vuk' : 'nominal';
  const isTms = ACCOUNTING_BASIS === 'tms29_vuk';
  document.getElementById('btnBasisNominal')?.classList.toggle('active', !isTms);
  document.getElementById('btnBasisTms29')?.classList.toggle('active', isTms);
  document.getElementById('tms29NoticeBar')?.classList.toggle('open', isTms);
  const chk = document.getElementById('chkMapperTms29');
  if (chk) chk.checked = isTms;
  if (IS_CUSTOM_COMPANY && LAST_PARSED_ERP_ROWS) {
    reestimateCustomOls(LAST_PARSED_ERP_ROWS);
  }
  BASE_SIM = computeScenario(0, 0, 0, 55, 0, 0);
  initHeaderAndAgent();
  recalculate();
}

function onIndustryProfileChange(skipResetSegments=false) {
  const sel = document.getElementById('selIndustryProfile');
  const key = sel ? sel.value : 'kimya';
  ACTIVE_INDUSTRY_KEY = INDUSTRY_PROFILES[key] ? key : 'kimya';
  const prof = getActiveProfile();
  document.getElementById('slImportShare').value = prof.importShare;
  document.getElementById('slExportShare').value = prof.exportShare;
  document.getElementById('slCreditShare').value = prof.creditShare;
  const slTax = document.getElementById('slCorpTaxRate');
  if (slTax) slTax.value = prof.corpTaxRate ?? 25;
  if (!skipResetSegments) {
    CUSTOMER_SEGMENTS = prof.customerSegments.map(s => ({ ...s }));
    PRODUCT_SEGMENTS = prof.productSegments.map(s => ({ ...s }));
  }
  if (IS_CUSTOM_COMPANY && LAST_PARSED_ERP_ROWS) {
    reestimateCustomOls(LAST_PARSED_ERP_ROWS);
  }
  initHeaderAndAgent();
  onCfoParamChange();
}
