"""Step 1: read MySQL's query statistics and save them in tuner_db.query_log."""
from common import connect, get_settings, SHOP_DB

conn = connect()
settings = get_settings(conn)
THRESHOLD_MS = settings["slow_ms"]
cur = conn.cursor(dictionary=True)

# Only real queries on shop_db. The filters skip the tuner's own housekeeping queries.
cur.execute("""
    SELECT DIGEST, DIGEST_TEXT, QUERY_SAMPLE_TEXT, COUNT_STAR,
           AVG_TIMER_WAIT / 1000000000 AS avg_ms
    FROM performance_schema.events_statements_summary_by_digest
    WHERE SCHEMA_NAME = %s
      AND DIGEST_TEXT LIKE 'SELECT%%'
      AND DIGEST_TEXT LIKE '%%FROM%%'
      AND DIGEST_TEXT NOT LIKE '%%information_schema%%'
      AND DIGEST_TEXT NOT LIKE '%%performance_schema%%'
      AND DIGEST_TEXT NOT LIKE '%%tuner_db%%'
      AND DIGEST_TEXT NOT LIKE '%%mysql.%%'
""", (SHOP_DB,))
rows = cur.fetchall()

for r in rows:
    cur.execute("""
        INSERT INTO tuner_db.query_log
            (digest, query_text, sample_text, calls, avg_time_ms)
        VALUES (%s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            calls = VALUES(calls),
            avg_time_ms = VALUES(avg_time_ms),
            sample_text = COALESCE(sample_text, VALUES(sample_text)),
            captured_at = NOW()
    """, (r["DIGEST"], r["DIGEST_TEXT"], r["QUERY_SAMPLE_TEXT"],
          r["COUNT_STAR"], r["avg_ms"]))

cur.execute("""
    SELECT query_id, query_text, calls, avg_time_ms
    FROM tuner_db.query_log WHERE avg_time_ms > %s ORDER BY avg_time_ms DESC
""", (THRESHOLD_MS,))
slow = cur.fetchall()
print(f"Captured {len(rows)} queries. Slow ones (above {THRESHOLD_MS:g} ms): {len(slow)}\n")
for q in slow:
    print(f"[{q['query_id']}] {float(q['avg_time_ms']):.1f} ms | {q['calls']} calls")
    print(f"     {q['query_text']}\n")
cur.close()
conn.close()
