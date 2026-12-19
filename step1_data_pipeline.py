"""
Türkiye Ekonomisi Asistanı — MVP Adım 1: Veri Hattı (Data Pipeline)
==================================================================
- TCMB EVDS 3 API (header tabanlı kimlik doğrulama) üzerinden makro serileri çeker.
- EVDS_API_KEY tanımlı değilse veya bağlantı başarısız olursa otomatik olarak
  48 aylık gerçekçi Türkiye makroekonomik serilerine (offline fallback) geçer.
- B2B Kimya Sektörü (ithal hammadde ağırlıklı, 60-120 gün vadeli tahsilatlı)
  için 48 aylık sentetik operasyonel ve finansal P&L / nakit akışı verisi üretir.
- Makro ve şirket verilerini aylık frekansta hizalayıp ekonometrik modellemeye
  hazır master CSV ve özet JSON dosyalarını oluşturur.
"""

from __future__ import annotations

import argparse
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
DATA_PROCESSED_DIR = BASE_DIR / "data" / "processed"
DEFAULT_EVDS_BASE_URL = "https://evds3.tcmb.gov.tr/igmevdsms-dis/"

# TCMB EVDS 3 seri kodları (Aylık frekans)
EVDS_SERIES_DAILY_OR_WEEKLY = {
    "usd_try": "TP.DK.USD.S.YTL",          # ABD Doları (Satış)
    "eur_try": "TP.DK.EUR.S.YTL",          # Euro (Satış)
    "policy_rate": "TP.APIFON4",           # TCMB AOFM / Politika Faizi (%)
    "commercial_loan_rate": "TP.KTF10",    # Ticari Kredi Faiz Oranı (TL, %)
}

EVDS_SERIES_MONTHLY = {
    "tufe_index": "TP.FG.J0",                  # TÜFE Genel Endeks (2003=100)
    "yi_ufe_index": "TP.YURTICIUFE.BE36",      # Yİ-ÜFE Genel Endeks (Sektör Bağımsız Fallback)
    "yi_ufe_c10_index": "TP.YURTICIUFE.C10",   # Yİ-ÜFE Gıda Ürünleri (NACE C10)
    "yi_ufe_c13_index": "TP.YURTICIUFE.C13",   # Yİ-ÜFE Tekstil Ürünleri (NACE C13)
    "yi_ufe_chem_index": "TP.YURTICIUFE.C20",  # Yİ-ÜFE Kimyasallar (NACE C20)
    "yi_ufe_c24_index": "TP.YURTICIUFE.C24",   # Yİ-ÜFE Ana Metaller (NACE C24)
    "yi_ufe_c28_index": "TP.YURTICIUFE.C28",   # Yİ-ÜFE Makine ve Ekipman (NACE C28)
    "yi_ufe_c29_index": "TP.YURTICIUFE.C29",   # Yİ-ÜFE Motorlu Kara Taşıtları (NACE C29)
    "kko_rate": "TP.KKO.MA",                   # İmalat Sanayi Kapasite Kullanım Oranı (MA, %)
    "rkge_index": "TP.GY1.N2.MA",              # Reel Kesim Güven Endeksi (MA)
    "sue_total_index": "TP.TSANAYMT2021.BCD",  # Sanayi Üretim Endeksi - Toplam (Fallback)
    "sue_c10_index": "TP.TSANAYMT2021.C10",    # Sanayi Üretim Endeksi - Gıda (C10)
    "sue_c13_index": "TP.TSANAYMT2021.C13",    # Sanayi Üretim Endeksi - Tekstil (C13)
    "sue_chem_index": "TP.TSANAYMT2021.C20",   # Sanayi Üretim Endeksi - Kimya (C20)
    "sue_c24_index": "TP.TSANAYMT2021.C24",    # Sanayi Üretim Endeksi - Ana Metal (C24)
    "sue_c28_index": "TP.TSANAYMT2021.C28",    # Sanayi Üretim Endeksi - Makine (C28)
    "sue_c29_index": "TP.TSANAYMT2021.C29",    # Sanayi Üretim Endeksi - Otomotiv (C29)
}

NACE_SECTOR_KEYS = ("c10", "c13", "chem", "c24", "c28", "c29")


