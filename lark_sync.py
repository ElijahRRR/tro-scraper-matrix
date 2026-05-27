"""Sync merged.db to Feishu Sheet via lark-cli.

Writes to the "Tro案件" worksheet in the target spreadsheet, replacing
all existing data rows. New cases (case_numbers in highlight_case_numbers)
get a green background fill.

Uses lark-cli shortcuts:
  - sheets +info            — get current sheet dimensions
  - sheets +add-dimension   — expand rows if needed
  - sheets +write           — overwrite data in batches
  - sheets +batch-set-style — highlight new case rows

Dependencies: lark-cli (authenticated as user), merged.db must exist.
"""

import json
import logging
import os
import shlex
import sqlite3
import subprocess
import tempfile
from pathlib import Path

LOG = logging.getLogger("lark_sync")

# ── Target config ─────────────────────────────────────────────────────
SPREADSHEET_TOKEN = "ZkL0sFqKMhNO1vtq3t1cn8X7nhg"
SHEET_ID = "34f9f3"  # "Tro案件" worksheet
NUM_COLUMNS = 20      # A..T

# Column order matches export_excel.py's TRO_COLUMNS (primary set, 20 cols)
SELECT_SQL = """
    SELECT filing_date, case_number, title, case_type, plaintiff, plaintiff_cn,
           brand, brand_title, law_firm_abbr, law_firm, lawyer, description,
           court, judge, cause, date_hit, state, url, source, created_at, extra
    FROM tro_cases
    ORDER BY filing_date DESC, case_number DESC
"""

HEADERS = [
    "Date Filed", "Case Number", "Case Name", "Nature of Suit",
    "Plaintiff", "Plaintiff (CN)", "Brand", "Brand Title",
    "Law Firms Abbr", "Law Firms", "Lawyer", "Description",
    "Court", "Judge", "Cause", "Date Hit",
    "State", "URL", "Source", "Created At",
]

BATCH_ROWS = 300            # Conservative — argv on macOS caps at ~256KB; 300 rows ≈ 80KB
HIGHLIGHT_COLOR = "#E2EFDA"  # Light green (matches Excel highlight)


def _run_lark(args: list[str], values_file: str | None = None) -> dict:
    """Run a lark-cli command, return parsed JSON."""
    env = os.environ.copy()
    # Ensure lark-cli is on PATH regardless of how the parent shell starts
    env["PATH"] = "/opt/homebrew/bin:" + env.get("PATH", "")
    # Silence proxy warning to keep logs clean (optional)
    env.setdefault("LARK_CLI_NO_PROXY", "0")

    cmd = ["lark-cli"] + args
    LOG.debug("exec: %s", " ".join(shlex.quote(a) for a in cmd[:6]) + " ...")
    result = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if result.returncode != 0:
        raise RuntimeError(
            f"lark-cli failed (exit {result.returncode}): {result.stderr.strip()}"
        )
    # Strip warning lines that start with [lark-cli]
    out_lines = [l for l in result.stdout.splitlines() if not l.startswith("[lark-cli]")]
    out = "\n".join(out_lines).strip()
    try:
        return json.loads(out)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"lark-cli output not JSON: {out[:500]}") from e


def _row_number_to_letter(n: int) -> str:
    """Convert 1-based column index to spreadsheet letter (1 -> A, 27 -> AA)."""
    result = ""
    while n > 0:
        n, rem = divmod(n - 1, 26)
        result = chr(65 + rem) + result
    return result


def _range(start_row: int, end_row: int) -> str:
    """Build A1-style range covering columns 1..NUM_COLUMNS for the given row span."""
    last_col = _row_number_to_letter(NUM_COLUMNS)  # "T"
    return f"{SHEET_ID}!A{start_row}:{last_col}{end_row}"


