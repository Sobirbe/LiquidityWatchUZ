import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS source (
 id TEXT PRIMARY KEY, url TEXT NOT NULL, unit TEXT, definition TEXT
);
CREATE TABLE IF NOT EXISTS raw_file (
 id INTEGER PRIMARY KEY, source_id TEXT NOT NULL REFERENCES source(id),
 sha256 TEXT NOT NULL, fetched_at TEXT NOT NULL, path TEXT NOT NULL,
 UNIQUE(source_id, sha256)
);
CREATE TABLE IF NOT EXISTS observation (
 id INTEGER PRIMARY KEY, source_id TEXT NOT NULL REFERENCES source(id),
 period TEXT NOT NULL, series TEXT NOT NULL, value TEXT NOT NULL,
 raw_id INTEGER NOT NULL REFERENCES raw_file(id),
 UNIQUE(source_id, period, series, raw_id)
);
CREATE TABLE IF NOT EXISTS qa_result (
 id INTEGER PRIMARY KEY, raw_id INTEGER REFERENCES raw_file(id),
 severity TEXT NOT NULL, detail TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS observation_revision (
 id INTEGER PRIMARY KEY,
 period TEXT NOT NULL, indicator TEXT NOT NULL,
 source_id TEXT NOT NULL REFERENCES source(id),
 raw_id INTEGER NOT NULL REFERENCES raw_file(id),
 original_value TEXT, revised_value TEXT NOT NULL,
 publication_date TEXT, reporting_end TEXT NOT NULL,
 retrieved_at TEXT NOT NULL, source_url TEXT NOT NULL,
 source_sha256 TEXT NOT NULL, revision_reason TEXT,
 validation_status TEXT NOT NULL,
 UNIQUE(source_id, source_sha256, period, indicator)
);
CREATE TABLE IF NOT EXISTS historical_current (
 period TEXT NOT NULL, indicator TEXT NOT NULL,
 value TEXT NOT NULL,
 source_id TEXT NOT NULL REFERENCES source(id),
 raw_id INTEGER NOT NULL REFERENCES raw_file(id),
 reporting_end TEXT NOT NULL,
 version_id INTEGER NOT NULL REFERENCES observation_revision(id),
 validation_status TEXT NOT NULL, updated_at TEXT NOT NULL,
 PRIMARY KEY(period, indicator)
);
CREATE TABLE IF NOT EXISTS quarterly_review_publication (
 id INTEGER PRIMARY KEY, quarter TEXT NOT NULL, title TEXT NOT NULL,
 source_id TEXT NOT NULL REFERENCES source(id),
 raw_id INTEGER NOT NULL REFERENCES raw_file(id),
 url TEXT NOT NULL, sha256 TEXT NOT NULL, retrieved_at TEXT NOT NULL,
 page_count INTEGER NOT NULL, status TEXT NOT NULL,
 UNIQUE(quarter, sha256)
);
CREATE TABLE IF NOT EXISTS quarterly_review_observation (
 id INTEGER PRIMARY KEY,
 publication_id INTEGER NOT NULL REFERENCES quarterly_review_publication(id),
 quarter TEXT NOT NULL, indicator TEXT NOT NULL, value TEXT NOT NULL,
 unit TEXT NOT NULL, measure_type TEXT NOT NULL, page INTEGER NOT NULL,
 evidence TEXT NOT NULL, validation_status TEXT NOT NULL,
 UNIQUE(publication_id, indicator, measure_type)
);
CREATE TABLE IF NOT EXISTS quarterly_review_current (
 quarter TEXT NOT NULL, indicator TEXT NOT NULL, measure_type TEXT NOT NULL,
 value TEXT NOT NULL, unit TEXT NOT NULL, page INTEGER NOT NULL,
 source_url TEXT NOT NULL, sha256 TEXT NOT NULL,
 publication_id INTEGER NOT NULL REFERENCES quarterly_review_publication(id),
 updated_at TEXT NOT NULL,
 PRIMARY KEY(quarter, indicator, measure_type)
);
"""
def connect(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript(SCHEMA)
    return db