def load_dotenv(env_path: Path) -> None:
    """Harici paket gerektirmeden .env dosyasındaki değişkenleri yükler."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _fetch_evds_single_series(
    api_key: str,
    series_code: str,
    friendly_name: str,
    start_date: str,
    end_date: str,
    base_url: str,
    use_monthly_agg: bool,
) -> Optional[pd.DataFrame]:
    """Tek bir EVDS 3 serisini çeker; başarısız olursa None döner."""
    query = (
        f"series={series_code}"
        f"&startDate={start_date}"
        f"&endDate={end_date}"
        f"&type=json"
    )
    if use_monthly_agg:
        query += "&aggregationTypes=avg&frequency=5"

    endpoint = f"{base_url.rstrip('/')}/{query}"
    req = urllib.request.Request(
        endpoint,
        headers={
            "key": api_key,
            "Accept": "application/json",
            "User-Agent": "TurkiyeEkonomisiMVP/1.0",
        },
        method="GET",
    )

    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None

    items = payload.get("items", [])
    if not items:
        return None

    df = pd.DataFrame(items)
    if "Tarih" not in df.columns:
        return None

    expected_col = series_code.replace(".", "_")
    value_col = None
    for col in df.columns:
        if col in ("Tarih", "UNIXTIME"):
            continue
        if col.upper() == expected_col.upper() or value_col is None:
            value_col = col
            if col.upper() == expected_col.upper():
                break

    if value_col is None:
        return None

    out = df[["Tarih", value_col]].copy()
    out = out.rename(columns={"Tarih": "date", value_col: friendly_name})
    out["date"] = pd.to_datetime(out["date"], format="%Y-%m", errors="coerce")
    out = out.dropna(subset=["date"])
    out[friendly_name] = pd.to_numeric(out[friendly_name], errors="coerce")
    return out.sort_values("date").reset_index(drop=True)


def fetch_evds3_macro(
    api_key: str,
    start_date: str = "01-01-2023",
    end_date: str = "31-12-2026",
    base_url: str = DEFAULT_EVDS_BASE_URL,
) -> Tuple[pd.DataFrame, list]:
    """
    TCMB EVDS 3 web servisinden aylık makro serileri çeker.
    Her seriyi ayrı çekip aylık tarihte birleştirir; böylece bir serideki
    format farkı diğer canlı serileri engellemez.
    """
    frames = []
    fetched_names = []

    for name, code in EVDS_SERIES_DAILY_OR_WEEKLY.items():
        part = _fetch_evds_single_series(
            api_key, code, name, start_date, end_date, base_url, use_monthly_agg=True
        )
        if part is not None and part[name].notna().sum() >= 12:
            frames.append(part)
            fetched_names.append(name)

    for name, code in EVDS_SERIES_MONTHLY.items():
        part = _fetch_evds_single_series(
            api_key, code, name, start_date, end_date, base_url, use_monthly_agg=False
        )
        if part is None or part[name].notna().sum() < 12:
            part = _fetch_evds_single_series(
                api_key, code, name, start_date, end_date, base_url, use_monthly_agg=True
            )
        if part is not None and part[name].notna().sum() >= 12:
            frames.append(part)
            fetched_names.append(name)

    if not frames or ("usd_try" not in fetched_names and "tufe_index" not in fetched_names):
        raise ValueError("EVDS 3 servisinden yeterli canlı seri alınamadı.")

    merged = frames[0]
    for f in frames[1:]:
        merged = pd.merge(merged, f, on="date", how="outer")

    merged = merged.sort_values("date").reset_index(drop=True)

    # Eksik kalan seriler varsa gerçekçi türevle tamamla
    if "eur_try" not in merged.columns and "usd_try" in merged.columns:
        merged["eur_try"] = (merged["usd_try"] * 1.08).round(4)
    if "policy_rate" not in merged.columns and "commercial_loan_rate" in merged.columns:
        merged["policy_rate"] = (merged["commercial_loan_rate"] - 8.5).clip(lower=8.5)
    if "commercial_loan_rate" not in merged.columns and "policy_rate" in merged.columns:
        merged["commercial_loan_rate"] = merged["policy_rate"] + 8.5
    if "yi_ufe_index" not in merged.columns and "tufe_index" in merged.columns:
        merged["yi_ufe_index"] = (merged["tufe_index"] * 1.75).round(2)
    if "kko_rate" not in merged.columns:
        merged["kko_rate"] = 75.5
    if "rkge_index" not in merged.columns:
        merged["rkge_index"] = 101.0
    if "sue_total_index" not in merged.columns:
        merged["sue_total_index"] = 108.0

    # Sektörel NACE alt serileri eksikse genel Yİ-ÜFE / SÜE fallback'ine düş
    for sec in NACE_SECTOR_KEYS:
        ufe_col = f"yi_ufe_{sec}_index"
        sue_col = f"sue_{sec}_index"
        if ufe_col not in merged.columns and "yi_ufe_index" in merged.columns:
            merged[ufe_col] = merged["yi_ufe_index"].round(2)
        if sue_col not in merged.columns:
            merged[sue_col] = merged["sue_total_index"].round(2)

    num_cols = [
        "usd_try", "eur_try", "tufe_index", "yi_ufe_index",
        "policy_rate", "commercial_loan_rate", "kko_rate", "rkge_index",
        "sue_total_index",
    ] + [f"yi_ufe_{sec}_index" for sec in NACE_SECTOR_KEYS] + [f"sue_{sec}_index" for sec in NACE_SECTOR_KEYS]
    for col in num_cols:
        if col in merged.columns:
            merged[col] = merged[col].interpolate(method="linear").ffill().bfill()

    merged = merged.tail(48).reset_index(drop=True)
    return _add_macro_derived_features(merged), fetched_names


def generate_synthetic_macro_48m(
    start_date: str = "2023-01-01",
    periods: int = 48,
    seed: int = 42,
) -> pd.DataFrame:
    """
    EVDS API anahtarı yokken kullanılacak 48 aylık gerçekçi Türkiye makro serisi.
    2023-2026 dönemindeki kur, enflasyon (TÜFE/Yİ-ÜFE) ve sıkılaşma/gevşeme
    faiz döngülerinin istatistiksel karakterini temsil eder.
    """
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start=start_date, periods=periods, freq="MS")

    # Aylık kur artış oranları (2023 yaz şoku, 2024-2026 kademeli reel değerlenme/stabilizasyon)
    usd_mom_base = np.concatenate([
        np.array([0.008, 0.006, 0.011, 0.015, 0.032, 0.195, 0.115, 0.025, 0.018, 0.029, 0.028, 0.022]),  # 2023
        np.array([0.032, 0.029, 0.041, 0.012, 0.005, 0.014, 0.012, 0.021, 0.016, 0.011, 0.014, 0.018]),  # 2024
        np.array([0.016, 0.018, 0.022, 0.019, 0.015, 0.014, 0.016, 0.013, 0.015, 0.012, 0.014, 0.013]),  # 2025
        np.array([0.012, 0.011, 0.014, 0.013, 0.011, 0.012, 0.010, 0.011, 0.012, 0.010, 0.011, 0.010]),  # 2026
    ])[:periods]
    usd_mom = np.clip(usd_mom_base + rng.normal(0.0, 0.004, size=periods), -0.01, 0.25)

    usd_try = np.empty(periods)
    usd_try[0] = 18.78
    for t in range(1, periods):
        usd_try[t] = usd_try[t - 1] * (1.0 + usd_mom[t])

    # EUR/USD paritesi (~1.06 - 1.12 bandında yumuşak salınım)
    eur_usd = 1.08 + 0.025 * np.sin(np.linspace(0, 3.2 * np.pi, periods)) + rng.normal(0, 0.008, periods)
    eur_try = usd_try * eur_usd

    # Politika faizi döngüsü (%9 -> %50 sıkılaşma -> kademeli normalleşme)
    policy_rate_base = np.concatenate([
        np.array([9.0, 8.5, 8.5, 8.5, 8.5, 15.0, 17.5, 25.0, 30.0, 35.0, 40.0, 42.5]),                  # 2023
        np.array([45.0, 45.0, 50.0, 50.0, 50.0, 50.0, 50.0, 50.0, 50.0, 50.0, 50.0, 47.5]),             # 2024
        np.array([45.0, 45.0, 42.5, 42.5, 40.0, 38.0, 36.0, 35.0, 33.5, 32.0, 30.5, 29.5]),             # 2025
        np.array([28.5, 27.5, 26.5, 25.5, 24.5, 24.0, 23.0, 22.5, 22.0, 21.5, 21.0, 20.5]),             # 2026
    ])[:periods]
    policy_rate = np.round(policy_rate_base, 2)
    commercial_loan_rate = np.round(policy_rate + 8.5 + rng.normal(0, 1.1, periods), 2)

    # Aylık TÜFE ve Yİ-ÜFE (kur geçişkenliği + atalet)
    tufe_mom = np.empty(periods)
    yi_ufe_mom = np.empty(periods)
    for t in range(periods):
        fx_pass = 0.28 * usd_mom[t] + (0.16 * usd_mom[t - 1] if t > 0 else 0.0)
        # Dezenflasyon trendi
        trend_anchor = max(0.011, 0.036 - 0.00052 * t)
        tufe_mom[t] = np.clip(trend_anchor + fx_pass + rng.normal(0, 0.0045), 0.006, 0.11)
        yi_ufe_mom[t] = np.clip(0.85 * trend_anchor + 1.35 * fx_pass + rng.normal(0, 0.0055), 0.004, 0.13)

    tufe_index = np.empty(periods)
    yi_ufe_index = np.empty(periods)
    tufe_index[0] = 1203.5
    yi_ufe_index[0] = 2106.0
    for t in range(1, periods):
        tufe_index[t] = tufe_index[t - 1] * (1.0 + tufe_mom[t])
        yi_ufe_index[t] = yi_ufe_index[t - 1] * (1.0 + yi_ufe_mom[t])

    kko_rate = np.round(np.clip(76.2 - 0.05 * np.maximum(policy_rate - 30.0, 0) + rng.normal(0, 0.7, periods), 72.0, 79.5), 2)
    rkge_index = np.round(np.clip(102.5 - 0.08 * np.maximum(policy_rate - 30.0, 0) + rng.normal(0, 1.4, periods), 95.0, 108.0), 2)
    sue_total_index = np.round(104.0 + 0.14 * np.arange(periods) + rng.normal(0, 1.5, periods), 2)
    sue_chem_index = np.round(100.5 + 0.08 * np.arange(periods) + rng.normal(0, 1.8, periods), 2)

    df = pd.DataFrame({
        "date": dates,
        "usd_try": np.round(usd_try, 4),
        "eur_try": np.round(eur_try, 4),
        "tufe_index": np.round(tufe_index, 2),
        "yi_ufe_index": np.round(yi_ufe_index, 2),
        "yi_ufe_c10_index": np.round(yi_ufe_index * 1.03, 2),
        "yi_ufe_c13_index": np.round(yi_ufe_index * 0.96, 2),
        "yi_ufe_chem_index": np.round(yi_ufe_index * 0.98, 2),
        "yi_ufe_c24_index": np.round(yi_ufe_index * 1.01, 2),
        "yi_ufe_c28_index": np.round(yi_ufe_index * 0.99, 2),
        "yi_ufe_c29_index": np.round(yi_ufe_index * 1.02, 2),
        "policy_rate": policy_rate,
        "commercial_loan_rate": commercial_loan_rate,
        "kko_rate": kko_rate,
        "rkge_index": rkge_index,
        "sue_total_index": sue_total_index,
        "sue_c10_index": np.round(sue_total_index * 1.01, 2),
        "sue_c13_index": np.round(sue_total_index * 0.94, 2),
        "sue_chem_index": sue_chem_index,
        "sue_c24_index": np.round(sue_total_index * 0.98, 2),
        "sue_c28_index": np.round(sue_total_index * 1.02, 2),
        "sue_c29_index": np.round(sue_total_index * 1.04, 2),
    })
    return _add_macro_derived_features(df)


def _add_macro_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    """Ekonometrik regresyon için türetilmiş oranları ve gecikmeli değişkenleri ekler."""
    df = df.copy()
    # B2B Kimya sektörü sepet kuru (%60 USD + %40 EUR)
    df["fx_basket"] = (0.60 * df["usd_try"] + 0.40 * df["eur_try"]).round(4)

    df["usd_try_mom_pct"] = (df["usd_try"].pct_change() * 100).fillna(0.0).round(3)
    df["eur_try_mom_pct"] = (df["eur_try"].pct_change() * 100).fillna(0.0).round(3)
    df["fx_basket_mom_pct"] = (df["fx_basket"].pct_change() * 100).fillna(0.0).round(3)

    df["tufe_mom_pct"] = (df["tufe_index"].pct_change() * 100).fillna(2.5).round(3)
    df["yi_ufe_mom_pct"] = (df["yi_ufe_index"].pct_change() * 100).fillna(2.2).round(3)

    # Yıllık enflasyon (ilk 12 ay için yıllıklandırılmış yaklaşım)
    tufe_yoy_exact = df["tufe_index"].pct_change(12) * 100
    yi_ufe_yoy_exact = df["yi_ufe_index"].pct_change(12) * 100
    df["tufe_yoy_pct"] = tufe_yoy_exact.fillna(((1 + df["tufe_mom_pct"] / 100) ** 12 - 1) * 100).round(2)
    df["yi_ufe_yoy_pct"] = yi_ufe_yoy_exact.fillna(((1 + df["yi_ufe_mom_pct"] / 100) ** 12 - 1) * 100).round(2)

    for sec in NACE_SECTOR_KEYS:
        idx_col = f"yi_ufe_{sec}_index"
        mom_col = f"yi_ufe_{sec}_mom_pct"
        yoy_col = f"yi_ufe_{sec}_yoy_pct"
        if idx_col in df.columns:
            df[mom_col] = (df[idx_col].pct_change() * 100).fillna(df["yi_ufe_mom_pct"]).round(3)
            sec_yoy_exact = df[idx_col].pct_change(12) * 100
            df[yoy_col] = sec_yoy_exact.fillna(((1 + df[mom_col] / 100) ** 12 - 1) * 100).round(2)
        else:
            df[mom_col] = df["yi_ufe_mom_pct"]
            df[yoy_col] = df["yi_ufe_yoy_pct"]

    # Gecikmeli (lagged) makro özellikler
    df["fx_basket_mom_lag1"] = df["fx_basket_mom_pct"].shift(1).fillna(0.0).round(3)
    df["fx_basket_mom_lag2"] = df["fx_basket_mom_pct"].shift(2).fillna(0.0).round(3)
    df["policy_rate_lag1"] = df["policy_rate"].shift(1).bfill().round(2)
    df["policy_rate_lag2"] = df["policy_rate"].shift(2).bfill().round(2)
    df["commercial_loan_rate_lag1"] = df["commercial_loan_rate"].shift(1).bfill().round(2)
    return df


def generate_b2b_chemistry_financials(
    macro_df: pd.DataFrame,
    seed: int = 101,
) -> pd.DataFrame:
    """
    Orta-büyük ölçekli B2B endüstriyel kimya şirketi için 48 aylık sentetik
    operasyonel ve finansal tablo (P&L + İşletme Sermayesi + Nakit Akışı) üretir.

    Temel Sektör Varsayımları:
    - Hammadde maliyetinin %72'si ithal (USD/EUR sepetine anlık duyarlı), %28'i yerli (Yİ-ÜFE).
    - B2B satış fiyatlarında sözleşme kaynaklı ~1 aylık kur geçişkenlik gecikmesi vardır;
      bu nedenle ani kur şoklarında brüt marj kısa vadede daralır.
    - Ortalama tahsilat vadesi (DSO) 60-120 gün bandındadır ve ticari kredi faizleri
      yükseldikçe müşteri likidite sıkışıklığına bağlı olarak uzar.
    """
    rng = np.random.default_rng(seed)
    n = len(macro_df)

    fx_basket = macro_df["fx_basket"].to_numpy()
    fx_ratio = fx_basket / fx_basket[0]
    fx_ratio_lag1 = np.roll(fx_ratio, 1)
    fx_ratio_lag1[0] = fx_ratio[0]

    tufe_ratio = macro_df["tufe_index"].to_numpy() / macro_df["tufe_index"].iloc[0]
    yi_ufe_ratio = macro_df["yi_ufe_index"].to_numpy() / macro_df["yi_ufe_index"].iloc[0]
    loan_rate = macro_df["commercial_loan_rate"].to_numpy()
    loan_rate_lag1 = macro_df["commercial_loan_rate_lag1"].to_numpy()
    months = macro_df["date"].dt.month.to_numpy()

    # 1) Satış Hacmi (Ton): Baz ~1.450 ton/ay + mevsimsellik + yüksek faiz baskısı
    seasonality = 1.0 + 0.08 * np.sin(2 * np.pi * (months - 3) / 12)
    rate_drag = 1.0 - 0.0022 * np.maximum(loan_rate_lag1 - 30.0, 0.0)
    organic_growth = 1.0 + 0.0025 * np.arange(n)
    sales_volume_ton = 1450.0 * seasonality * rate_drag * organic_growth * (1.0 + rng.normal(0, 0.03, n))
    sales_volume_ton = np.round(sales_volume_ton, 1)

    # 2) Birim Maliyet ve Birim Fiyat (TL/Ton)
    # Baz dönem: Birim fiyat ~48.000 TL/ton, Birim COGS ~35.500 TL/ton (~%26.0 başlangıç brüt marj)
    base_unit_cogs = 35_500.0
    base_unit_price = 48_000.0

    # COGS: %72 ithal hammadde (anlık kur) + %28 yerel enerji/üretim (Yİ-ÜFE)
    unit_cogs_try = base_unit_cogs * (0.72 * fx_ratio + 0.28 * yi_ufe_ratio) * (1.0 + rng.normal(0, 0.008, n))

    # B2B Satış Fiyatı: %55 anlık kur + %30 gecikmeli kur (sözleşme katılığı) + %15 Yİ-ÜFE
    # Ani kur şoklarında fiyat geriden geldiği için brüt marj gerçekçi biçimde sıkışır.
    price_index = 0.55 * fx_ratio + 0.30 * fx_ratio_lag1 + 0.15 * yi_ufe_ratio
    # Yüksek faiz ortamında hafif iskonto baskısı
    discount_pressure = 1.0 - 0.0006 * np.maximum(loan_rate - 40.0, 0.0)
    unit_price_try = base_unit_price * price_index * discount_pressure * (1.0 + rng.normal(0, 0.007, n))

    # 3) P&L Kalemleri (TL)
    revenue_try = sales_volume_ton * unit_price_try
    cogs_try = sales_volume_ton * unit_cogs_try
    gross_profit_try = revenue_try - cogs_try
    gross_margin_pct = (gross_profit_try / revenue_try) * 100.0

    # OPEX: Yerel personel, lojistik ve genel yönetim giderleri (TÜFE + Yİ-ÜFE ağırlıklı)
    base_opex = 9_200_000.0
    opex_try = base_opex * (0.65 * tufe_ratio + 0.35 * yi_ufe_ratio) * (1.0 + 0.15 * (sales_volume_ton / 1450.0 - 1.0))
    opex_try = opex_try * (1.0 + rng.normal(0, 0.015, n))

    ebitda_try = gross_profit_try - opex_try
    ebitda_margin_pct = (ebitda_try / revenue_try) * 100.0

    # 4) İşletme Sermayesi & Tahsilat Vadesi (DSO, DIO, DPO)
    # DSO: Baz 68 gün, ticari faiz yükseldikçe 115+ güne kadar esneyebilen B2B çek/senet vadesi
    dso_days = 66.0 + 0.72 * np.maximum(loan_rate_lag1 - 15.0, 0.0) + rng.normal(0, 2.8, n)
    dso_days = np.clip(dso_days, 58.0, 122.0)

    # DIO (Stok Günü): İthal hammadde tampon stoku (~44-56 gün)
    dio_days = 48.0 + 0.12 * np.maximum(macro_df["fx_basket_mom_pct"].to_numpy(), 0.0) + rng.normal(0, 1.8, n)
    dio_days = np.clip(dio_days, 40.0, 62.0)

    # DPO (Tedarikçi Vadesi): İthal tedarikçi ağırlıklı olduğu için daha kısa (~42-55 gün)
    dpo_days = 50.0 - 0.08 * np.maximum(loan_rate - 35.0, 0.0) + rng.normal(0, 1.5, n)
    dpo_days = np.clip(dpo_days, 38.0, 58.0)

    ccc_days = dso_days + dio_days - dpo_days

    # Net İşletme Sermayesi (NWC) ve Aylık Finansman Maliyeti
    receivables_try = (revenue_try / 30.0) * dso_days
    inventory_try = (cogs_try / 30.0) * dio_days
    payables_try = (cogs_try / 30.0) * dpo_days
    net_working_capital_try = receivables_try + inventory_try - payables_try

    nwc_change_try = np.diff(net_working_capital_try, prepend=net_working_capital_try[0])
    # Aylık finansman maliyeti: İşletme sermayesinin %55'inin ticari kredi ile fonlandığı varsayımı
    monthly_rate = (loan_rate / 100.0) / 12.0
    financing_cost_try = net_working_capital_try * 0.55 * monthly_rate

    ebt_try = ebitda_try - financing_cost_try
    operating_cashflow_try = ebitda_try - nwc_change_try - financing_cost_try

    fin_df = pd.DataFrame({
        "date": macro_df["date"],
        "sales_volume_ton": sales_volume_ton,
        "unit_price_try": np.round(unit_price_try, 2),
        "unit_cogs_try": np.round(unit_cogs_try, 2),
        "revenue_try": np.round(revenue_try, 2),
        "cogs_try": np.round(cogs_try, 2),
        "gross_profit_try": np.round(gross_profit_try, 2),
        "gross_margin_pct": np.round(gross_margin_pct, 2),
        "opex_try": np.round(opex_try, 2),
        "ebitda_try": np.round(ebitda_try, 2),
        "ebitda_margin_pct": np.round(ebitda_margin_pct, 2),
        "dso_days": np.round(dso_days, 1),
        "dio_days": np.round(dio_days, 1),
        "dpo_days": np.round(dpo_days, 1),
        "ccc_days": np.round(ccc_days, 1),
        "net_working_capital_try": np.round(net_working_capital_try, 2),
        "financing_cost_try": np.round(financing_cost_try, 2),
        "ebt_try": np.round(ebt_try, 2),
        "operating_cashflow_try": np.round(operating_cashflow_try, 2),
    })
    return fin_df


ERP_COLUMN_ALIASES = {
    "date": ["Tarih", "tarih", "date", "Date", "Donem", "Ay"],
    "sales_volume_ton": ["Satis_Hacmi_Ton", "sales_volume_ton", "Hacim_Ton", "Tonaj"],
    "revenue_try": ["Ciro_TL", "revenue_try", "Net_Satislar_TL", "Revenue"],
    "cogs_try": ["SMM_COGS_TL", "cogs_try", "SMM_TL", "COGS"],
    "opex_try": ["Faaliyet_Giderleri_OPEX_TL", "opex_try", "OPEX_TL", "Faaliyet_Giderleri"],
    "receivables_try": ["Ticari_Alacaklar_TL", "receivables_try", "Alacaklar_TL"],
    "inventory_try": ["Stoklar_TL", "inventory_try", "Stok_TL"],
    "payables_try": ["Ticari_Borclar_TL", "payables_try", "Borclar_TL"],
    "financing_cost_try": ["Finansman_Gideri_TL", "financing_cost_try", "Finansman_Maliyeti_TL"],
}


def load_external_erp_financials(input_path: Path, macro_df: pd.DataFrame) -> pd.DataFrame:
    """
    Dışarıdan sağlanan ERP/P&L Excel (.xlsx/.xls) veya CSV (.csv) dosyasını okur,
    Türkçe/İngilizce kolon eşleştirmesi yapar ve P&L, DSO, DIO, DPO, CCC ile
    işletme nakit akışı metriklerini otomatik türetir.
    """
    if not input_path.exists():
        raise FileNotFoundError(f"ERP dosyası bulunamadı: {input_path}")

    suffix = input_path.suffix.lower()
    if suffix in (".xlsx", ".xls"):
        raw = pd.read_excel(input_path, sheet_name=0)
    elif suffix == ".csv":
        raw = pd.read_csv(input_path)
    else:
        raise ValueError(f"Desteklenmeyen dosya uzantısı: {suffix} (yalnızca .xlsx, .xls, .csv)")

    rename_map = {}
    for canonical, aliases in ERP_COLUMN_ALIASES.items():
        for col in raw.columns:
            if str(col).strip() in aliases:
                rename_map[col] = canonical
                break

    df = raw.rename(columns=rename_map).copy()
    required = ["date", "revenue_try", "cogs_try", "opex_try"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"ERP dosyasında zorunlu kolonlar eksik: {missing}")

    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.to_period("M").dt.to_timestamp()
    df = df.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)

    for col in ["sales_volume_ton", "revenue_try", "cogs_try", "opex_try", "receivables_try", "inventory_try", "payables_try", "financing_cost_try"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").interpolate(method="linear").ffill().bfill()

    if "sales_volume_ton" not in df.columns:
        df["sales_volume_ton"] = (df["revenue_try"] / 50_000.0).round(1)

    df["unit_price_try"] = (df["revenue_try"] / df["sales_volume_ton"].replace(0, np.nan)).ffill().round(2)
    df["unit_cogs_try"] = (df["cogs_try"] / df["sales_volume_ton"].replace(0, np.nan)).ffill().round(2)

    df["gross_profit_try"] = (df["revenue_try"] - df["cogs_try"]).round(2)
    df["gross_margin_pct"] = ((df["gross_profit_try"] / df["revenue_try"]) * 100.0).round(2)
    df["ebitda_try"] = (df["gross_profit_try"] - df["opex_try"]).round(2)
    df["ebitda_margin_pct"] = ((df["ebitda_try"] / df["revenue_try"]) * 100.0).round(2)

    if "receivables_try" in df.columns:
        df["dso_days"] = (df["receivables_try"] / (df["revenue_try"].replace(0, np.nan) / 30.0)).fillna(85.0).clip(5, 365).round(1)
    else:
        df["dso_days"] = 85.0
        df["receivables_try"] = (df["revenue_try"] / 30.0) * df["dso_days"]

    if "inventory_try" in df.columns:
        df["dio_days"] = (df["inventory_try"] / (df["cogs_try"].replace(0, np.nan) / 30.0)).fillna(48.0).clip(0, 365).round(1)
    else:
        df["dio_days"] = 48.0
        df["inventory_try"] = (df["cogs_try"] / 30.0) * df["dio_days"]

    if "payables_try" in df.columns:
        df["dpo_days"] = (df["payables_try"] / (df["cogs_try"].replace(0, np.nan) / 30.0)).fillna(48.0).clip(0, 365).round(1)
    else:
        df["dpo_days"] = 48.0
        df["payables_try"] = (df["cogs_try"] / 30.0) * df["dpo_days"]

    df["ccc_days"] = (df["dso_days"] + df["dio_days"] - df["dpo_days"]).round(1)
    df["net_working_capital_try"] = (df["receivables_try"] + df["inventory_try"] - df["payables_try"]).round(2)

    if "financing_cost_try" not in df.columns:
        merged_rates = pd.merge(df[["date"]], macro_df[["date", "commercial_loan_rate"]], on="date", how="left")
        rate_series = merged_rates["commercial_loan_rate"].ffill().bfill().fillna(45.0)
        df["financing_cost_try"] = (df["net_working_capital_try"] * 0.55 * ((rate_series / 100.0) / 12.0)).round(2)

    nwc_change = df["net_working_capital_try"].diff().fillna(0.0)
    df["ebt_try"] = (df["ebitda_try"] - df["financing_cost_try"]).round(2)
    df["operating_cashflow_try"] = (df["ebitda_try"] - nwc_change - df["financing_cost_try"]).round(2)

    keep_cols = [
        "date", "sales_volume_ton", "unit_price_try", "unit_cogs_try",
        "revenue_try", "cogs_try", "gross_profit_try", "gross_margin_pct",
        "opex_try", "ebitda_try", "ebitda_margin_pct",
        "dso_days", "dio_days", "dpo_days", "ccc_days",
        "net_working_capital_try", "financing_cost_try", "ebt_try", "operating_cashflow_try",
    ]
    return df[keep_cols]


def run_pipeline(input_file: Optional[str] = None) -> Tuple[pd.DataFrame, Dict]:
    """Veri hattını uçtan uca çalıştırır, çıktıları kaydeder ve özet döndürür."""
    load_dotenv(BASE_DIR / ".env")
    DATA_PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    api_key = os.environ.get("EVDS_API_KEY", "").strip()
    base_url = os.environ.get("EVDS_BASE_URL", DEFAULT_EVDS_BASE_URL).strip() or DEFAULT_EVDS_BASE_URL

    data_mode = "synthetic_offline"
    fallback_reason: Optional[str] = None

    live_series = []
    if api_key:
        try:
            macro_df, live_series = fetch_evds3_macro(api_key=api_key, base_url=base_url)
            data_mode = "evds3_live"
            fallback_reason = f"TCMB EVDS 3 canlı serileri çekildi: {', '.join(live_series)}"
        except (urllib.error.URLError, ValueError, KeyError, TimeoutError) as exc:
            fallback_reason = f"EVDS 3 bağlantısı başarısız oldu ({exc}); offline sentetik makro moda geçildi."
            macro_df = generate_synthetic_macro_48m()
    else:
        fallback_reason = "EVDS_API_KEY tanımlı değil; offline sentetik makro mod kullanıldı."
        macro_df = generate_synthetic_macro_48m()

    erp_arg = input_file or os.environ.get("ERP_INPUT_PATH", "").strip() or None
    if erp_arg:
        erp_path = Path(erp_arg)
        if not erp_path.is_absolute():
            erp_path = (BASE_DIR / erp_path).resolve()
        fin_df = load_external_erp_financials(erp_path, macro_df)
        company_source = f"erp_file:{erp_path.name}"
    else:
        fin_df = generate_b2b_chemistry_financials(macro_df)
        company_source = "synthetic_b2b_chemistry"

    master_df = pd.merge(macro_df, fin_df, on="date", how="inner")

    csv_path = DATA_PROCESSED_DIR / "b2b_kimya_master_48m.csv"
    summary_path = DATA_PROCESSED_DIR / "pipeline_summary.json"

    master_df.to_csv(csv_path, index=False, date_format="%Y-%m-%d")

    summary = {
        "data_mode": data_mode,
        "company_data_source": company_source,
        "note": fallback_reason or "TCMB EVDS 3 canlı verisi başarıyla çekildi.",
        "rows": int(len(master_df)),
        "columns": int(master_df.shape[1]),
        "date_range": {
            "start": master_df["date"].min().strftime("%Y-%m-%d"),
            "end": master_df["date"].max().strftime("%Y-%m-%d"),
        },
        "kpi_averages_48m": {
            "avg_monthly_revenue_mn_try": round(float(master_df["revenue_try"].mean() / 1e6), 2),
            "avg_gross_margin_pct": round(float(master_df["gross_margin_pct"].mean()), 2),
            "avg_ebitda_margin_pct": round(float(master_df["ebitda_margin_pct"].mean()), 2),
            "avg_dso_days": round(float(master_df["dso_days"].mean()), 1),
            "avg_ccc_days": round(float(master_df["ccc_days"].mean()), 1),
        },
        "live_series": live_series,
        "latest_month_snapshot": {
            "date": master_df["date"].iloc[-1].strftime("%Y-%m-%d"),
            "usd_try": float(master_df["usd_try"].iloc[-1]),
            "eur_try": float(master_df["eur_try"].iloc[-1]),
            "policy_rate_pct": float(master_df["policy_rate"].iloc[-1]),
            "commercial_loan_rate_pct": float(master_df["commercial_loan_rate"].iloc[-1]),
            "yi_ufe_yoy_pct": float(master_df["yi_ufe_yoy_pct"].iloc[-1]),
            "yi_ufe_chem_yoy_pct": float(master_df["yi_ufe_chem_yoy_pct"].iloc[-1]),
            "kko_rate": float(master_df["kko_rate"].iloc[-1]),
            "rkge_index": float(master_df["rkge_index"].iloc[-1]),
            "sue_total_index": float(master_df["sue_total_index"].iloc[-1]),
            "sue_chem_index": float(master_df["sue_chem_index"].iloc[-1]),
            "revenue_mn_try": round(float(master_df["revenue_try"].iloc[-1] / 1e6), 2),
            "gross_margin_pct": float(master_df["gross_margin_pct"].iloc[-1]),
            "ebitda_margin_pct": float(master_df["ebitda_margin_pct"].iloc[-1]),
            "dso_days": float(master_df["dso_days"].iloc[-1]),
        },
        "output_csv": str(csv_path),
    }

    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return master_df, summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Türkiye Ekonomisi Asistanı — Adım 1 Veri Hattı")
    parser.add_argument(
        "--input",
        dest="input_file",
        default=None,
        help="Dışarıdan okunacak şirket ERP/P&L Excel (.xlsx) veya CSV (.csv) dosya yolu.",
    )
    args = parser.parse_args()
    _, result_summary = run_pipeline(input_file=args.input_file)
    print("=== Türkiye Ekonomisi Asistanı | Adım 1 Veri Hattı Tamamlandı ===")
    print(f"Makro Mod     : {result_summary['data_mode']}")
    print(f"Şirket Verisi : {result_summary['company_data_source']}")
    print(f"Not           : {result_summary['note']}")
    print(f"Dönem         : {result_summary['date_range']['start']} -> {result_summary['date_range']['end']} ({result_summary['rows']} ay, {result_summary['columns']} sütun)")
    kpis = result_summary["kpi_averages_48m"]
    print(f"Ort. Ciro     : {kpis['avg_monthly_revenue_mn_try']:.2f} Milyon TL / ay")
    print(f"Ort. Brüt Marj: %{kpis['avg_gross_margin_pct']:.2f}")
    print(f"Ort. FAVÖK    : %{kpis['avg_ebitda_margin_pct']:.2f}")
    print(f"Ort. DSO / CCC: {kpis['avg_dso_days']:.1f} gün / {kpis['avg_ccc_days']:.1f} gün")
    print(f"Çıktı CSV     : {result_summary['output_csv']}")
