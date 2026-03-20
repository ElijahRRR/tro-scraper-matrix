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
        case_number TEXT NOT NULL UNIQUE,
        title TEXT NOT NULL,
        url TEXT NOT NULL,
        filing_date TEXT,
        court TEXT,
        plaintiff TEXT,
        brand TEXT,
        law_firm TEXT,
        state TEXT,
        case_type TEXT,
        trademarks TEXT DEFAULT '[]',
        product_categories TEXT DEFAULT '[]',
        summary TEXT,
        extra TEXT DEFAULT '{}',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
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

# Columns that may need migration (added in v2)
_V2_COLUMNS = {
    "case_type": "TEXT",
    "trademarks": "TEXT DEFAULT '[]'",
    "product_categories": "TEXT DEFAULT '[]'",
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
            if "case_number TEXT NOT NULL UNIQUE" not in table_sql:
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
    """Add v2 columns if they don't exist."""
    for col_name, col_type in _V2_COLUMNS.items():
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
    existing = conn.execute(
        "SELECT * FROM tro_cases WHERE case_number=?",
        (case.case_number,),
    ).fetchone()

    existing_extra = _load_extra(existing["extra"]) if existing else {}
    merged_extra = _merge_extra(
        existing_extra, case.extra,
        existing_source=existing["source"] if existing else None,
        incoming_source=case.source,
    )

    source = existing["source"] if existing else case.source
    title = _merge_text(existing["title"] if existing else None, case.title, prefer_longer=True)
    url = _merge_text(existing["url"] if existing else None, case.url, prefer_longer=True)
    filing_date = _merge_text(existing["filing_date"] if existing else None, case.filing_date)
    court = _merge_text(existing["court"] if existing else None, case.court, prefer_longer=True)
    plaintiff = _merge_text(existing["plaintiff"] if existing else None, case.plaintiff, prefer_longer=True)
    brand = _merge_text(existing["brand"] if existing else None, case.brand, prefer_longer=True)
    law_firm = _merge_text(existing["law_firm"] if existing else None, case.law_firm)
    state = _merge_text(existing["state"] if existing else None, case.state)
    case_type = _merge_text(existing["case_type"] if existing else None, getattr(case, "case_type", None))
    summary = _merge_text(existing["summary"] if existing else None, case.summary, prefer_longer=True)

    existing_trademarks = _load_json_list(existing["trademarks"] if existing else None)
    incoming_trademarks = case.trademarks if hasattr(case, "trademarks") else []
    merged_trademarks = _merge_json_list(existing_trademarks, incoming_trademarks)

    existing_categories = _load_json_list(existing["product_categories"] if existing else None)
    incoming_categories = case.product_categories if hasattr(case, "product_categories") else []
    merged_categories = _merge_json_list(existing_categories, incoming_categories)

    conn.execute(
        """
            INSERT INTO tro_cases (source, case_number, title, url, filing_date,
                                   court, plaintiff, brand, law_firm, state,
                                   case_type, trademarks, product_categories,
                                   summary, extra)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(case_number) DO UPDATE SET
                source=excluded.source,
                title=excluded.title,
                url=excluded.url,
                filing_date=excluded.filing_date,
                court=excluded.court,
                plaintiff=excluded.plaintiff,
                brand=excluded.brand,
                law_firm=excluded.law_firm,
                state=excluded.state,
                case_type=excluded.case_type,
                trademarks=excluded.trademarks,
                product_categories=excluded.product_categories,
                summary=excluded.summary,
                extra=excluded.extra
        """,
        (
            source, case.case_number, title, url, filing_date,
            court, plaintiff, brand, law_firm, state,
            case_type,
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
