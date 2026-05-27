"""Merge all 5 source databases into a single deduplicated master DB.

Merge order (highest quality first):
  1. saibeiip  — richest metadata (plaintiff_cn, cause, lawyer, judge, etc.)
  2. 123tro    — full caseTitle, plaintiff, law_firm_abbr, court
  3. 61tro     — largest volume, good caseTitle and court
  4. ipsebe    — case_type coverage
  5. worldtro  — state coverage

Rules:
  - case_number is the UNIQUE KEY for deduplication
  - All text fields: keep existing, fill only when empty (no overwrite)
  - source: accumulate all sources in extra.sources array
  - url: keep first writer (highest quality source)
  - court: normalize Chinese names to standard English before merging
  - Final export sorted by case_number DESC
"""

import json
import logging
import re
import sqlite3
from pathlib import Path

from db.database import init_db, get_connection, CREATE_TRO_CASES_SQL

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
LOG = logging.getLogger("merge")

# ── Source databases in merge order ─────────────────────────────────────
MERGE_ORDER = [
    ("saibeiip",  "saibeiip.db",    None),
    ("123tro",    "123tro.db",      None),
    ("61tro",     "61tro.db",       None),
    ("ipsebe",    "ipsebe.db",      None),
    ("worldtro",  "worldtro.db",    None),
]

OUTPUT_DB = "merged.db"

