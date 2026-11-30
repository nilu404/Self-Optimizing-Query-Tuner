"""Step 3: suggest an index for every query that does a full table scan."""
import re
from common import connect, SHOP_DB

DB = SHOP_DB
conn = connect()
cur = conn.cursor(dictionary=True)

cur.execute("""
    SELECT q.query_id, q.sample_text
    FROM tuner_db.query_log q
    JOIN tuner_db.query_plan p ON p.query_id = q.query_id
    WHERE p.scan_type = 'ALL' AND q.sample_text IS NOT NULL
""")
queries = cur.fetchall()


def valid_columns(table):
    cur.execute("""SELECT COLUMN_NAME FROM information_schema.COLUMNS
                   WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s""", (DB, table))
    return {r["COLUMN_NAME"].lower() for r in cur.fetchall()}


def cardinality(table, col):
    cur.execute(f"SELECT COUNT(DISTINCT `{col}`) AS c FROM {DB}.`{table}`")
    return cur.fetchone()["c"]


def existing_indexes(table):
    """Every existing index on the table, as a list of column lists."""
    cur.execute("""
        SELECT INDEX_NAME, GROUP_CONCAT(COLUMN_NAME ORDER BY SEQ_IN_INDEX) AS cols
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s
        GROUP BY INDEX_NAME""", (DB, table))
    result = []
    for r in cur.fetchall():
        cols = r["cols"]
        if isinstance(cols, (bytes, bytearray)):
            cols = cols.decode()
        result.append((cols or "").lower().split(","))
    return result


print(f"Generating recommendations for {len(queries)} queries...\n")

for q in queries:
    sql = q["sample_text"]
    m_table = re.search(r"FROM\s+`?(\w+)`?", sql, re.I)
    m_where = re.search(r"WHERE\s+(.*?)(?:\s+GROUP\s+BY|\s+ORDER\s+BY|\s+LIMIT|$)",
                        sql, re.I | re.S)
    if not (m_table and m_where):
        continue
    table, where = m_table.group(1), m_where.group(1)

    # Columns used in conditions, and whether each is an equality or a range
    cols = {}
    for name, op in re.findall(r"`?(\w+)`?\s*(=|>=|<=|>|<)", where):
        if name.lower() in valid_columns(table):
            kind = "eq" if op == "=" else "range"
            if cols.get(name.lower()) != "eq":
                cols[name.lower()] = kind
    if not cols:
        print(f"[{q['query_id']}] no plain column to index (see Query rewrites), skipped")
        continue

    # Equality columns first (most selective first), range columns last
    eq_cols = sorted([c for c, k in cols.items() if k == "eq"],
                     key=lambda c: cardinality(table, c), reverse=True)
    range_cols = [c for c, k in cols.items() if k == "range"]
    ordered = eq_cols + range_cols

    if any(idx[:len(ordered)] == ordered for idx in existing_indexes(table)):
        print(f"[{q['query_id']}] already covered by an existing index, skipped")
        continue

    index_name = f"idx_{table}_{'_'.join(ordered)}"
    create_sql = f"CREATE INDEX {index_name} ON {DB}.{table} ({', '.join(ordered)})"

    cur.execute("""SELECT 1 FROM information_schema.STATISTICS
                   WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND INDEX_NAME=%s""",
                (DB, table, index_name))
    if cur.fetchall():
        print(f"[{q['query_id']}] index {index_name} already exists, skipped")
        continue

    # Learn from history: never repeat a suggestion, whatever happened to it
    cur.execute("SELECT 1 FROM tuner_db.recommendation WHERE suggested_sql = %s",
                (create_sql,))
    if cur.fetchall():
        print(f"[{q['query_id']}] same suggestion already recorded, skipped")
        continue

    cur.execute("""INSERT INTO tuner_db.recommendation
                   (query_id, rec_type, suggested_sql, status)
                   VALUES (%s, 'index', %s, 'pending')""", (q["query_id"], create_sql))
    print(f"[{q['query_id']}] NEW: {create_sql}")

cur.close()
conn.close()
