"""
Örnek B2B Kimya ERP / P&L Excel ve CSV Şablonu Üreticisi
========================================================
Gerçek ERP/SAP/Logo/Mikro finansal dışa aktarım formatını taklit eden,
48 aylık (2023-2026) örnek bir B2B endüstriyel kimya şirketi veri setini
hem biçimlendirilmiş Excel (.xlsx) hem de CSV (.csv) olarak oluşturur.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
DATA_PROCESSED_DIR = BASE_DIR / "data" / "processed"
DATA_INPUT_DIR = BASE_DIR / "data" / "input"


def build_sample_erp_files() -> tuple[Path, Path]:
    DATA_INPUT_DIR.mkdir(parents=True, exist_ok=True)
    master_csv = DATA_PROCESSED_DIR / "b2b_kimya_master_48m.csv"
    if not master_csv.exists():
        raise FileNotFoundError("Önce step1_data_pipeline.py çalıştırılmalıdır.")

    df = pd.read_csv(master_csv, parse_dates=["date"])
    rng = np.random.default_rng(2026)

    # Mevcut canlı EVDS makro yapısına bağlı ama bağımsız bir örnek şirket profili
    # ("Örnek Kimya A.Ş." — hafif farklı ölçek, %5 daha büyük ciro ve gerçekçi ERP ham kolonları)
    scale = 1.08
    satis_ton = (df["sales_volume_ton"] * scale * (1 + rng.normal(0, 0.015, len(df)))).round(1)
    ciro = (df["revenue_try"] * scale * (1 + rng.normal(0, 0.012, len(df)))).round(2)
    smm = (df["cogs_try"] * scale * (1 + rng.normal(0, 0.012, len(df)))).round(2)
    opex = (df["opex_try"] * scale * (1 + rng.normal(0, 0.015, len(df)))).round(2)

    alacaklar = ((ciro / 30.0) * (df["dso_days"] + rng.normal(2.0, 1.5, len(df))).clip(55, 130)).round(2)
    stoklar = ((smm / 30.0) * (df["dio_days"] + rng.normal(0.0, 1.2, len(df))).clip(38, 65)).round(2)
    borclar = ((smm / 30.0) * (df["dpo_days"] + rng.normal(0.0, 1.2, len(df))).clip(35, 60)).round(2)
    finansman = (df["financing_cost_try"] * scale * (1 + rng.normal(0, 0.02, len(df)))).round(2)

    erp_df = pd.DataFrame({
        "Tarih": df["date"].dt.strftime("%Y-%m-%d"),
        "Satis_Hacmi_Ton": satis_ton,
        "Ciro_TL": ciro,
        "SMM_COGS_TL": smm,
        "Faaliyet_Giderleri_OPEX_TL": opex,
        "Ticari_Alacaklar_TL": alacaklar,
        "Stoklar_TL": stoklar,
        "Ticari_Borclar_TL": borclar,
        "Finansman_Gideri_TL": finansman,
    })

    csv_path = DATA_INPUT_DIR / "sample_b2b_kimya_erp.csv"
    xlsx_path = DATA_INPUT_DIR / "sample_b2b_kimya_erp.xlsx"

    erp_df.to_csv(csv_path, index=False)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Aylik_Finansal_Veri"

    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)

    headers = list(erp_df.columns)
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for row in erp_df.itertuples(index=False):
        ws.append(list(row))

    for r in range(2, len(erp_df) + 2):
        ws.cell(row=r, column=1).alignment = Alignment(horizontal="center")
        ws.cell(row=r, column=2).number_format = "#,##0.0"
        for c in range(3, len(headers) + 1):
            ws.cell(row=r, column=c).number_format = "#,##0"

    for col_idx, col_name in enumerate(headers, start=1):
        width = max(len(col_name) + 4, 16)
        ws.column_dimensions[get_column_letter(col_idx)].width = width
    ws.freeze_panes = "A2"

    # Sayfa 2: Şirket Profili & Şablon Açıklaması
    ws2 = wb.create_sheet(title="Sirket_Profili")
    meta_rows = [
        ("Alan", "Değer"),
        ("Şirket (Örnek)", "Örnek B2B Endüstriyel Kimya A.Ş. (Sentetik ERP Şablonu)"),
        ("Sektör", "B2B Endüstriyel Kimya & Hammadde Dağıtımı"),
        ("Veri Dönemi", f"{erp_df['Tarih'].iloc[0]} -> {erp_df['Tarih'].iloc[-1]} ({len(erp_df)} ay)"),
        ("İthal Hammadde Payı", "%72 (USD/EUR sepetine duyarlı)"),
        ("Döviz Sepeti Ağırlığı", "%60 USD / %40 EUR"),
        ("Kullanım", "python3 step1_data_pipeline.py --input data/input/sample_b2b_kimya_erp.xlsx"),
    ]
    for idx, (k, v) in enumerate(meta_rows, start=1):
        ws2.append([k, v])
        if idx == 1:
            ws2.cell(row=1, column=1).fill = header_fill
            ws2.cell(row=1, column=1).font = header_font
            ws2.cell(row=1, column=2).fill = header_fill
            ws2.cell(row=1, column=2).font = header_font
    ws2.column_dimensions["A"].width = 26
    ws2.column_dimensions["B"].width = 72

    wb.save(xlsx_path)
    return xlsx_path, csv_path


if __name__ == "__main__":
    xlsx_p, csv_p = build_sample_erp_files()
    print("=== Örnek B2B Kimya ERP Dosyaları Oluşturuldu ===")
    print(f"Excel : {xlsx_p}")
    print(f"CSV   : {csv_p}")
