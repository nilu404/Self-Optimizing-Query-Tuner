"""Sends a mix of queries to shop_db so the tuner has something to watch."""
import random
from common import connect, SHOP_DB

conn = connect(SHOP_DB)
cur = conn.cursor()

queries = [
    "SELECT * FROM orders WHERE customer_id = {c}",
    "SELECT * FROM orders WHERE product_id = {p}",
    "SELECT COUNT(*) FROM orders WHERE order_date > '2025-06-01'",
    "SELECT * FROM orders WHERE status = 'shipped' AND customer_id = {c}",
    "SELECT * FROM customers WHERE city = 'Pune'",
    "SELECT * FROM customers WHERE customer_id = {c}",             # already fast (primary key)
    "SELECT COUNT(*) FROM orders WHERE YEAR(order_date) = 2024",   # function on a column
    "SELECT * FROM customers WHERE name LIKE '%{c3}'",             # leading wildcard
    "SELECT * FROM orders WHERE customer_id = {c} OR product_id = {p}",  # OR on two columns
]

for _ in range(70):
    q = random.choice(queries).format(
        c=random.randint(1, 10000), p=random.randint(1, 1000),
        c3=random.randint(100, 999))
    cur.execute(q)
    cur.fetchall()

cur.close()
conn.close()
print("Workload done")
