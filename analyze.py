"""Step 2: run EXPLAIN on each slow query and save how MySQL executes it."""
import json
from mysql.connector import Error
from common import connect, get_settings, SHOP_DB

conn = connect(SHOP_DB)
cur = conn.cursor(dictionary=True)
THRESHOLD_MS = get_settings(conn)["slow_ms"]


def find_tables(node, found):
    """Walk the EXPLAIN JSON and collect every 'table' entry."""
    if isinstance(node, dict):
        if "table" in node and isinstance(node["table"], dict):
            found.append(node["table"])
        for v in node.values():
            find_tables(v, found)
    elif isinstance(node, list):
        for item in node:
            find_tables(item, found)


cur.execute("""
    SELECT query_id, sample_text, avg_time_ms
    FROM tuner_db.query_log
    WHERE avg_time_ms > %s AND sample_text IS NOT NULL
""", (THRESHOLD_MS,))
slow = cur.fetchall()
print(f"Analyzing {len(slow)} slow queries...\n")

for q in slow:
    try:
        cur.execute("EXPLAIN FORMAT=JSON " + q["sample_text"])
        plan = json.loads(cur.fetchone()["EXPLAIN"])
    except Error as e:
        print(f"[{q['query_id']}] could not explain: {e}\n")
        continue

    tables = []
    find_tables(plan, tables)
    if not tables:
        print(f"[{q['query_id']}] no table in plan, skipped\n")
        continue
    t = tables[0]
    scan_type = t.get("access_type")            # ALL = full table scan
    rows = t.get("rows_examined_per_scan", 0)
    key_used = t.get("key")

    cur.execute("DELETE FROM tuner_db.query_plan WHERE query_id = %s", (q["query_id"],))
    cur.execute("""
        INSERT INTO tuner_db.query_plan (query_id, plan_json, scan_type, rows_examined)
        VALUES (%s, %s, %s, %s)
    """, (q["query_id"], json.dumps(plan), scan_type, rows))

    verdict = "FULL TABLE SCAN, needs an index" if scan_type == "ALL" else "OK"
    print(f"[{q['query_id']}] {float(q['avg_time_ms']):.0f} ms")
    print(f"     table: {t.get('table_name')} | scan: {scan_type} | "
          f"index: {key_used} | rows examined: {rows}")
    print(f"     verdict: {verdict}\n")

cur.close()
conn.close()
