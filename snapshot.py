"""Time every captured query and save the result, so the dashboard can chart the trend.
Usage: python snapshot.py before   |   python snapshot.py after"""
import sys
from mysql.connector import Error
from common import connect, measure, index_sizes, SHOP_DB

label = sys.argv[1] if len(sys.argv) > 1 else "manual"
conn = connect(SHOP_DB)
cur = conn.cursor(dictionary=True)

cur.execute("SELECT sample_text FROM tuner_db.query_log WHERE sample_text IS NOT NULL")
times = []
for r in cur.fetchall():
    try:
        times.append(measure(cur, r["sample_text"], runs=2))
    except Error:
        continue

if not times:
    print("No captured queries yet, nothing to measure.")
    sys.exit(0)

secondary = {k: v for k, v in index_sizes(conn).items() if k[1] != "PRIMARY"}
avg_ms, max_ms = sum(times) / len(times), max(times)
cur.execute("""INSERT INTO tuner_db.history
               (label, avg_ms, max_ms, queries, live_indexes, index_kb)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (label, avg_ms, max_ms, len(times), len(secondary), sum(secondary.values())))
print(f"Snapshot ({label}): average {avg_ms:.2f} ms, slowest {max_ms:.2f} ms across "
      f"{len(times)} queries; {len(secondary)} extra indexes, "
      f"{sum(secondary.values()):.0f} KB.")
cur.close()
conn.close()
