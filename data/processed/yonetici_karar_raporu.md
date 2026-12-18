# Türkiye Ekonomisi Asistanı — Yönetici Karar & Aksiyon Raporu

**Makro Mod:** `evds3_live` | **Şirket Verisi:** `erp_file:sample_b2b_kimya_erp.xlsx` | **Yorum Motoru:** `deterministic_cfo_fallback`

## Yönetici Özeti
Baz senaryoda aylık 16.99 M TL FAVÖK üretilmesine karşın 18.28 M TL tutarındaki işletme sermayesi finansman maliyeti nakit akışını hafif negatifte (-1.30 M TL/ay) tutmaktadır. Kombine stres senaryosunda (Kur +%20 & Faiz +10 puan) aylık işletme nakit açığı -62.04 M TL seviyesine derinleşmektedir. Önerilen 4 aksiyon kaldıracı birlikte devreye alındığında aylık toplam +70.06 M TL nakit iyileşmesi sağlanarak kombine stres altındaki aylık nakit akışı +8.02 M TL seviyesine taşınabilmektedir.

## CFO Doğal Dil Değerlendirmesi
Mevcut finansal yapı (erp_file:sample_b2b_kimya_erp.xlsx) incelendiğinde şirketin operasyonel kârlılığı baz senaryoda aylık 16.99 M TL FAVÖK üretebilmekte, ancak 18.28 M TL seviyesindeki işletme sermayesi finansman yükü nedeniyle serbest nakit yaratımı sınırlı kalmaktadır. Özellikle %2.8 puanlık brüt marj daralmasına yol açan ani kur şokları ile DSO'yu +7.6 gün uzatan faiz sıkılaşması birleştiğinde, bilançodaki asıl kırılganlık kârlılıktan ziyade işletme sermayesi nakit açığı (-62.04 M TL/ay) kanalından gelmektedir. Bu nedenle Yönetim Kurulu gündemindeki ilk iki öncelik, yeni kredi limiti aramak yerine çerçeve satış sözleşmelerinde 7–14 günlük döviz eskalasyonuna geçmek ve 100 gün üstü alacakları DBS ile 15 gün kısaltarak işletme sermayesini iç kaynakla fonlamak olmalıdır.

## Senaryo Risk Teşhisi
| Senaryo | Risk Seviyesi | Baskın Risk Kanalı | Aylık Nakit Akışı (M TL) |
| :--- | :---: | :--- | :---: |
| Baz Senaryo (Son 3 Ay Ort.) | **YÜKSEK** | Yapısal İşletme Sermayesi Finansman Yükü | -1.30 |
| Senaryo A: Kur Şoku (+%20) | **KRİTİK** | İthal Hammadde Kur Şoku & Sözleşme Fiyat Katılığı | -36.08 |
| Senaryo B: Faiz & Likidite Sıkılaşması (+10 puan) | **YÜKSEK** | Tahsilat Vadesi (DSO) Uzaması & Ticari Kredi Maliyeti | -23.66 |
| Senaryo C: Kombine Stres (Kur +%20 & Faiz +10 puan) | **KRİTİK** | Bileşik Marj Daralması + DSO/Finansman Sıkışması | -62.04 |

## 30-60-90 Gün Öncelikli Aksiyon Planı
| Dönem | Öncelik | Sorumlu | Aksiyon | Beklenen Etki |
| :--- | :---: | :--- | :--- | :--- |
| 0-30 Gün (Acil Koruma) | P1 | Satış Direktörü & CFO | B2B kimya çerçeve sözleşmelerinde fiyat revizyon periyodunu 30 günden 7-14 güne çek; USD/EUR sepet (%60/%40) eskalasyon maddesi ekle. | Kombine streste aylık +4.26 M TL FAVÖK ve nakit koruması. |
| 0-30 Gün (Acil Koruma) | P1 | CFO & Finans | DSO'su 100 günü aşan müşteri segmentini DBS (Doğrudan Borçlandırma Sistemi) ve %2-3 peşin ödeme iskontosu programına geçir. | 15 günlük DSO düşüşüyle 106.5 M TL işletme sermayesi serbest bırakma (aylık +38.28 M TL nakit iyileşmesi). |
| 31-60 Gün (Yapısal Dengeleme) | P2 | Hazine & CFO | İthal hammadde (COGS'un %72'si) için 90 günlük dönen %50 FX forward/opsiyon hedge mekanizması kur; TL kısa vadeli kredi payını azalt. | Kur şoku senaryosunda aylık +3.59 M TL marj tamponu. |
| 61-90 Gün (Operasyonel Verimlilik) | P2 | Tedarik Zinciri & Satın Alma | Ana Avrupa/Asya kimya tedarikçileriyle tedarikçi finansmanı (DPO +7 gün) ve ABC bazlı stok sınıflandırması (DIO -5 gün) uygula. | CCC'de 12 gün iyileşme ve 66.5 M TL ilave nakit serbestisi. |
