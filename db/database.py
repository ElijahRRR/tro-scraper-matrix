import sqlite3
import json
from pathlib import Path
from models.case import TROCase

DB_PATH = Path(__file__).parent.parent / "tro_cases.db"


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path = DB_PATH):
    conn = get_connection(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS tro_cases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,
            case_number TEXT NOT NULL,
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
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(source, case_number)
        )
    """)
    conn.commit()
    conn.close()


def upsert_case(case: TROCase, db_path: Path = DB_PATH) -> bool:
    conn = get_connection(db_path)
    try:
        conn.execute("""
            INSERT INTO tro_cases (source, case_number, title, url, filing_date,
                                   court, plaintiff, brand, law_firm, state, summary, extra)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source, case_number) DO UPDATE SET
                title=excluded.title, url=excluded.url, filing_date=excluded.filing_date,
                court=excluded.court, plaintiff=excluded.plaintiff, brand=excluded.brand,
                law_firm=excluded.law_firm, state=excluded.state, summary=excluded.summary,
                extra=excluded.extra
        """, (
            case.source, case.case_number, case.title, case.url,
            case.filing_date, case.court, case.plaintiff, case.brand,
            case.law_firm, case.state, case.summary, json.dumps(case.extra, ensure_ascii=False),
        ))
        conn.commit()
        return True
    finally:
        conn.close()


def query_cases(source: str = None, limit: int = 20, db_path: Path = DB_PATH) -> list[dict]:
    conn = get_connection(db_path)
    if source:
        rows = conn.execute(
            "SELECT * FROM tro_cases WHERE source=? ORDER BY id DESC LIMIT ?",
            (source, limit)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM tro_cases ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def count_cases(source: str = None, db_path: Path = DB_PATH) -> int:
    conn = get_connection(db_path)
    if source:
        row = conn.execute("SELECT COUNT(*) FROM tro_cases WHERE source=?", (source,)).fetchone()
    else:
        row = conn.execute("SELECT COUNT(*) FROM tro_cases").fetchone()
    conn.close()
    return row[0]