# ── Chinese → English court mapping ────────────────────────────────────
# Multiple Chinese variants map to the same standard English name.
COURT_EN_MAP = {
    # Illinois
    "伊利诺伊州北区地方法院": "United States District Court, Illinois Northern",
    "伊利诺伊州北区法院": "United States District Court, Illinois Northern",
    "伊利诺伊州南区法院": "United States District Court, Illinois Southern",
    # Florida
    "佛罗里达州南部地方法院": "United States District Court, Florida Southern",
    "佛罗里达州南区法院": "United States District Court, Florida Southern",
    "佛罗里达南区法院": "United States District Court, Florida Southern",
    "佛罗里达州中区法院": "United States District Court, Florida Middle",
    "佛罗里达中区地方法院": "United States District Court, Florida Middle",
    # New York
    "纽约南区地方法院": "United States District Court, New York Southern",
    "纽约州南区法院": "United States District Court, New York Southern",
    "纽约东区地方法院": "United States District Court, New York Eastern",
    "纽约州东区法院": "United States District Court, New York Eastern",
    "纽约北区地方法院": "United States District Court, New York Northern",
    "纽约州西区法院": "United States District Court, New York Western",
    # Pennsylvania
    "宾夕法尼亚州西区法院": "United States District Court, Pennsylvania Western",
    "宾夕法尼亚州西区 法院": "United States District Court, Pennsylvania Western",
    "宾夕法尼亚州东区地方法院": "United States District Court, Pennsylvania Eastern",
    "宾夕法尼亚州东区法院": "United States District Court, Pennsylvania Eastern",
    # Texas
    "得克萨斯州西区法院": "United States District Court, Texas Western",
    "得克萨斯州西区地方法院": "United States District Court, Texas Western",
    "得克萨斯州西区": "United States District Court, Texas Western",
    "德克萨斯州西区法院": "United States District Court, Texas Western",
    "得克萨斯州东区法院": "United States District Court, Texas Eastern",
    "得克萨斯州东区": "United States District Court, Texas Eastern",
    "东德州地方法院": "United States District Court, Texas Eastern",
    "德克萨斯州东区地方法院": "United States District Court, Texas Eastern",
    "得克萨斯州北区法院": "United States District Court, Texas Northern",
    "德克萨斯州北区地方法院": "United States District Court, Texas Northern",
    "得克萨斯州南区法院": "United States District Court, Texas Southern",
    "德克萨斯州南区地方法院": "United States District Court, Texas Southern",
    # California
    "加利福尼亚州北区法院": "United States District Court, California Northern",
    "加州北区地方法院": "United States District Court, California Northern",
    "加利福尼亚州中区法院": "United States District Court, California Central",
    "加州中央地方法院": "United States District Court, California Central",
    "加利福尼亚州南区法院": "United States District Court, California Southern",
    # Georgia
    "佐治亚州北区法院": "United States District Court, Georgia Northern",
    "乔治亚州北区": "United States District Court, Georgia Northern",
    # Indiana
    "印第安纳州北区法院": "United States District Court, Indiana Northern",
    "印第安纳州北部地方法院": "United States District Court, Indiana Northern",
    # Virginia
    "弗吉尼亚州东区法院": "United States District Court, Virginia Eastern",
    "弗吉尼亚州东区地方法院": "United States District Court, Virginia Eastern",
    # Michigan
    "密歇根州东区法院": "United States District Court, Michigan Eastern",
    # Missouri
    "密苏里州东区法院": "United States District Court, Missouri Eastern",
    "密苏里州西区法院": "United States District Court, Missouri Western",
    # Oregon
    "俄勒冈州地区法院法院": "United States District Court, Oregon",
    "俄勒冈州联邦地方法院": "United States District Court, Oregon",
    # Tennessee
    "田纳西州中区法院": "United States District Court, Tennessee Middle",
    "田纳西州中区地方法院": "United States District Court, Tennessee Middle",
    # New Jersey
    "新泽西州地区法院法院": "United States District Court, New Jersey",
    "新泽西州地区法院": "United States District Court, New Jersey",
    "新泽西地方法院": "United States District Court, New Jersey",
    # Washington
    "华盛顿州西区法院": "United States District Court, Washington Western",
    "华盛顿西区联邦地方法院": "United States District Court, Washington Western",
    # Kansas
    "堪萨斯州地区法院法院": "United States District Court, Kansas",
    "堪萨斯州地方法院": "United States District Court, Kansas",
    # Rhode Island
    "罗得岛州地区法院法院": "United States District Court, Rhode Island",
    "罗德岛地方法院": "United States District Court, Rhode Island",
    # Massachusetts
    "马萨诸塞州地区法院法院": "United States District Court, Massachusetts",
    "马萨诸塞州联邦地方法院": "United States District Court, Massachusetts",
    # Minnesota
    "明尼苏达州地区法院法院": "United States District Court, Minnesota",
    "明尼苏达州地方法院": "United States District Court, Minnesota",
    # Colorado
    "科罗拉多地方法院": "United States District Court, Colorado",
    "科罗拉多州地区法院法院": "United States District Court, Colorado",
    # North Carolina
    "北卡罗来纳州东区地方法院": "United States District Court, North Carolina Eastern",
    "北卡罗莱纳州中部地区法院": "United States District Court, North Carolina Middle",
    # D.C.
    "哥伦比亚特区地方法院": "United States District Court, District of Columbia",
    # Wisconsin
    "威斯康星州东区法院": "United States District Court, Wisconsin Eastern",
    # Hawaii
    "夏威夷州地区法院法院": "United States District Court, Hawaii",
    # Nevada
    "内华达州地区法院法院": "United States District Court, Nevada",
    # Alabama
    "阿拉巴马州北区法院": "United States District Court, Alabama Northern",
    # Arizona
    "亚利桑那州地区法院法院": "United States District Court, Arizona",
}

