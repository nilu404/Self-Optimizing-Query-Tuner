"""Shared settings and helpers used by every tuner script.
Set your MySQL password HERE, once. All other scripts import it."""
import re
import statistics
import time

import mysql.connector

PASSWORD = "root"
HOST = "localhost"
USER = "root"
SHOP_DB = "shop_db"       # the database being tuned
TUNER_DB = "tuner_db"     # the tuner's own memory

# Defaults used until you change them on the dashboard's Settings page.
DEFAULTS = {
    "slow_ms": 50.0,                 # a query averaging above this is "slow"
    "min_improvement_pct": 30.0,     # keep an index only if the query is this much faster
    "min_gain_ms": 5.0,              # ...and at least this many ms are saved
    "max_insert_overhead_pct": 60.0, # ...and inserts do not get slower than this
    "mode": "auto",                  # "auto" = tune by itself, "approval" = ask first
}

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS tuner_db.settings (
         name  VARCHAR(40) PRIMARY KEY,
         `value` VARCHAR(40) NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS tuner_db.rewrite_suggestion (
         rw_id       INT PRIMARY KEY AUTO_INCREMENT,
         query_id    INT NOT NULL,
         issue       VARCHAR(40) NOT NULL,
         severity    VARCHAR(10),
         advice      TEXT,
         example_sql TEXT,
         status      VARCHAR(12) DEFAULT 'open',
         created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
         UNIQUE KEY uq_rw (query_id, issue))""",
    """CREATE TABLE IF NOT EXISTS tuner_db.cleanup_suggestion (
         cs_id      INT PRIMARY KEY AUTO_INCREMENT,
         table_name VARCHAR(64) NOT NULL,
         index_name VARCHAR(64) NOT NULL,
         reason     VARCHAR(12) NOT NULL,
         detail     TEXT,
         size_kb    DECIMAL(12,1) NULL,
         drop_sql   TEXT,
         status     VARCHAR(12) DEFAULT 'open',
         created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
         UNIQUE KEY uq_cs (table_name, index_name, reason))""",
    """CREATE TABLE IF NOT EXISTS tuner_db.history (
         snap_id      INT PRIMARY KEY AUTO_INCREMENT,
         taken_at     DATETIME DEFAULT CURRENT_TIMESTAMP,
         label        VARCHAR(10),
         avg_ms       DECIMAL(10,2),
         max_ms       DECIMAL(10,2),
         queries      INT,
         live_indexes INT,
         index_kb     DECIMAL(12,1))""",
]

# Columns added to the existing tuning_action table (index cost measurements)
NEW_COLUMNS = [
    ("index_size_kb", "DECIMAL(12,1) NULL"),
    ("insert_overhead_pct", "DECIMAL(8,1) NULL"),
    ("extra_ms_per_10k", "DECIMAL(10,2) NULL"),
]

_schema_ready = False


def ensure_schema(cur):
    """Create the new tables and columns if they are missing (safe to repeat)."""
    for ddl in SCHEMA:
        cur.execute(ddl)
    for col, ddl in NEW_COLUMNS:
        cur.execute(
            "SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=%s "
            "AND TABLE_NAME='tuning_action' AND COLUMN_NAME=%s", (TUNER_DB, col))
        if not cur.fetchall():
            cur.execute(f"ALTER TABLE tuner_db.tuning_action ADD COLUMN {col} {ddl}")


def connect(database=None):
    """Open a connection (autocommit on) and make sure the schema is up to date."""
    global _schema_ready
    conn = mysql.connector.connect(host=HOST, user=USER, password=PASSWORD,
                                   database=database)
    conn.autocommit = True
    if not _schema_ready:
        cur = conn.cursor()
        ensure_schema(cur)
        cur.close()
        _schema_ready = True
    return conn


def get_settings(conn):
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT name, `value` FROM tuner_db.settings")
    stored = {r["name"]: r["value"] for r in cur.fetchall()}
    cur.close()
    out = dict(DEFAULTS)
    for key in DEFAULTS:
        if key in stored:
            out[key] = stored[key] if key == "mode" else float(stored[key])
    if out["mode"] not in ("auto", "approval"):
        out["mode"] = "auto"
    return out


def measure(cur, sql, runs=3):
    """Median execution time in ms (after one warm-up run that is not counted)."""
    cur.execute(sql)
    cur.fetchall()
    times = []
    for _ in range(runs):
        start = time.perf_counter()
        cur.execute(sql)
        cur.fetchall()
        times.append((time.perf_counter() - start) * 1000)
    return statistics.median(times)


def index_sizes(conn):
    """Disk size in KB of every index in shop_db, as {(table, index): kb}."""
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT TABLE_NAME FROM information_schema.TABLES "
                "WHERE TABLE_SCHEMA=%s AND TABLE_TYPE='BASE TABLE'", (SHOP_DB,))
    for t in [r["TABLE_NAME"] for r in cur.fetchall()]:
        cur.execute(f"ANALYZE TABLE `{SHOP_DB}`.`{t}`")   # refresh the statistics
        cur.fetchall()
    cur.execute(
        "SELECT table_name AS t, index_name AS i, "
        "stat_value * @@innodb_page_size / 1024 AS kb "
        "FROM mysql.innodb_index_stats "
        "WHERE database_name=%s AND stat_name='size'", (SHOP_DB,))
    out = {(r["t"], r["i"]): float(r["kb"]) for r in cur.fetchall()}
    cur.close()
    return out


def insert_overhead(conn, table, columns, rows=20000, runs=3):
    """How much slower inserts get when this index exists.

    Copies up to `rows` rows into a scratch table twice: once with no secondary
    indexes, once with the candidate index. Returns (percent slower, extra ms per
    10,000 rows)."""
    if not re.fullmatch(r"[\w, ]+", columns) or not re.fullmatch(r"\w+", table):
        raise ValueError("unsafe table or column name")
    cur = conn.cursor(dictionary=True)
    probe = f"`{TUNER_DB}`.`_probe`"
    try:
        cur.execute(f"DROP TABLE IF EXISTS {probe}")
        cur.execute(f"CREATE TABLE {probe} LIKE `{SHOP_DB}`.`{table}`")
        cur.execute("SELECT DISTINCT INDEX_NAME FROM information_schema.STATISTICS "
                    "WHERE TABLE_SCHEMA=%s AND TABLE_NAME='_probe' "
                    "AND INDEX_NAME <> 'PRIMARY'", (TUNER_DB,))
        for r in cur.fetchall():
            cur.execute(f"DROP INDEX `{r['INDEX_NAME']}` ON {probe}")

        def timed():
            cur.execute(f"TRUNCATE TABLE {probe}")
            start = time.perf_counter()
            cur.execute(f"INSERT INTO {probe} SELECT * FROM `{SHOP_DB}`.`{table}` "
                        f"LIMIT {int(rows)}")
            ms = (time.perf_counter() - start) * 1000
            return ms, cur.rowcount

        base_runs = [timed() for _ in range(runs)]
        inserted = base_runs[-1][1] or rows
        base = statistics.median(ms for ms, _ in base_runs)
        cur.execute(f"ALTER TABLE {probe} ADD INDEX probe_idx ({columns})")
        with_runs = [timed() for _ in range(runs)]
        with_idx = statistics.median(ms for ms, _ in with_runs)
        pct = (with_idx - base) / base * 100 if base > 0 else 0.0
        per_10k = (with_idx - base) / inserted * 10000
        return pct, per_10k
    finally:
        cur.execute(f"DROP TABLE IF EXISTS {probe}")
        cur.close()
