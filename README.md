# Türkiye Ekonomisi Asistanı — B2B Kimya Sektörü MVP

Canlı **TCMB EVDS 3** makro verileriyle beslenen, makroekonomik şokların orta-büyük ölçekli bir B2B kimya şirketinin P&L, brüt marj, tahsilat vadesi (DSO) ve nakit akışı üzerindeki etkisini modelleyen 4 katmanlı karar destek MVP'si.

## Proje Yapısı

- `step1_data_pipeline.py` — **Adım 1 (Veri Hattı):** TCMB EVDS 3 canlı API entegrasyonu (offline sentetik fallback destekli) + 48 aylık B2B Kimya sektörü P&L/DSO/nakit akışı veri üreticisi.
- `step2_econometric_engine.py` — **Adım 2 (Ekonometri & Stres Testi):** Gecikmeli OLS duyarlılık regresyonları (`statsmodels` / `numpy_ols`) ve 3 kurumsal stres testi senaryosu.
- `step3_decision_agent.py` — **Adım 3 (Karar & Aksiyon Ajanı):** 4 düğümlü ajan akışı (`LangGraph StateGraph` / yerleşik durum makinesi); risk teşhisi, nicel kaldıraç hesabı ve 30-60-90 günlük yönetici aksiyon planı.
- `step4_dashboard_builder.py` — **Adım 4 (Etkileşimli Dashboard):** Tüm çıktıları tek dosya `dashboard/index.html` arayüzüne derler.

## Tek Komutla Uçtan Uca Çalıştırma

```bash
python3 step1_data_pipeline.py && python3 step2_econometric_engine.py && python3 step3_decision_agent.py && python3 step4_dashboard_builder.py
```

Ardından tarayıcıda açın:
```bash
open dashboard/index.html
```
