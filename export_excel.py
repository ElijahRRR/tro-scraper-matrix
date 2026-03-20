"""Export TRO cases and trademark images to Excel."""

import sqlite3
from pathlib import Path

from openpyxl import Workbook
from openpyxl.utils import get_column_letter

from config import DB_PATH


def _auto_width(ws):
    for col_cells in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col_cells[0].column)
        for cell in col_cells:
            val = str(cell.value or "")
            max_len = max(max_len, len(val))
        ws.column_dimensions[col_letter].width = min(max_len + 2, 60)


def export_to_excel(db_path=None, output_path="tro_cases_full.xlsx"):
    db = str(db_path or DB_PATH)
    print(f"Connecting to {db}...")
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row

    wb = Workbook()

    # Sheet 1: TRO Cases
    ws1 = wb.active
    ws1.title = "TRO Cases"
    headers = [
        "案号", "立案时间", "品牌", "原告", "代理律所", "法院", "州",
        "起诉类型", "涉案商标", "涉案产品类目",
        "案件标题", "案件链接", "首发来源", "入库时间",
    ]
    ws1.append(headers)

    rows = conn.execute("""
        SELECT case_number, filing_date, brand, plaintiff, law_firm, court, state,
               case_type, trademarks, product_categories,
               title, url, source, created_at
        FROM tro_cases
        ORDER BY filing_date DESC, case_number DESC
    """).fetchall()

    for r in rows:
        ws1.append([r[i] for i in range(len(headers))])

    _auto_width(ws1)
    print(f"Sheet 'TRO Cases': {len(rows)} rows")

    # Sheet 2: Trademark Images
    ws2 = wb.create_sheet("Trademark Images")
    img_headers = [
        "案号", "品牌", "图片类型", "图片URL", "本地路径", "注册号", "来源", "入库时间",
    ]
    ws2.append(img_headers)

    try:
        img_rows = conn.execute("""
            SELECT case_number, brand, image_type, image_url, local_path,
                   registration_no, source, created_at
            FROM trademark_images
            ORDER BY created_at DESC
        """).fetchall()
        for r in img_rows:
            ws2.append([r[i] for i in range(len(img_headers))])
        _auto_width(ws2)
        print(f"Sheet 'Trademark Images': {len(img_rows)} rows")
    except Exception:
        print("No trademark_images table found, skipping sheet 2")

    conn.close()

    wb.save(output_path)
    print(f"Export completed: {Path(output_path).absolute()}")
    return Path(output_path).absolute()


if __name__ == "__main__":
    export_to_excel()
