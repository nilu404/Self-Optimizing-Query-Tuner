"""Spot query patterns that no index can fix, and suggest a better way to write them."""
import re
from common import connect, get_settings, SHOP_DB

conn = connect(SHOP_DB)
cur = conn.cursor(dictionary=True)
SLOW_MS = get_settings(conn)["slow_ms"]

FUNCS = "YEAR|MONTH|DAY|DATE|LOWER|UPPER|TRIM|ROUND|ABS|CAST|SUBSTRING|SUBSTR|LEFT|RIGHT|LENGTH"


def first_columns(table, n=3):
    cur.execute("""SELECT COLUMN_NAME FROM information_schema.COLUMNS
                   WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s
                   ORDER BY ORDINAL_POSITION LIMIT %s""", (SHOP_DB, table, n))
    return [r["COLUMN_NAME"] for r in cur.fetchall()]


def check(sql, avg_ms):
    """Return a list of (issue, severity, advice, example) for one query."""
    found = []
    m_table = re.search(r"\bFROM\s+`?(\w+)`?", sql, re.I)
    table = m_table.group(1) if m_table else "your_table"
    m_where = re.search(r"\bWHERE\b(.*?)(?:\bGROUP\s+BY\b|\bORDER\s+BY\b|\bLIMIT\b|$)",
                        sql, re.I | re.S)
    where = m_where.group(1).strip() if m_where else ""
    prefix = sql[:m_where.start()] if m_where else sql

    # 1. A function wrapped around a column hides it from the index
    m = re.search(rf"\b({FUNCS})\s*\(\s*`?(\w+)`?[^()]*\)\s*"
                  r"(=|<>|!=|>=|<=|>|<|\bLIKE\b|\bIN\b)", where, re.I)
    if m:
        func, col = m.group(1).upper(), m.group(2)
        if re.search(r"YEAR\s*\(\s*`?\w+`?\s*\)\s*=\s*\d{4}", sql, re.I):
            example = re.sub(
                r"YEAR\s*\(\s*`?(\w+)`?\s*\)\s*=\s*(\d{4})",
                lambda x: f"{x.group(1)} >= '{x.group(2)}-01-01' "
                          f"AND {x.group(1)} < '{int(x.group(2)) + 1}-01-01'",
                sql, count=1, flags=re.I)
        else:
            example = (f"CREATE INDEX idx_{table}_{func.lower()}_{col} "
                       f"ON {table} (({func}({col})));\n"
                       "-- functional index, needs MySQL 8.0.13 or newer")
        found.append((
            "function_on_column", "high",
            f"{func}({col}) in the WHERE clause hides the column from MySQL, so an "
            f"index on {col} can never be used and every row is read. Compare the "
            "plain column to a range instead, or index the expression itself.",
            example))

    # 2. LIKE '%text' cannot use a normal index
    m = re.search(r"`?(\w+)`?\s+LIKE\s+'%", where, re.I)
    if m:
        col = m.group(1)
        found.append((
            "leading_wildcard", "high",
            f"A pattern starting with % cannot use an index on {col}, so every row "
            "is checked. This is quick on a small table but gets slow as it grows. "
            "Search by prefix instead, or use a FULLTEXT index for word search.",
            f"ALTER TABLE {table} ADD FULLTEXT ({col});\n"
            f"{prefix}WHERE MATCH({col}) AGAINST('term');\n"
            f"-- or a prefix search: {col} LIKE 'term%'"))

    # 3. OR across different columns often forces a full scan
    if re.search(r"\sOR\s", where, re.I):
        cols = set(re.findall(
            r"`?([A-Za-z_]\w*)`?\s*(?:=|<>|!=|>=|<=|>|<|\bLIKE\b)", where))
        if len(cols) > 1:
            parts = re.split(r"\s+OR\s+", where, flags=re.I)
            example = "\nUNION\n".join(f"{prefix}WHERE {p.strip()}" for p in parts)
            found.append((
                "or_on_different_columns", "medium",
                "OR across different columns often makes MySQL read the whole table. "
                "Running one indexed query per column and combining them with UNION "
                "lets each part use its own index.",
                example))

    # 4. SELECT * (only worth mentioning when the query is slow)
    if re.match(r"\s*SELECT\s+\*\s+FROM", sql, re.I) and avg_ms > SLOW_MS:
        cols = first_columns(table)
        if cols:
            example = re.sub(r"SELECT\s+\*", "SELECT " + ", ".join(cols), sql,
                             count=1, flags=re.I)
            example += "\n-- list only the columns you actually need"
            found.append((
                "select_star", "low",
                "SELECT * reads every column. Naming only the columns you need moves "
                "less data and lets MySQL answer from an index alone when it can.",
                example))
    return found


cur.execute("""SELECT query_id, sample_text, avg_time_ms FROM tuner_db.query_log
               WHERE sample_text IS NOT NULL""")
total = 0
for q in cur.fetchall():
    for issue, severity, advice, example in check(q["sample_text"], float(q["avg_time_ms"])):
        cur.execute("""
            INSERT INTO tuner_db.rewrite_suggestion
                (query_id, issue, severity, advice, example_sql)
            VALUES (%s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE advice = VALUES(advice),
                                    example_sql = VALUES(example_sql)
        """, (q["query_id"], issue, severity, advice, example))
        total += 1
        print(f"[{q['query_id']}] {severity.upper()}: {issue}")

print(f"\nFound {total} rewrite suggestion(s).")
cur.close()
conn.close()