def _read_data_rows(db_path: Path) -> tuple[list[list[str]], list[str]]:
    """Return (data_rows, case_numbers_in_order)."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    rows = conn.execute(SELECT_SQL).fetchall()
    conn.close()

    data: list[list[str]] = []
    case_numbers: list[str] = []
    for r in rows:
        # Expand sources from extra.sources if present
        src = r["source"] or ""
        try:
            extra = json.loads(r["extra"] or "{}")
            sources = extra.get("sources", [])
            if isinstance(sources, list) and sources:
                src = ", ".join(sources)
        except (json.JSONDecodeError, TypeError):
            pass

        data.append([
            r["filing_date"] or "",
            r["case_number"] or "",
            r["title"] or "",
            r["case_type"] or "",
            r["plaintiff"] or "",
            r["plaintiff_cn"] or "",
            r["brand"] or "",
            r["brand_title"] or "",
            r["law_firm_abbr"] or "",
            r["law_firm"] or "",
            r["lawyer"] or "",
            r["description"] or "",
            r["court"] or "",
            r["judge"] or "",
            r["cause"] or "",
            r["date_hit"] or "",
            r["state"] or "",
            r["url"] or "",
            src,
            r["created_at"] or "",
        ])
        case_numbers.append(r["case_number"] or "")

    return data, case_numbers


def _get_sheet_row_count() -> int:
    """Read current row_count for the target sheet."""
    result = _run_lark([
        "sheets", "+info",
        "--spreadsheet-token", SPREADSHEET_TOKEN,
        "--as", "user",
    ])
    sheets = result.get("data", {}).get("sheets", {}).get("sheets", [])
    for s in sheets:
        if s.get("sheet_id") == SHEET_ID:
            return s.get("grid_properties", {}).get("row_count", 0)
    raise RuntimeError(f"Sheet {SHEET_ID} not found in spreadsheet")


DIMENSION_BATCH = 5000  # lark-cli +add-dimension caps at 5000/request


def _ensure_row_capacity(needed_rows: int) -> None:
    """Ensure the sheet has at least `needed_rows` rows (incl. header).

    Expansion is batched because lark-cli +add-dimension caps --length at 5000.
    """
    current = _get_sheet_row_count()
    if current >= needed_rows:
        LOG.info("Sheet has %d rows, need %d — no expansion needed", current, needed_rows)
        return
    delta = needed_rows - current
    LOG.info("Adding %d rows (current=%d, need=%d) in batches of %d",
             delta, current, needed_rows, DIMENSION_BATCH)
    remaining = delta
    while remaining > 0:
        chunk = min(remaining, DIMENSION_BATCH)
        _run_lark([
            "sheets", "+add-dimension",
            "--spreadsheet-token", SPREADSHEET_TOKEN,
            "--sheet-id", SHEET_ID,
            "--dimension", "ROWS",
            "--length", str(chunk),
            "--as", "user",
        ])
        LOG.info("  +%d rows (remaining %d)", chunk, remaining - chunk)
        remaining -= chunk


def _write_batch(start_row: int, batch: list[list[str]]) -> None:
    """Write a batch of rows starting at `start_row` (1-indexed)."""
    end_row = start_row + len(batch) - 1
    rng = _range(start_row, end_row)

    # lark-cli +write takes --values as JSON; pass via a temp file only
    # through the argv (no file flag exists), so we inline it.
    values_json = json.dumps(batch, ensure_ascii=False, separators=(",", ":"))
    _run_lark([
        "sheets", "+write",
        "--spreadsheet-token", SPREADSHEET_TOKEN,
        "--range", rng,
        "--values", values_json,
        "--as", "user",
    ])
    LOG.info("  wrote rows %d..%d (%d rows)", start_row, end_row, len(batch))


def _clear_old_data(last_data_row: int, new_last_row: int) -> None:
    """Clear rows new_last_row+1..last_data_row (leftover from previous sync)."""
    if last_data_row <= new_last_row:
        return
    empty_rows = last_data_row - new_last_row
    LOG.info("Clearing %d leftover rows (%d..%d)", empty_rows, new_last_row + 1, last_data_row)
    empty_row = [""] * NUM_COLUMNS
    # Clear in batches
    start = new_last_row + 1
    while start <= last_data_row:
        end = min(start + BATCH_ROWS - 1, last_data_row)
        batch = [empty_row] * (end - start + 1)
        _write_batch(start, batch)
        start = end + 1


STYLE_RANGES_PER_CALL = 50  # Feishu API refuses too many ranges in one call


def _apply_highlights(highlight_rows: list[int]) -> None:
    """Apply green background to the given 1-indexed row numbers.

    Handles arbitrary highlight counts by:
    1. Compressing consecutive rows into continuous ranges.
    2. Chunking the resulting ranges into groups of STYLE_RANGES_PER_CALL
       and issuing one batch-set-style call per chunk.
    """
    if not highlight_rows:
        return
    LOG.info("Highlighting %d new rows", len(highlight_rows))

    # Compress consecutive row numbers into ranges for efficiency
    ranges: list[tuple[int, int]] = []
    for row in sorted(highlight_rows):
        if ranges and ranges[-1][1] + 1 == row:
            ranges[-1] = (ranges[-1][0], row)
        else:
            ranges.append((row, row))

    last_col = _row_number_to_letter(NUM_COLUMNS)
    range_strings = [
        f"{SHEET_ID}!A{s}:{last_col}{e}" for s, e in ranges
    ]

    # Chunk the ranges to stay under API limits
    total_chunks = (len(range_strings) + STYLE_RANGES_PER_CALL - 1) // STYLE_RANGES_PER_CALL
    for i in range(0, len(range_strings), STYLE_RANGES_PER_CALL):
        chunk = range_strings[i:i + STYLE_RANGES_PER_CALL]
        payload = [{
            "ranges": chunk,
            "style": {"backColor": HIGHLIGHT_COLOR},
        }]
        _run_lark([
            "sheets", "+batch-set-style",
            "--spreadsheet-token", SPREADSHEET_TOKEN,
            "--data", json.dumps(payload, ensure_ascii=False),
            "--as", "user",
        ])
        LOG.info("  style batch %d/%d: %d ranges",
                 i // STYLE_RANGES_PER_CALL + 1, total_chunks, len(chunk))

    LOG.info("  total %d range groups applied", len(ranges))


STYLE_BATCH_ROWS = 1000  # Feishu API limits style range size


def _clear_all_highlights(last_data_row: int) -> None:
    """Remove any existing green highlight from the previous run."""
    if last_data_row < 2:
        return
    LOG.info("Clearing old highlights on rows 2..%d", last_data_row)
    last_col = _row_number_to_letter(NUM_COLUMNS)
    start = 2
    while start <= last_data_row:
        end = min(start + STYLE_BATCH_ROWS - 1, last_data_row)
        payload = [{
            "ranges": [f"{SHEET_ID}!A{start}:{last_col}{end}"],
            "style": {"backColor": "#FFFFFF"},
        }]
        _run_lark([
            "sheets", "+batch-set-style",
            "--spreadsheet-token", SPREADSHEET_TOKEN,
            "--data", json.dumps(payload, ensure_ascii=False),
            "--as", "user",
        ])
        LOG.info("  cleared rows %d..%d", start, end)
        start = end + 1


def sync_to_feishu(
    db_path: str | Path = "merged.db",
    highlight_case_numbers: set[str] | None = None,
    clear_old_highlights: bool = True,
) -> dict:
    """Sync merged.db contents to the Feishu "Tro案件" sheet.

    Args:
        db_path: Path to merged SQLite DB.
        highlight_case_numbers: Case numbers whose rows should be highlighted green.
        clear_old_highlights: If True, remove any existing green highlight before writing.

    Returns:
        {"rows": N, "new_highlighted": N, "batches": N}
    """
    db_path = Path(db_path)
    if not db_path.exists():
        raise FileNotFoundError(f"merged DB not found: {db_path}")

    highlight_set = highlight_case_numbers or set()

    LOG.info("Reading %s ...", db_path)
    data_rows, case_numbers = _read_data_rows(db_path)
    total = len(data_rows)
    LOG.info("Loaded %d data rows", total)

    # Figure out which rows (1-indexed in sheet) are "new"
    # Row 1 = header, data starts at row 2
    highlight_rows: list[int] = []
    if highlight_set:
        for idx, cn in enumerate(case_numbers):
            if cn in highlight_set:
                highlight_rows.append(idx + 2)  # +2 because of header at row 1
        LOG.info("  %d rows match highlight set", len(highlight_rows))

    # Read current sheet size to know what to clear afterwards
    current_row_count = _get_sheet_row_count()
    needed_rows = total + 1  # +1 for header

    # Ensure capacity
    _ensure_row_capacity(needed_rows)

    # Clear previous-run highlights (on rows we're about to overwrite)
    if clear_old_highlights:
        clear_upto = min(current_row_count, needed_rows)
        _clear_all_highlights(clear_upto)

    # Write header (row 1)
    LOG.info("Writing header (row 1)")
    _write_batch(1, [HEADERS])

    # Write data in batches starting at row 2
    LOG.info("Writing %d data rows in batches of %d", total, BATCH_ROWS)
    batches = 0
    start_row = 2
    for i in range(0, total, BATCH_ROWS):
        batch = data_rows[i:i + BATCH_ROWS]
        _write_batch(start_row + i, batch)
        batches += 1

    new_last_row = 1 + total

    # Clear any leftover data below our new data
    _clear_old_data(current_row_count, new_last_row)

    # Apply highlights
    _apply_highlights(highlight_rows)

    LOG.info("✔ Feishu sync complete: %d rows, %d highlighted, %d batches",
             total, len(highlight_rows), batches)

    return {
        "rows": total,
        "new_highlighted": len(highlight_rows),
        "batches": batches,
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    import sys
    highlight = set()
    if len(sys.argv) > 1:
        # Optional: pass a JSON file of case_numbers to highlight
        highlight = set(json.loads(Path(sys.argv[1]).read_text()))
    sync_to_feishu("merged.db", highlight_case_numbers=highlight)
