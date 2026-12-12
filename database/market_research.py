"""Paged market research stored alongside portfolio data in SQLite."""

import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from urllib.parse import urlsplit

from database.market_seed import CHECKED, COMPETITORS, SOURCES


PAGE_SIZE = 10
COMPARISON_SIZE = 5
EXCERPT_SIZE = 650

FIELDS = {
    "sources": ("title", "url", "source_date", "excerpt"),
    "notes": ("title", "body", "observed_on", "status", "source_id"),
    "competitors": (
        "title", "audience", "price", "features", "gap", "reviewed_on", "price_status", "source_id", "pricing_id",
    ),
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS market_sources (
    id INTEGER PRIMARY KEY, title TEXT NOT NULL, url TEXT NOT NULL,
    source_date TEXT NOT NULL, excerpt TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS market_notes (
    id INTEGER PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL,
    observed_on TEXT NOT NULL, status TEXT NOT NULL, source_id INTEGER REFERENCES market_sources(id)
);
CREATE TABLE IF NOT EXISTS market_competitors (
    id INTEGER PRIMARY KEY, title TEXT NOT NULL, audience TEXT NOT NULL, price TEXT NOT NULL,
    features TEXT NOT NULL, gap TEXT NOT NULL, reviewed_on TEXT NOT NULL, price_status TEXT NOT NULL,
    source_id INTEGER REFERENCES market_sources(id), pricing_id INTEGER REFERENCES market_sources(id)
);
CREATE TABLE IF NOT EXISTS market_briefs (
    id INTEGER PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL,
    model TEXT NOT NULL, result TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS market_seed (id INTEGER PRIMARY KEY CHECK (id = 1));
"""

STOP_WORDS = set(
    "about after also and any are as at be by can could did do does for from had has have how in into is it its "
    "of on or our research saved should some than that the their them there these this to up use using was were "
    "what when where which who why will with would you your".split()
)
WORDS = re.compile(r"[^\W_]{2,}")


def valid_source_url(url):
    try:
        parsed = urlsplit(url)
        return (
            parsed.scheme in {"http", "https"}
            and bool(parsed.hostname)
            and not (parsed.username or parsed.password)
            and not any(char.isspace() or ord(char) < 32 for char in url)
        )
    except ValueError:
        return False


class MarketResearch:
    def __init__(self, db_path):
        self.db_path = db_path
        with closing(self._connect()) as db, db:
            db.executescript(SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            if db.execute("INSERT OR IGNORE INTO market_seed VALUES (1)").rowcount:
                self._seed(db)

    def _connect(self):
        db = sqlite3.connect(self.db_path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA cache_size = -1024")
        db.execute("PRAGMA temp_store = FILE")
        return db

    @staticmethod
    def _seed(db):
        source_ids = {}
        for key, values in SOURCES.items():
            source_ids[key] = db.execute(
                "INSERT INTO market_sources (title, url, source_date, excerpt) VALUES (?, ?, ?, ?)", values,
            ).lastrowid
        db.execute(
            "INSERT INTO market_notes (title, body, observed_on, status, source_id) VALUES (?, ?, ?, ?, ?)",
            ("NSE registered investor base", SOURCES["nse"][3], "2026-10-31", "Sourced", source_ids["nse"]),
        )
        for title, audience, price, features, gap, source, pricing in COMPETITORS:
            db.execute(
                """INSERT INTO market_competitors
                (title, audience, price, features, gap, reviewed_on, price_status, source_id, pricing_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (title, audience, price, features, gap, CHECKED, "Published", source_ids[source], source_ids[pricing]),
            )

    def page(self, kind, number, size=PAGE_SIZE):
        if kind not in (*FIELDS, "briefs"):
            raise ValueError("Unknown research collection.")
        size = min(PAGE_SIZE, max(1, size))
        columns = "id, title, created_at, model" if kind == "briefs" else "*"
        with closing(self._connect()) as db:
            total = db.execute(f"SELECT COUNT(*) FROM market_{kind}").fetchone()[0]
            last_page = max(1, (total + size - 1) // size)
            number = min(last_page, max(1, number))
            rows = db.execute(
                f"SELECT {columns} FROM market_{kind} ORDER BY id DESC LIMIT ? OFFSET ?",
                (size, (number - 1) * size),
            ).fetchall()
        return rows, last_page

    def get(self, kind, record_id):
        if kind not in (*FIELDS, "briefs"):
            raise ValueError("Unknown research collection.")
        with closing(self._connect()) as db:
            return db.execute(f"SELECT * FROM market_{kind} WHERE id = ?", (record_id,)).fetchone()

    def source_facts(self, records):
        ids = {record[field] for record in records for field in ("source_id", "pricing_id") if record[field]}
        if not ids:
            return {}
        placeholders = ", ".join("?" for _ in ids)
        with closing(self._connect()) as db:
            rows = db.execute(f"SELECT id, title, url, source_date FROM market_sources WHERE id IN ({placeholders})", tuple(ids))
            return {row["id"]: row for row in rows}

    def save(self, kind, values, record_id=None):
        fields = FIELDS[kind]
        data = tuple(values[field] for field in fields)
        if kind == "sources" and not valid_source_url(values["url"]):
            raise ValueError("Enter a valid HTTP or HTTPS source link.")
        with closing(self._connect()) as db, db:
            if record_id is None:
                placeholders = ", ".join("?" for _ in fields)
                return db.execute(
                    f"INSERT INTO market_{kind} ({', '.join(fields)}) VALUES ({placeholders})", data,
                ).lastrowid
            assignments = ", ".join(f"{field} = ?" for field in fields)
            db.execute(f"UPDATE market_{kind} SET {assignments} WHERE id = ?", (*data, record_id))
            return record_id

    def save_brief(self, title, model, result):
        created_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        with closing(self._connect()) as db, db:
            return db.execute(
                "INSERT INTO market_briefs (title, created_at, model, result) VALUES (?, ?, ?, ?)",
                (title, created_at, model, json.dumps(result, ensure_ascii=False)),
            ).lastrowid

    def evidence(self, query=""):
        """Return a small set of excerpts, ranked in SQLite when a focus is given."""
        terms = set(list(dict.fromkeys(term for term in WORDS.findall(query.lower()) if term not in STOP_WORDS))[:8])
        if query and not terms:
            return []

        queries = (
            ("N", 6, """SELECT n.id, n.title, n.body AS excerpt, n.observed_on AS observed,
                   n.status, s.title AS source_title, s.url, s.source_date,
                   NULL AS pricing_title, NULL AS pricing_url, NULL AS pricing_date
                   FROM market_notes n LEFT JOIN market_sources s ON s.id = n.source_id"""),
            ("C", 4, """SELECT c.id, c.title, c.audience || '. Price (' || c.price_status || '): ' || c.price
                   || '. Features: ' || c.features || '. Gap hypothesis: ' || c.gap AS excerpt,
                   c.reviewed_on AS observed, 'Comparison; gap is a hypothesis' AS status,
                   s.title AS source_title, s.url, s.source_date,
                   p.title AS pricing_title, p.url AS pricing_url, p.source_date AS pricing_date
                   FROM market_competitors c LEFT JOIN market_sources s ON s.id = c.source_id
                   LEFT JOIN market_sources p ON p.id = c.pricing_id AND c.pricing_id IS NOT c.source_id"""),
            ("S", 2, """SELECT s.id, s.title, s.excerpt, s.source_date AS observed, 'Source excerpt' AS status,
                   s.title AS source_title, s.url, s.source_date,
                   NULL AS pricing_title, NULL AS pricing_url, NULL AS pricing_date
                   FROM market_sources s WHERE s.excerpt != ''"""),
        )
        evidence = []
        with closing(self._connect()) as db:
            if terms:
                db.create_function(
                    "term_matches", 1, lambda value: len(terms.intersection(WORDS.findall(value.lower()))),
                    deterministic=True,
                )
            score = "term_matches(title || ' ' || excerpt)" if terms else "1"
            for prefix, limit, source in queries:
                rows = db.execute(
                    f"""SELECT id, title, substr(excerpt, 1, ?) AS excerpt, observed, status,
                    source_title, url, source_date, pricing_title, pricing_url, pricing_date, score
                    FROM (SELECT *, {score} AS score FROM ({source}))
                    WHERE score > 0 ORDER BY score DESC, id DESC LIMIT ?""",
                    (EXCERPT_SIZE, limit),
                )
                for row in rows:
                    item = dict(row)
                    item["ref"] = f"{prefix}{item.pop('id')}"
                    evidence.append(item)

        if terms:
            evidence.sort(key=lambda item: item["score"], reverse=True)
        return evidence
