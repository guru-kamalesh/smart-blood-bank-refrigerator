
import psycopg

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 6543,
    "dbname": "blood_bank",
    "user": "postgres",
    "password": "BloodBank@123",
}

try:
    with psycopg.connect(**DB_CONFIG) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT version();")
            print("Connected successfully!")
            print(cur.fetchone()[0])

            cur.execute("SELECT extname FROM pg_extension;")
            print("Installed extensions:", cur.fetchall())

except Exception as e:
    print("Connection failed:", e)
