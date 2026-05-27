from __future__ import annotations

import logging
import sqlite3
import json
from pathlib import Path
from typing import Optional

from models.case import TROCase

from config import DB_PATH

LOGGER = logging.getLogger(__name__)

CREATE_TRO_CASES_SQL = """
    CREATE TABLE IF NOT EXISTS tro_cases (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source TEXT NOT NULL,
        case_number TEXT NOT NULL,
        court_code TEXT NOT NULL DEFAULT '',
        title TEXT NOT NULL,
        url TEXT NOT NULL,
        filing_date TEXT,
        court TEXT,
        plaintiff TEXT,
        brand TEXT,
        law_firm TEXT,
        state TEXT,
        case_type TEXT,
        plaintiff_cn TEXT,
        brand_title TEXT,
        law_firm_abbr TEXT,
        lawyer TEXT,
        description TEXT,
        judge TEXT,
        cause TEXT,
        date_hit TEXT,
        trademarks TEXT DEFAULT '[]',
        product_categories TEXT DEFAULT '[]',
        summary TEXT,
        extra TEXT DEFAULT '{}',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (case_number, court_code)
    )
"""

CREATE_TRADEMARK_IMAGES_SQL = """
    CREATE TABLE IF NOT EXISTS trademark_images (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        case_number TEXT,
        brand TEXT,
        image_type TEXT NOT NULL,
        image_url TEXT NOT NULL,
        local_path TEXT,
        registration_no TEXT,
        source TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
"""

# Columns that may need migration
_MIGRATION_COLUMNS = {
    # v2
    "case_type": "TEXT",
    "trademarks": "TEXT DEFAULT '[]'",
    "product_categories": "TEXT DEFAULT '[]'",
    # v3 - saibeiip extended fields
    "plaintiff_cn": "TEXT",
    "brand_title": "TEXT",
    "law_firm_abbr": "TEXT",
    "lawyer": "TEXT",
    "description": "TEXT",
    "judge": "TEXT",
    "cause": "TEXT",
    "date_hit": "TEXT",
}


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path = DB_PATH):
    conn = get_connection(db_path)
    try:
        table_sql = _get_table_sql(conn)
        if table_sql is None:
            conn.execute(CREATE_TRO_CASES_SQL)
        else:
            # Schema change: add court_code column + composite unique key
            if "court_code" not in table_sql or \
               "UNIQUE (case_number, court_code)" not in table_sql:
                _migrate_to_composite_key(conn)
                # Re-read the SQL after migration
                table_sql = _get_table_sql(conn) or table_sql
            elif "case_number TEXT NOT NULL UNIQUE" in table_sql:
                _migrate_case_table(conn)
            _add_missing_columns(conn, table_sql)

        conn.execute(CREATE_TRADEMARK_IMAGES_SQL)
        conn.commit()
    finally:
        conn.close()


def _get_table_sql(conn: sqlite3.Connection) -> Optional[str]:
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='tro_cases'"
    ).fetchone()
    return row["sql"] if row else None


def _add_missing_columns(conn: sqlite3.Connection, table_sql: str):
    """Add missing columns if they don't exist."""
    for col_name, col_type in _MIGRATION_COLUMNS.items():
        if col_name not in table_sql:
            LOGGER.info("Adding column %s to tro_cases", col_name)
            conn.execute(f"ALTER TABLE tro_cases ADD COLUMN {col_name} {col_type}")


def _merge_text(existing: Optional[str], incoming: Optional[str],
                *, prefer_longer: bool = False) -> Optional[str]:
    if incoming in (None, ""):
        return existing
    if existing in (None, ""):
        return incoming
    if prefer_longer and len(incoming) > len(existing):
        return incoming
    return existing


def _load_extra(value: Optional[str | dict]) -> dict:
    if isinstance(value, dict):
        return dict(value)
    if not value:
        return {}
    try:
        loaded = json.loads(value)
    except json.JSONDecodeError:
        return {}
    return loaded if isinstance(loaded, dict) else {}


def _load_json_list(value: Optional[str | list]) -> list:
    if isinstance(value, list):
        return list(value)
    if not value:
        return []
    try:
        loaded = json.loads(value)
    except json.JSONDecodeError:
        return []
    return loaded if isinstance(loaded, list) else []


