"""Find indexes that are unused or redundant, and offer to drop them."""
from common import connect, index_sizes, SHOP_DB

conn = connect()
cur = conn.cursor(dictionary=True)

cur.execute("""
    SELECT TABLE_NAME, INDEX_NAME, NON_UNIQUE, SEQ_IN_INDEX, COLUMN_NAME
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = %s
    ORDER BY TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX
""", (SHOP_DB,))
indexes = {}                       # (table, index) -> {"cols": [...], "unique": bool}
for r in cur.fetchall():
    ix = indexes.setdefault((r["TABLE_NAME"], r["INDEX_NAME"]),
                            {"cols": [], "unique": r["NON_UNIQUE"] == 0})
    ix["cols"].append((r["COLUMN_NAME"] or "").lower())

findings = {}                      # (table, index, reason) -> detail

# Redundant: another index already starts with the same columns
for (t, name), ix in indexes.items():
    if name == "PRIMARY" or ix["unique"]:
        continue
    n = len(ix["cols"])
    for (t2, name2), ix2 in indexes.items():
        if t2 != t or name2 == name or ix2["cols"][:n] != ix["cols"]:
            continue
        longer = len(ix2["cols"]) > n
        duplicate = len(ix2["cols"]) == n and (name2 == "PRIMARY" or ix2["unique"] or name2 < name)
        if longer or duplicate:
            findings[(t, name, "redundant")] = (
                f"{name} ({', '.join(ix['cols'])}) is already covered by "
                f"{name2} ({', '.join(ix2['cols'])}), so it only adds write cost.")
            break

# Unused: MySQL has not used the index since the server (or its statistics) started
cur.execute("""
    SELECT OBJECT_NAME AS t, INDEX_NAME AS i, COUNT_STAR AS c
    FROM performance_schema.table_io_waits_summary_by_index_usage
    WHERE OBJECT_SCHEMA = %s AND INDEX_NAME IS NOT NULL AND INDEX_NAME <> 'PRIMARY'
""", (SHOP_DB,))
for r in cur.fetchall():
    ix = indexes.get((r["t"], r["i"]))
    if ix and not ix["unique"] and r["c"] == 0:
        findings[(r["t"], r["i"], "unused")] = (
            f"{r['i']} has not been used by any query since MySQL started counting.")

sizes = index_sizes(conn)
for (t, name, reason), detail in findings.items():
    cur.execute("""
        INSERT INTO tuner_db.cleanup_suggestion
            (table_name, index_name, reason, detail, size_kb, drop_sql)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE detail = VALUES(detail), size_kb = VALUES(size_kb),
            status = IF(status IN ('dropped', 'gone'), 'open', status)
    """, (t, name, reason, detail, sizes.get((t, name)),
          f"DROP INDEX {name} ON {SHOP_DB}.{t}"))
    print(f"{reason.upper()}: {detail}")

# Suggestions whose index no longer exists are closed automatically
cur.execute("SELECT cs_id, table_name, index_name FROM tuner_db.cleanup_suggestion "
            "WHERE status = 'open'")
for r in cur.fetchall():
    if (r["table_name"], r["index_name"]) not in indexes:
        cur.execute("UPDATE tuner_db.cleanup_suggestion SET status='gone' WHERE cs_id=%s",
                    (r["cs_id"],))

print(f"\nFound {len(findings)} index(es) worth cleaning up.")
cur.close()
conn.close()
