"""Put the demo back to its starting state. Your Settings are kept."""
from common import connect, SHOP_DB, TUNER_DB

conn = connect()
cur = conn.cursor(dictionary=True)

# 1. Drop every index the tuner created on shop_db (they all start with "idx")
cur.execute("""SELECT DISTINCT TABLE_NAME, INDEX_NAME FROM information_schema.STATISTICS
               WHERE TABLE_SCHEMA = %s AND INDEX_NAME LIKE 'idx%%'""", (SHOP_DB,))
for r in cur.fetchall():
    cur.execute(f"DROP INDEX `{r['INDEX_NAME']}` ON `{SHOP_DB}`.`{r['TABLE_NAME']}`")
    print(f"Dropped index {r['INDEX_NAME']}")

# 2. Clear the tuner's own tables (settings stay)
cur.execute("SET FOREIGN_KEY_CHECKS = 0")
for t in ["tuning_action", "recommendation", "query_plan", "query_log", "index_registry",
          "rewrite_suggestion", "cleanup_suggestion", "history"]:
    cur.execute(f"TRUNCATE TABLE `{TUNER_DB}`.`{t}`")
    print(f"Cleared {TUNER_DB}.{t}")
cur.execute("SET FOREIGN_KEY_CHECKS = 1")
cur.execute(f"DROP TABLE IF EXISTS `{TUNER_DB}`.`_probe`")

# 3. Clear MySQL's query and index-usage statistics
cur.execute("TRUNCATE TABLE performance_schema.events_statements_summary_by_digest")
try:
    cur.execute("TRUNCATE TABLE performance_schema.table_io_waits_summary_by_index_usage")
except Exception:                                   # noqa: BLE001
    pass
print("Cleared performance_schema statistics")

cur.close()
conn.close()
print("\nReset complete. Run workload.py, then the tuning cycle.")