# Also map short courtId codes to English
COURT_ID_MAP = {
    "ilnd": "United States District Court, Illinois Northern",
    "flsd": "United States District Court, Florida Southern",
    "nysd": "United States District Court, New York Southern",
    "nyed": "United States District Court, New York Eastern",
    "pawd": "United States District Court, Pennsylvania Western",
    "paed": "United States District Court, Pennsylvania Eastern",
    "txwd": "United States District Court, Texas Western",
    "txed": "United States District Court, Texas Eastern",
    "txsd": "United States District Court, Texas Southern",
    "txnd": "United States District Court, Texas Northern",
    "cacd": "United States District Court, California Central",
    "cand": "United States District Court, California Northern",
    "casd": "United States District Court, California Southern",
    "gand": "United States District Court, Georgia Northern",
    "innd": "United States District Court, Indiana Northern",
    "vaed": "United States District Court, Virginia Eastern",
    "mied": "United States District Court, Michigan Eastern",
    "moed": "United States District Court, Missouri Eastern",
    "ord": "United States District Court, Oregon",
    "tnmd": "United States District Court, Tennessee Middle",
    "njd": "United States District Court, New Jersey",
    "wawd": "United States District Court, Washington Western",
    "ksd": "United States District Court, Kansas",
    "rid": "United States District Court, Rhode Island",
    "mad": "United States District Court, Massachusetts",
    "mnd": "United States District Court, Minnesota",
    "cod": "United States District Court, Colorado",
    "nced": "United States District Court, North Carolina Eastern",
    "ncmd": "United States District Court, North Carolina Middle",
    "dcd": "United States District Court, District of Columbia",
    "wied": "United States District Court, Wisconsin Eastern",
    "hid": "United States District Court, Hawaii",
    "nvd": "United States District Court, Nevada",
    "alnd": "United States District Court, Alabama Northern",
    "azd": "United States District Court, Arizona",
    "ilsd": "United States District Court, Illinois Southern",
    "flmd": "United States District Court, Florida Middle",
    "nynd": "United States District Court, New York Northern",
    "nywd": "United States District Court, New York Western",
    "mowd": "United States District Court, Missouri Western",
}


def normalize_court(court: str | None) -> str | None:
    """Normalize court name to standard English."""
    if not court:
        return court
    court = court.strip()
    # Already English and looks correct
    if court.startswith("United States District Court"):
        return court
    # Try Chinese mapping
    if court in COURT_EN_MAP:
        return COURT_EN_MAP[court]
    # Try courtId mapping (short codes like "ilnd")
    if court.lower() in COURT_ID_MAP:
        return COURT_ID_MAP[court.lower()]
    # Return as-is if no mapping found
    return court


def _is_empty(val) -> bool:
    return val is None or (isinstance(val, str) and val.strip() == "")


def _fill_only(existing, incoming):
    """Return incoming only if existing is empty."""
    if _is_empty(existing):
        return incoming
    return existing


