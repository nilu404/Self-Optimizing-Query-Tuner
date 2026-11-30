"""Steps 4 and 5: test each suggested index, measure its cost, keep or drop it."""
import re
from mysql.connector import Error
from common import (connect, get_settings, measure, index_sizes,
                    insert_overhead, SHOP_DB)

conn = connect(SHOP_DB)
cur = conn.cursor(dictionary=True)
s = get_settings(conn)
MIN_IMPROVEMENT = s["min_improvement_pct"] / 100
MIN_GAIN_MS = s["min_gain_ms"]
MAX_OVERHEAD = s["max_insert_overhead_pct"]

# In approval mode only indexes you approved on the dashboard are tested.
allowed = ["approved"] if s["mode"] == "approval" else ["pending", "approved"]
marks = ",".join(["%s"] * len(allowed))
cur.execute(f"""
    SELECT r.rec_id, r.suggested_sql, q.sample_text
    FROM tuner_db.recommendation r
    JOIN tuner_db.query_log q ON q.query_id = r.query_id
    WHERE r.status IN ({marks}) AND q.sample_text IS NOT NULL
    ORDER BY r.rec_id
""", allowed)
recs = cur.fetchall()

print(f"Mode: {s['mode']}. Testing {len(recs)} recommendations...\n")
if s["mode"] == "approval" and not recs:
    cur.execute("SELECT COUNT(*) AS n FROM tuner_db.recommendation WHERE status='pending'")
    waiting = cur.fetchone()["n"]
    print(f"Nothing approved yet. {waiting} recommendation(s) are waiting for your "
          "decision on the Recommendations page.")

for r in recs:
    m = re.match(r"CREATE INDEX (\w+) ON (\w+)\.(\w+) \((.*)\)", r["suggested_sql"])
    idx, db, table, cols = m.groups()

    # Build the index hidden so MySQL ignores it while we time the "before"
    try:
        cur.execute(r["suggested_sql"] + " INVISIBLE")
    except Error as e:
        print(f"[rec {r['rec_id']}] {idx}: could not create it ({e})\n")
        cur.execute("UPDATE tuner_db.recommendation SET status='failed' WHERE rec_id=%s",
                    (r["rec_id"],))
        continue

    before = measure(cur, r["sample_text"])
    cur.execute(f"ALTER TABLE {db}.{table} ALTER INDEX {idx} VISIBLE")
    after = measure(cur, r["sample_text"])

    # The cost side of the trade-off: disk space and slower inserts
    size_kb = index_sizes(conn).get((table, idx))
    try:
        overhead_pct, extra_per_10k = insert_overhead(conn, table, cols)
    except Exception as e:                      # noqa: BLE001
        print(f"     (could not measure insert cost: {e})")
        overhead_pct, extra_per_10k = None, None

    improvement = (before - after) / before if before > 0 else 0
    gain_ms = before - after
    reasons = []
    if improvement < MIN_IMPROVEMENT:
        reasons.append(f"only {improvement*100:.0f}% faster")
    if gain_ms < MIN_GAIN_MS:
        reasons.append(f"saves just {gain_ms:.2f} ms")
    if overhead_pct is not None and overhead_pct > MAX_OVERHEAD:
        reasons.append(f"inserts become {overhead_pct:.0f}% slower")

    if not reasons:
        result, status = "kept", "applied"
        cur.execute("""INSERT INTO tuner_db.index_registry
                       (index_name, table_name, column_name) VALUES (%s, %s, %s)""",
                    (idx, table, cols))
    else:
        result, status = "rolled_back", "rolled_back"
        cur.execute(f"DROP INDEX {idx} ON {db}.{table}")

    cur.execute("""INSERT INTO tuner_db.tuning_action
                   (rec_id, time_before_ms, time_after_ms, result,
                    index_size_kb, insert_overhead_pct, extra_ms_per_10k)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (r["rec_id"], before, after, result,
                 size_kb, overhead_pct, extra_per_10k))
    cur.execute("UPDATE tuner_db.recommendation SET status=%s WHERE rec_id=%s",
                (status, r["rec_id"]))

    print(f"[rec {r['rec_id']}] {idx}")
    print(f"     before: {before:.2f} ms | after: {after:.2f} ms | "
          f"improvement: {improvement*100:.0f}% | saved: {gain_ms:.2f} ms")
    size_txt = f"{size_kb:.0f} KB" if size_kb is not None else "n/a"
    over_txt = (f"+{overhead_pct:.0f}% insert time" if overhead_pct is not None else "n/a")
    print(f"     cost: index size {size_txt}, {over_txt}")
    print(f"     -> {result.upper()}" + (f" ({'; '.join(reasons)})" if reasons else "") + "\n")

cur.close()
conn.close()
