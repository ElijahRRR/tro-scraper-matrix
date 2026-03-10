from __future__ import annotations

import logging
import sqlite3
import json
from pathlib import Path
from typing import Optional

from models.case import TROCase

DB_PATH = Path(__file__).parent.parent / "tro_cases.db"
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
        summary TEXT,
        extra TEXT DEFAULT '{}',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
"""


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
            conn.commit()
            return
        if "case_number TEXT NOT NULL UNIQUE" not in table_sql:
            _migrate_case_table(conn)
        conn.commit()
    finally:
        conn.close()


def _get_table_sql(conn: sqlite3.Connection) -> Optional[str]:
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='tro_cases'"
    ).fetchone()
    return row["sql"] if row else None


def _merge_text(existing: Optional[str], incoming: Optional[str], *, prefer_longer: bool = False) -> Optional[str]:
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


def _merge_extra(existing: dict, incoming: dict, *, existing_source: Optional[str], incoming_source: Optional[str]) -> dict:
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


def _upsert_case(conn: sqlite3.Connection, case: TROCase, *, commit: bool) -> bool:
    existing = conn.execute(
        "SELECT * FROM tro_cases WHERE case_number=?",
        (case.case_number,),
    ).fetchone()

    existing_extra = _load_extra(existing["extra"]) if existing else {}
    merged_extra = _merge_extra(
        existing_extra,
        case.extra,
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
    summary = _merge_text(existing["summary"] if existing else None, case.summary, prefer_longer=True)

    conn.execute(
        """
            INSERT INTO tro_cases (source, case_number, title, url, filing_date,
                                   court, plaintiff, brand, law_firm, state, summary, extra)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                summary=excluded.summary,
                extra=excluded.extra
        """,
        (
            source,
            case.case_number,
            title,
            url,
            filing_date,
            court,
            plaintiff,
            brand,
            law_firm,
            state,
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


def normalize_case_number(value: Optional[str], **kwargs) -> str:
    from models.case import normalize_case_number as _normalize_case_number

    return _normalize_case_number(value, **kwargs)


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