def _merge_extra(existing: dict, incoming: dict,
                 *, existing_source: Optional[str],
                 incoming_source: Optional[str]) -> dict:
    merged = dict(existing)
    for key, value in incoming.items():
        if value not in (None, "", [], {}):
            merged[key] = value

    sources: list[str] = []
    existing_sources = existing.get("sources", [])
    if isinstance(existing_sources, str):
        existing_sources = [existing_sources]
    elif not isinstance(existing_sources, list):
        existing_sources = []
    for source in existing_sources:
        if source and source not in sources:
            sources.append(source)
    for source in (existing_source, incoming_source):
        if source and source not in sources:
            sources.append(source)
    if sources:
        merged["sources"] = sources
    return merged


def _merge_json_list(existing: list, incoming: list) -> list:
    merged = list(existing)
    for item in incoming:
        if item and item not in merged:
            merged.append(item)
    return merged


def _upsert_case(conn: sqlite3.Connection, case: TROCase, *, commit: bool) -> bool:
    from cleaning_engine import court_to_code

    # Composite key: (case_number, court_code) — same case_number in different
    # courts is a different case. Cases with empty court info share the ""
    # bucket and fall back to case_number-only matching.
    incoming_court_code = court_to_code(case.court)

    # Match strategy:
    # 1. Exact composite match: (case_number, court_code)
    # 2. If incoming has known court but no composite match exists, try
    #    matching against an existing row with empty court_code — that row
    #    is a pre-disambiguation placeholder and we should fill it in.
    # 3. If incoming has no court (court_code=""), match against any existing
    #    row with the same case_number (prefer the one with non-empty
    #    court_code if multiple).
    existing = conn.execute(
        "SELECT * FROM tro_cases WHERE case_number=? AND court_code=?",
        (case.case_number, incoming_court_code),
    ).fetchone()

    if not existing and incoming_court_code:
        # Look for a placeholder row without court_code
        placeholder = conn.execute(
            "SELECT * FROM tro_cases WHERE case_number=? AND court_code=''",
            (case.case_number,),
        ).fetchone()
        if placeholder:
            # Merge into the placeholder AND upgrade its court_code
            existing = placeholder
            conn.execute(
                "UPDATE tro_cases SET court_code=? WHERE id=?",
                (incoming_court_code, placeholder["id"]),
            )

    if not existing and not incoming_court_code:
        # Incoming has no court; pick any existing row with same case_number
        # Prefer one with a populated court_code (richer), fall back to ''
        existing = conn.execute(
            "SELECT * FROM tro_cases WHERE case_number=? "
            "ORDER BY CASE WHEN court_code='' THEN 1 ELSE 0 END LIMIT 1",
            (case.case_number,),
        ).fetchone()

    existing_extra = _load_extra(existing["extra"]) if existing else {}
    merged_extra = _merge_extra(
        existing_extra, case.extra,
        existing_source=existing["source"] if existing else None,
        incoming_source=case.source,
    )

    def _ex(col):
        """Get existing column value safely."""
        if not existing:
            return None
        try:
            return existing[col]
        except (IndexError, KeyError):
            return None

    source = _ex("source") or case.source
    title = _merge_text(_ex("title"), case.title, prefer_longer=True)
    url = _merge_text(_ex("url"), case.url, prefer_longer=True)
    filing_date = _merge_text(_ex("filing_date"), case.filing_date)
    court = _merge_text(_ex("court"), case.court, prefer_longer=True)
    plaintiff = _merge_text(_ex("plaintiff"), case.plaintiff, prefer_longer=True)
    brand = _merge_text(_ex("brand"), case.brand, prefer_longer=True)
    law_firm = _merge_text(_ex("law_firm"), case.law_firm)
    state = _merge_text(_ex("state"), case.state)
    case_type = _merge_text(_ex("case_type"), getattr(case, "case_type", None))
    summary = _merge_text(_ex("summary"), case.summary, prefer_longer=True)

    # v3 extended fields
    plaintiff_cn = _merge_text(_ex("plaintiff_cn"), getattr(case, "plaintiff_cn", None))
    brand_title = _merge_text(_ex("brand_title"), getattr(case, "brand_title", None))
    law_firm_abbr = _merge_text(_ex("law_firm_abbr"), getattr(case, "law_firm_abbr", None))
    lawyer = _merge_text(_ex("lawyer"), getattr(case, "lawyer", None))
    description = _merge_text(_ex("description"), getattr(case, "description", None))
    judge = _merge_text(_ex("judge"), getattr(case, "judge", None))
    cause = _merge_text(_ex("cause"), getattr(case, "cause", None))
    date_hit = _merge_text(_ex("date_hit"), getattr(case, "date_hit", None))

    existing_trademarks = _load_json_list(_ex("trademarks"))
    incoming_trademarks = case.trademarks if hasattr(case, "trademarks") else []
    merged_trademarks = _merge_json_list(existing_trademarks, incoming_trademarks)

    existing_categories = _load_json_list(_ex("product_categories"))
    incoming_categories = case.product_categories if hasattr(case, "product_categories") else []
    merged_categories = _merge_json_list(existing_categories, incoming_categories)

    # Determine effective court_code for storage: prefer known over empty
    # (a matched placeholder row already had court_code upgraded above; here
    # we just use incoming's court_code when it's non-empty).
    stored_court_code = incoming_court_code
    if existing and existing["court_code"] and not incoming_court_code:
        stored_court_code = existing["court_code"]

    if existing:
        # UPDATE the existing row in-place
        conn.execute(
            """
            UPDATE tro_cases SET
                source=?, title=?, url=?, filing_date=?,
                court=?, plaintiff=?, brand=?, law_firm=?, state=?,
                case_type=?, plaintiff_cn=?, brand_title=?,
                law_firm_abbr=?, lawyer=?, description=?,
                judge=?, cause=?, date_hit=?,
                trademarks=?, product_categories=?,
                summary=?, extra=?, court_code=?
            WHERE id=?
            """,
            (
                source, title, url, filing_date,
                court, plaintiff, brand, law_firm, state,
                case_type, plaintiff_cn, brand_title,
                law_firm_abbr, lawyer, description,
                judge, cause, date_hit,
                json.dumps(merged_trademarks, ensure_ascii=False),
                json.dumps(merged_categories, ensure_ascii=False),
                summary,
                json.dumps(merged_extra, ensure_ascii=False, sort_keys=True),
                stored_court_code,
                existing["id"],
            ),
        )
    else:
        # INSERT new row
        conn.execute(
            """
            INSERT INTO tro_cases (source, case_number, court_code, title, url, filing_date,
                                   court, plaintiff, brand, law_firm, state,
                                   case_type, plaintiff_cn, brand_title,
                                   law_firm_abbr, lawyer, description,
                                   judge, cause, date_hit,
                                   trademarks, product_categories,
                                   summary, extra)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                source, case.case_number, stored_court_code, title, url, filing_date,
                court, plaintiff, brand, law_firm, state,
                case_type, plaintiff_cn, brand_title,
                law_firm_abbr, lawyer, description,
                judge, cause, date_hit,
                json.dumps(merged_trademarks, ensure_ascii=False),
                json.dumps(merged_categories, ensure_ascii=False),
                summary,
                json.dumps(merged_extra, ensure_ascii=False, sort_keys=True),
            ),
        )
    if commit:
        conn.commit()
    return True


def _migrate_case_table(conn: sqlite3.Connection):
    LOGGER.info("Migrating tro_cases schema to canonical case_number uniqueness")
    rows = conn.execute("SELECT * FROM tro_cases ORDER BY id ASC").fetchall()
    conn.execute("ALTER TABLE tro_cases RENAME TO tro_cases_legacy")
    conn.execute(CREATE_TRO_CASES_SQL)

    for row in rows:
        case = TROCase(
            source=row["source"],
            case_number=row["case_number"],
            title=row["title"],
            url=row["url"],
            filing_date=row["filing_date"],
            court=row["court"],
            plaintiff=row["plaintiff"],
            brand=row["brand"],
            law_firm=row["law_firm"],
            state=row["state"],
            summary=row["summary"],
            extra=_load_extra(row["extra"]),
        )
        _upsert_case(conn, case, commit=False)

    conn.execute("DROP TABLE tro_cases_legacy")
    conn.commit()


def _migrate_to_composite_key(conn: sqlite3.Connection):
    """Schema migration: UNIQUE(case_number) → UNIQUE(case_number, court_code).

    Adds a court_code column and populates it from court via court_to_code().
    Preserves existing row IDs and data.
    """
    from cleaning_engine import court_to_code

    LOGGER.info("Migrating tro_cases schema to composite UNIQUE(case_number, court_code)")

    # Read existing rows BEFORE any schema changes
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM tro_cases ORDER BY id ASC"
    ).fetchall()]
    LOGGER.info("  loaded %d existing rows", len(rows))

    # Rename old table, create new, copy data row by row
    conn.execute("ALTER TABLE tro_cases RENAME TO tro_cases_legacy_pre_composite")
    conn.execute(CREATE_TRO_CASES_SQL)

    # Build insert column list dynamically based on what legacy had
    legacy_cols = list(rows[0].keys()) if rows else []
    writeable = [c for c in legacy_cols if c not in ("id",)]
    if "court_code" not in writeable:
        writeable.append("court_code")

    placeholders = ", ".join("?" for _ in writeable)
    cols_sql = ", ".join(writeable)
    insert_sql = f"INSERT INTO tro_cases ({cols_sql}) VALUES ({placeholders})"

    inserted = 0
    skipped = 0
    for row in rows:
        court_code = court_to_code(row.get("court"))
        values = []
        for col in writeable:
            if col == "court_code":
                values.append(court_code)
            else:
                values.append(row.get(col))
        try:
            conn.execute(insert_sql, values)
            inserted += 1
        except sqlite3.IntegrityError:
            # Rare: two legacy rows that now map to the same (case_number, court_code)
            # — keep the first, skip the second. We log for visibility.
            skipped += 1
            LOGGER.debug("Skipped duplicate after migration: case=%s court_code=%s",
                         row.get("case_number"), court_code)

    conn.execute("DROP TABLE tro_cases_legacy_pre_composite")
    conn.commit()
    LOGGER.info("  migrated %d rows (%d skipped as duplicates)", inserted, skipped)


def upsert_case(case: TROCase, db_path: Path = DB_PATH) -> bool:
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        if not case.case_number:
            raise ValueError(f"case_number is empty for source={case.source!r} title={case.title!r}")
        if not case.url:
            raise ValueError(f"url is empty for case_number={case.case_number!r}")
        return _upsert_case(conn, case, commit=True)
    finally:
        conn.close()


def upsert_image(*, case_number: str = None, brand: str = None,
                 image_type: str, image_url: str, local_path: str = None,
                 registration_no: str = None, source: str,
                 db_path: Path = DB_PATH) -> bool:
    """Insert or update a trademark image record."""
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        existing = conn.execute(
            "SELECT id FROM trademark_images WHERE image_url=? AND source=?",
            (image_url, source),
        ).fetchone()
        if existing:
            conn.execute(
                """UPDATE trademark_images SET case_number=?, brand=?, image_type=?,
                   local_path=?, registration_no=? WHERE id=?""",
                (case_number, brand, image_type, local_path, registration_no, existing["id"]),
            )
        else:
            conn.execute(
                """INSERT INTO trademark_images
                   (case_number, brand, image_type, image_url, local_path, registration_no, source)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (case_number, brand, image_type, image_url, local_path, registration_no, source),
            )
        conn.commit()
        return True
    finally:
        conn.close()


def query_cases(source: str = None, limit: int = 20, db_path: Path = DB_PATH) -> list[dict]:
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        if source:
            rows = conn.execute(
                "SELECT * FROM tro_cases WHERE source=? ORDER BY id DESC LIMIT ?",
                (source, limit)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM tro_cases ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def count_cases(source: str = None, db_path: Path = DB_PATH) -> int:
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        if source:
            row = conn.execute("SELECT COUNT(*) FROM tro_cases WHERE source=?", (source,)).fetchone()
        else:
            row = conn.execute("SELECT COUNT(*) FROM tro_cases").fetchone()
        return row[0]
    finally:
        conn.close()
