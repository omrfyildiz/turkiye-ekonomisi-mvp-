"""
Türkiye Ekonomisi Asistanı — Pilot Veri Talep Şablonu & İkinci Demo CSV Üreticisi
================================================================================
1. data/input/pilot_veri_sablonu_bos.xlsx
   Finans/Satış ekiplerinden gerçek (veya katsayıyla anonimleştirilmiş) 24-48 aylık
   ERP verisi istemek için kullanıma hazır, iki sekmeli Excel şablonu.
2. data/input/demo_orta_olcek_kimya_distributor.csv
   Canlı toplantıda tarayıcıya sürükle-bırak CSV yükleme özelliğini göstermek için
   farklı ölçekte ikinci bir B2B kimya şirketi profili (~55 M TL/ay ciro, ~78 gün DSO).
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

BASE_DIR = Path(__file__).resolve().parent
INPUT_DIR = BASE_DIR / "data" / "input"
INPUT_DIR.mkdir(parents=True, exist_ok=True)


def create_empty_pilot_excel() -> Path:
    wb = openpyxl.Workbook()

    # Sekme 1: Veri_Giris_Tablosu
    ws = wb.active
    ws.title = "Veri_Giris_Tablosu"

    headers = [
        "Tarih",
        "Satis_Hacmi_Ton",
        "Ciro_TL",
        "SMM_COGS_TL",
        "Faaliyet_Giderleri_OPEX_TL",
        "Ticari_Alacaklar_TL",
        "Stoklar_TL",
        "Ticari_Borclar_TL",
        "Finansman_Gideri_TL",
    ]

    navy_fill = PatternFill("solid", fgColor="0F2942")
    req_fill = PatternFill("solid", fgColor="1E40AF")
    sample_fill = PatternFill("solid", fgColor="F1F5F9")
    white_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    sample_font = Font(name="Calibri", size=10, italic=True, color="475569")
    body_font = Font(name="Calibri", size=10, color="0F172A")
    thin = Side(style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    required_cols = {"Tarih", "Ciro_TL", "SMM_COGS_TL", "Faaliyet_Giderleri_OPEX_TL"}

    for col_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_idx, value=h)
        cell.font = white_font
        cell.fill = req_fill if h in required_cols else navy_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border

    ws.row_dimensions[1].height = 28

    # 2 örnek rehber satırı (kullanıcı üzerine yazabilir)
    examples = [
        ["2025-01-01", 420, 52000000, 37440000, 6800000, 135000000, 58000000, 54000000, 4100000],
        ["2025-02-01", 435, 54200000, 39100000, 6950000, 141000000, 60200000, 55800000, 4250000],
    ]
    for r_offset, row_vals in enumerate(examples, start=2):
        for c_idx, val in enumerate(row_vals, start=1):
            cell = ws.cell(row=r_offset, column=c_idx, value=val)
            cell.font = sample_font
            cell.fill = sample_fill
            cell.border = border
            if c_idx == 1:
                cell.alignment = Alignment(horizontal="center")
            elif c_idx == 2:
                cell.number_format = "#,##0.0"
            else:
                cell.number_format = "#,##0"

    # Kalan 22 boş ay satırı (2025-03 -> 2026-12)
    dates = pd.date_range("2025-03-01", "2026-12-01", freq="MS")
    for idx, dt in enumerate(dates, start=4):
        c1 = ws.cell(row=idx, column=1, value=dt.strftime("%Y-%m-%d"))
        c1.font = body_font
        c1.alignment = Alignment(horizontal="center")
        c1.border = border
        for c_idx in range(2, len(headers) + 1):
            c = ws.cell(row=idx, column=c_idx, value=None)
            c.font = body_font
            c.border = border
            c.number_format = "#,##0.0" if c_idx == 2 else "#,##0"

    widths = [14, 17, 18, 18, 25, 20, 17, 19, 20]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    ws.freeze_panes = "A2"

    # Sekme 2: Talimatlar_ve_Gizlilik
    ws2 = wb.create_sheet("Talimatlar_ve_Gizlilik")
    notes = [
        ("Türkiye Ekonomisi Asistanı — Pilot Veri Hazırlama Rehberi", ""),
        ("", ""),
        ("1. Zorunlu Kolonlar (Mavi Başlıklar)", "Tarih, Ciro_TL, SMM_COGS_TL ve Faaliyet_Giderleri_OPEX_TL (minimum 12-24 ay, ideal 36-48 ay)."),
        ("2. İsteğe Bağlı Kolonlar (Lacivert)", "Ticari_Alacaklar_TL, Stoklar_TL, Ticari_Borclar_TL, Satis_Hacmi_Ton ve Finansman_Gideri_TL. Girilmezse sektör varsayılanlarıyla otomatik türetilir."),
        ("3. Anonimleştirme İpucu", "Gerçek TL tutarlarını paylaşmak istemezseniz tüm parasal kolonları sabit bir katsayıyla (ör. 0,73) çarpabilirsiniz. Brüt marj, FAVÖK marjı ve DSO/DIO/DPO günleri %100 aynı kalır."),
        ("4. Kullanım Şekli", "Excel dosyasını CSV (UTF-8, noktalı virgül veya virgül ayraçlı) olarak kaydedip doğrudan canlı web panelindeki 'ERP CSV Yükle' alanına sürükleyip bırakabilirsiniz."),
        ("5. Veri Gizliliği", "Tarayıcıya sürüklenen CSV dosyası yalnızca kendi bilgisayarınızın tarayıcısında işlenir; hiçbir dış sunucuya yüklenmez."),
    ]
    for r_idx, (k, v) in enumerate(notes, start=1):
        ck = ws2.cell(row=r_idx, column=1, value=k)
        cv = ws2.cell(row=r_idx, column=2, value=v)
        if r_idx == 1:
            ck.font = Font(name="Calibri", size=14, bold=True, color="0F2942")
        else:
            ck.font = Font(name="Calibri", size=11, bold=True, color="0F172A")
            cv.font = Font(name="Calibri", size=11, color="334155")
            cv.alignment = Alignment(wrap_text=True)
    ws2.column_dimensions["A"].width = 36
    ws2.column_dimensions["B"].width = 88

    out_xlsx = INPUT_DIR / "pilot_veri_sablonu_bos.xlsx"
    wb.save(out_xlsx)
    return out_xlsx


def create_second_demo_csv() -> Path:
    """Farklı ölçekte ikinci bir B2B kimya distribütörü profili (48 ay, canlı demo için)."""
    rng = np.random.default_rng(2026)
    dates = pd.date_range("2023-01-01", "2026-12-01", freq="MS")
    n = len(dates)

    # 2023 -> 2026 enflasyonist ciro büyümesi (~22 M TL -> ~62 M TL/ay)
    growth = np.linspace(1.0, 2.85, n)
    season = 1.0 + 0.06 * np.sin(2 * np.pi * (dates.month.to_numpy() - 4) / 12)
    vol = np.round(460 * season * (1 + rng.normal(0, 0.03, n)), 1)
    rev = np.round(21_500_000 * growth * season * (1 + rng.normal(0, 0.025, n)), 0)

    # Daha yüksek brüt marj (~%27.5 - %29.5), daha kısa DSO (~74 - 84 gün)
    gm = np.clip(0.285 + rng.normal(0, 0.012, n), 0.24, 0.33)
    cogs = np.round(rev * (1 - gm), 0)
    opex = np.round(rev * np.clip(0.145 + rng.normal(0, 0.008, n), 0.12, 0.17), 0)

    dso = np.clip(74 + np.linspace(0, 8, n) + rng.normal(0, 2.2, n), 62, 92)
    dio = np.clip(38 + rng.normal(0, 1.5, n), 32, 46)
    dpo = np.clip(44 + rng.normal(0, 1.5, n), 36, 52)

    rec = np.round((rev / 30.0) * dso, 0)
    inv = np.round((cogs / 30.0) * dio, 0)
    pay = np.round((cogs / 30.0) * dpo, 0)

    df = pd.DataFrame({
        "Tarih": dates.strftime("%Y-%m-%d"),
        "Satis_Hacmi_Ton": vol,
        "Ciro_TL": rev.astype(int),
        "SMM_COGS_TL": cogs.astype(int),
        "Faaliyet_Giderleri_OPEX_TL": opex.astype(int),
        "Ticari_Alacaklar_TL": rec.astype(int),
        "Stoklar_TL": inv.astype(int),
        "Ticari_Borclar_TL": pay.astype(int),
    })

    out_csv = INPUT_DIR / "demo_orta_olcek_kimya_distributor.csv"
    df.to_csv(out_csv, sep=";", index=False, encoding="utf-8-sig")
    return out_csv


if __name__ == "__main__":
    p_xlsx = create_empty_pilot_excel()
    p_csv = create_second_demo_csv()
    print("Created Excel template:", p_xlsx)
    print("Created 2nd Demo CSV  :", p_csv)
