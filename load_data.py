import mysql.connector
import random
from datetime import date, timedelta

conn = mysql.connector.connect(
    host="localhost", user="root",
    password="root", database="shop_db"
)
cur = conn.cursor()

cities = ["Pune", "Mumbai", "Nashik", "Nagpur", "Shirdi", "Delhi", "Bengaluru"]
categories = ["Electronics", "Books", "Clothing", "Grocery", "Toys"]
statuses = ["placed", "shipped", "delivered", "cancelled"]

def rand_date():
    return date(2023, 1, 1) + timedelta(days=random.randint(0, 900))

# customers: 10,000
customers = [(f"Customer {i}", f"user{i}@mail.com",
              random.choice(cities), rand_date()) for i in range(10000)]
cur.executemany(
    "INSERT INTO customers (name, email, city, created_at) VALUES (%s,%s,%s,%s)",
    customers)

# products: 1,000
products = [(f"Product {i}", random.choice(categories),
             round(random.uniform(50, 5000), 2)) for i in range(1000)]
cur.executemany(
    "INSERT INTO products (name, category, price) VALUES (%s,%s,%s)",
    products)
conn.commit()

# orders: 300,000 (inserted in batches)
batch = []
for i in range(300000):
    qty = random.randint(1, 5)
    batch.append((random.randint(1, 10000), random.randint(1, 1000),
                  qty, round(qty * random.uniform(50, 5000), 2),
                  random.choice(statuses), rand_date()))
    if len(batch) == 10000:
        cur.executemany(
            "INSERT INTO orders (customer_id, product_id, quantity, amount, status, order_date) "
            "VALUES (%s,%s,%s,%s,%s,%s)", batch)
        conn.commit()
        batch = []
        print("inserted 10000 more...")

cur.close()
conn.close()
print("Done!")