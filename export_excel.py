"""Export TRO cases and trademark images to Excel.

Column order and formatting follows the standard defined in:
  memory/standard_saibeiip_excel_export.md
"""

import sqlite3
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

from config import DB_PATH

# ── Standard column definitions ──────────────────────────────────────────
# (db_column, header_label, width)
# Primary columns (user-specified order)
TRO_COLUMNS = [
    ("filing_date",         "Date Filed",       12),
    ("case_number",         "Case Number",      16),
    ("title",               "Case Name",        25),
    ("case_type",           "Nature of Suit",   15),
    ("plaintiff",           "Plaintiff",        25),
    ("plaintiff_cn",        "Plaintiff (CN)",   20),
    ("brand",               "Brand",            20),
    ("brand_title",         "Brand Title",      20),
    ("law_firm_abbr",       "Law Firms Abbr",   15),
    ("law_firm",            "Law Firms",        30),
    ("lawyer",              "Lawyer",           20),
    ("description",         "Description",      15),
    # Secondary columns
    ("court",               "Court",            40),
    ("judge",               "Judge",            15),
    ("cause",               "Cause",            25),
    ("date_hit",            "Date Hit",         12),
    ("status",              "Status",           10),
    ("state",               "State",            10),
    ("url",                 "URL",              40),
    ("source",              "Source",            12),
    ("created_at",          "Created At",       18),
]

# ── Styles ───────────────────────────────────────────────────────────────
HEADER_FILL = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
HEADER_FONT = Font(name="Arial", bold=True, color="FFFFFF", size=11)
THIN_BORDER = Border(
    left=Side(style="thin", color="D9D9D9"),
    right=Side(style="thin", color="D9D9D9"),
    top=Side(style="thin", color="D9D9D9"),
    bottom=Side(style="thin", color="D9D9D9"),
)
NEW_ROW_FILL = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")


def _style_header(ws, num_cols):
    """Apply standard header styling."""
    for col_idx in range(1, num_cols + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = THIN_BORDER


def _style_body(ws, num_rows, num_cols):
    """Apply standard body styling, preserving existing fill."""
    for row_idx in range(2, num_rows + 2):
        for col_idx in range(1, num_cols + 1):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="center", wrap_text=True)


def export_to_excel(db_path=None, output_path="tro_cases_full.xlsx",
                    highlight_case_numbers=None):
    db = str(db_path or DB_PATH)
    print(f"Connecting to {db}...")
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row

    wb = Workbook()

    # ── Sheet 1: TRO Cases ───────────────────────────────────────────
    ws1 = wb.active
    ws1.title = "TRO Cases"

    # Determine which columns actually exist in the DB
    cursor = conn.execute("PRAGMA table_info(tro_cases)")
    db_columns = {row[1] for row in cursor.fetchall()}

    # Filter TRO_COLUMNS to only those present in DB
    active_columns = [
        (col, header, width)
        for col, header, width in TRO_COLUMNS
        if col in db_columns
    ]

    # Write headers
    for col_idx, (_, header, _) in enumerate(active_columns, 1):
        ws1.cell(row=1, column=col_idx, value=header)

    _style_header(ws1, len(active_columns))

    # Build query — always include extra for sources extraction
    select_cols = ", ".join(col for col, _, _ in active_columns)
    has_extra = "extra" in db_columns
    query_cols = select_cols
    if has_extra and "extra" not in select_cols:
        query_cols += ", extra"
    rows = conn.execute(f"""
        SELECT {query_cols}
        FROM tro_cases
        ORDER BY filing_date DESC, case_number DESC
    """).fetchall()

    # Find source column index (if present) to replace with extra.sources
    source_col_idx = None
    for idx, (col, _, _) in enumerate(active_columns):
        if col == "source":
            source_col_idx = idx
            break

    import json as _json

    # extra column is appended after active_columns if present
    extra_pos = len(active_columns) if has_extra and "extra" not in [c for c, _, _ in active_columns] else None

    # Find case_number column index for highlight lookup
    cn_col_idx = None
    for idx, (col, _, _) in enumerate(active_columns):
        if col == "case_number":
            cn_col_idx = idx
            break

    highlight_set = highlight_case_numbers or set()
    highlight_count = 0

    for row_idx, r in enumerate(rows, 2):
        # Check if this row is a new case
        is_new = False
        if cn_col_idx is not None and highlight_set:
            cn_val = r[cn_col_idx]
            if cn_val and cn_val in highlight_set:
                is_new = True
                highlight_count += 1

        for col_idx, (col_name, _, _) in enumerate(active_columns):
            val = r[col_idx]
            # For source column, try to show all sources from extra.sources
            if col_idx == source_col_idx and has_extra and extra_pos is not None:
                try:
                    extra_raw = r[extra_pos]
                    extra = _json.loads(extra_raw or "{}")
                    sources = extra.get("sources", [])
                    if isinstance(sources, list) and sources:
                        val = ", ".join(sources)
                except (ValueError, TypeError, IndexError, KeyError):
                    pass
            cell = ws1.cell(row=row_idx, column=col_idx + 1, value=str(val) if val else "")
            if is_new:
                cell.fill = NEW_ROW_FILL

    if highlight_count:
        print(f"Highlighted {highlight_count} new cases (green)")

    _style_body(ws1, len(rows), len(active_columns))

    # Column widths
    for col_idx, (_, _, width) in enumerate(active_columns, 1):
        ws1.column_dimensions[get_column_letter(col_idx)].width = width

    # Freeze & filter
    ws1.freeze_panes = "A2"
    ws1.auto_filter.ref = (
        f"A1:{get_column_letter(len(active_columns))}{len(rows) + 1}"
    )

    print(f"Sheet 'TRO Cases': {len(rows)} rows, {len(active_columns)} columns")

    # ── Sheet 2: Trademark Images ────────────────────────────────────
    ws2 = wb.create_sheet("Trademark Images")
    img_headers = [
        ("case_number",      "Case Number",      18),
        ("brand",            "Brand",            20),
        ("image_type",       "Image Type",       12),
        ("image_url",        "Image URL",        50),
        ("local_path",       "Local Path",       40),
        ("registration_no",  "Registration No",  15),
        ("source",           "Source",           12),
        ("created_at",       "Created At",       18),
    ]

    for col_idx, (_, header, _) in enumerate(img_headers, 1):
        ws2.cell(row=1, column=col_idx, value=header)

    _style_header(ws2, len(img_headers))

    try:
        select_img = ", ".join(col for col, _, _ in img_headers)
        img_rows = conn.execute(f"""
            SELECT {select_img}
            FROM trademark_images
            ORDER BY created_at DESC
        """).fetchall()
        for row_idx, r in enumerate(img_rows, 2):
            for col_idx, val in enumerate(r, 1):
                ws2.cell(row=row_idx, column=col_idx, value=str(val) if val else "")

        _style_body(ws2, len(img_rows), len(img_headers))

        for col_idx, (_, _, width) in enumerate(img_headers, 1):
            ws2.column_dimensions[get_column_letter(col_idx)].width = width

        ws2.freeze_panes = "A2"
        print(f"Sheet 'Trademark Images': {len(img_rows)} rows")
    except Exception:
        print("No trademark_images table found, skipping sheet 2")

    conn.close()

    wb.save(output_path)
    print(f"Export completed: {Path(output_path).absolute()}")
    return Path(output_path).absolute()


if __name__ == "__main__":
    export_to_excel()