def merge_record(conn: sqlite3.Connection, row: dict, source_name: str):
    """Merge a single record into the target DB. Only fills empty fields.

    Uses the composite key (case_number, court_code) so cases that share a
    case_number across different federal districts stay separate.
    """
    from cleaning_engine import court_to_code

    case_number = row.get("case_number", "")
    if not case_number:
        return

    # Normalize court before merge
    incoming_court = normalize_court(row.get("court"))
    incoming_court_code = court_to_code(incoming_court) or court_to_code(row.get("court"))
    # Prefer court_code from source row if it already has one (after re-scrape)
    if "court_code" in row and row.get("court_code"):
        incoming_court_code = row["court_code"]

    # Match strategy: exact composite, then placeholder upgrade, then fallback
    existing = conn.execute(
        "SELECT * FROM tro_cases WHERE case_number=? AND court_code=?",
        (case_number, incoming_court_code),
    ).fetchone()

    if not existing and incoming_court_code:
        placeholder = conn.execute(
            "SELECT * FROM tro_cases WHERE case_number=? AND court_code=''",
            (case_number,),
        ).fetchone()
        if placeholder:
            existing = placeholder
            conn.execute(
                "UPDATE tro_cases SET court_code=? WHERE id=?",
                (incoming_court_code, placeholder["id"]),
            )

    if not existing and not incoming_court_code:
        existing = conn.execute(
            "SELECT * FROM tro_cases WHERE case_number=? "
            "ORDER BY CASE WHEN court_code='' THEN 1 ELSE 0 END LIMIT 1",
            (case_number,),
        ).fetchone()

    if existing is None:
        # First insert — use all incoming data
        extra = {}
        try:
            raw_extra = row.get("extra", "{}")
            extra = json.loads(raw_extra) if isinstance(raw_extra, str) else (raw_extra or {})
        except (json.JSONDecodeError, TypeError):
            pass
        extra["sources"] = [source_name]

        conn.execute(
            """INSERT INTO tro_cases (
                source, case_number, court_code, title, url, filing_date,
                court, plaintiff, brand, law_firm, state,
                case_type, plaintiff_cn, brand_title,
                law_firm_abbr, lawyer, description,
                judge, cause, date_hit,
                trademarks, product_categories, summary, extra,
                created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                source_name,
                case_number,
                incoming_court_code,
                row.get("title") or case_number,
                row.get("url") or "",
                row.get("filing_date"),
                incoming_court,
                row.get("plaintiff"),
                row.get("brand"),
                row.get("law_firm"),
                row.get("state"),
                row.get("case_type"),
                row.get("plaintiff_cn"),
                row.get("brand_title"),
                row.get("law_firm_abbr"),
                row.get("lawyer"),
                row.get("description"),
                row.get("judge"),
                row.get("cause"),
                row.get("date_hit"),
                row.get("trademarks") or "[]",
                row.get("product_categories") or "[]",
                row.get("summary"),
                json.dumps(extra, ensure_ascii=False),
                row.get("created_at"),  # preserve original scrape time
            ),
        )
    else:
        # Update: only fill empty fields, never overwrite
        ex = dict(existing)

        # Parse existing extra to update sources list
        try:
            extra = json.loads(ex.get("extra") or "{}")
        except (json.JSONDecodeError, TypeError):
            extra = {}
        sources = extra.get("sources", [])
        if not isinstance(sources, list):
            sources = [sources] if sources else []
        if source_name not in sources:
            sources.append(source_name)
        extra["sources"] = sources

        # Keep the earliest created_at across all sources
        existing_created = ex.get("created_at") or ""
        incoming_created = row.get("created_at") or ""
        if incoming_created and (not existing_created or incoming_created < existing_created):
            merged_created = incoming_created
        else:
            merged_created = existing_created

        conn.execute(
            """UPDATE tro_cases SET
                title = ?,
                filing_date = ?,
                court = ?,
                plaintiff = ?,
                brand = ?,
                law_firm = ?,
                state = ?,
                case_type = ?,
                plaintiff_cn = ?,
                brand_title = ?,
                law_firm_abbr = ?,
                lawyer = ?,
                description = ?,
                judge = ?,
                cause = ?,
                date_hit = ?,
                summary = ?,
                extra = ?,
                created_at = ?
            WHERE id = ?""",
            (
                _fill_only(ex.get("title"), row.get("title")),
                _fill_only(ex.get("filing_date"), row.get("filing_date")),
                _fill_only(ex.get("court"), incoming_court),
                _fill_only(ex.get("plaintiff"), row.get("plaintiff")),
                _fill_only(ex.get("brand"), row.get("brand")),
                _fill_only(ex.get("law_firm"), row.get("law_firm")),
                _fill_only(ex.get("state"), row.get("state")),
                _fill_only(ex.get("case_type"), row.get("case_type")),
                _fill_only(ex.get("plaintiff_cn"), row.get("plaintiff_cn")),
                _fill_only(ex.get("brand_title"), row.get("brand_title")),
                _fill_only(ex.get("law_firm_abbr"), row.get("law_firm_abbr")),
                _fill_only(ex.get("lawyer"), row.get("lawyer")),
                _fill_only(ex.get("description"), row.get("description")),
                _fill_only(ex.get("judge"), row.get("judge")),
                _fill_only(ex.get("cause"), row.get("cause")),
                _fill_only(ex.get("date_hit"), row.get("date_hit")),
                _fill_only(ex.get("summary"), row.get("summary")),
                json.dumps(extra, ensure_ascii=False),
                merged_created,
                ex["id"],
            ),
        )


def read_source(db_path: str, where_clause: str | None = None) -> list[dict]:
    """Read all records from a source DB."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    query = "SELECT * FROM tro_cases"
    if where_clause:
        query += f" WHERE {where_clause}"
    rows = [dict(r) for r in conn.execute(query).fetchall()]
    conn.close()
    return rows


def main():
    output = Path(OUTPUT_DB)

    # Snapshot previous case_numbers before rebuilding
    prev_case_numbers = set()
    if output.exists():
        try:
            prev_conn = sqlite3.connect(str(output))
            prev_case_numbers = {
                r[0] for r in prev_conn.execute("SELECT case_number FROM tro_cases").fetchall()
            }
            prev_conn.close()
            LOG.info("Previous merged DB: %d cases", len(prev_case_numbers))
        except Exception:
            pass

    output.unlink(missing_ok=True)

    # Initialize target DB
    init_db(output)
    conn = sqlite3.connect(str(output))
    conn.row_factory = sqlite3.Row

    total_input = 0
    for source_name, db_path, where_clause in MERGE_ORDER:
        if not Path(db_path).exists():
            LOG.warning("Skipping %s: %s not found", source_name, db_path)
            continue

        rows = read_source(db_path, where_clause)
        LOG.info("Merging %s: %d records from %s", source_name, len(rows), db_path)
        total_input += len(rows)

        for row in rows:
            merge_record(conn, row, source_name)

        conn.commit()

        count = conn.execute("SELECT COUNT(*) FROM tro_cases").fetchone()[0]
        LOG.info("  → merged DB now has %d unique cases", count)

    # Final stats
    final_count = conn.execute("SELECT COUNT(*) FROM tro_cases").fetchone()[0]
    LOG.info("")
    LOG.info("=" * 60)
    LOG.info("MERGE COMPLETE")
    LOG.info("  Input:  %d records from %d sources", total_input, len(MERGE_ORDER))
    LOG.info("  Output: %d unique cases in %s", final_count, OUTPUT_DB)
    LOG.info("=" * 60)

    # Field completeness report
    fields = [
        "filing_date", "title", "court", "plaintiff", "brand",
        "law_firm", "law_firm_abbr", "case_type", "state",
        "plaintiff_cn", "cause", "lawyer", "judge", "date_hit",
        "description", "summary",
    ]
    LOG.info("")
    LOG.info("Field completeness:")
    for f in fields:
        n = conn.execute(
            f"SELECT COUNT(*) FROM tro_cases WHERE {f} IS NOT NULL AND {f} != ''"
        ).fetchone()[0]
        pct = n * 100 // final_count if final_count else 0
        LOG.info("  %-16s %5d / %d (%d%%)", f, n, final_count, pct)

    # Sources distribution
    LOG.info("")
    LOG.info("Sources distribution:")
    all_extras = conn.execute("SELECT extra FROM tro_cases").fetchall()
    dist = {}
    for row in all_extras:
        try:
            extra = json.loads(row[0] or "{}")
            sources = extra.get("sources", [])
            n = len(sources) if isinstance(sources, list) else 1
        except (json.JSONDecodeError, TypeError):
            n = 1
        dist[n] = dist.get(n, 0) + 1
    for n_sources in sorted(dist.keys()):
        LOG.info("  %d source(s): %d cases", n_sources, dist[n_sources])

    # Identify new cases
    all_case_numbers = {
        r[0] for r in conn.execute("SELECT case_number FROM tro_cases").fetchall()
    }
    new_case_numbers = all_case_numbers - prev_case_numbers
    if new_case_numbers:
        LOG.info("")
        LOG.info("New cases this run: %d", len(new_case_numbers))

    conn.close()

    # Export with date prefix into the local backup directory
    LOG.info("")
    LOG.info("Exporting to Excel...")
    from datetime import date
    from export_excel import export_to_excel

    backup_dir = Path("本地数据备份")
    backup_dir.mkdir(exist_ok=True)
    output_xlsx = backup_dir / f"{date.today().isoformat()}_merged_export.xlsx"
    export_to_excel(db_path=OUTPUT_DB, output_path=str(output_xlsx),
                    highlight_case_numbers=new_case_numbers)

    # Sync to Feishu sheet
    LOG.info("")
    LOG.info("Syncing to Feishu sheet...")
    try:
        from lark_sync import sync_to_feishu
        result = sync_to_feishu(
            db_path=OUTPUT_DB,
            highlight_case_numbers=new_case_numbers,
        )
        LOG.info("✔ Feishu sync: %d rows, %d new (highlighted), %d batches",
                 result["rows"], result["new_highlighted"], result["batches"])
    except Exception as e:
        LOG.error("Feishu sync failed: %s", e)
        LOG.error("Local Excel export still succeeded: %s", output_xlsx)


if __name__ == "__main__":
    main()
