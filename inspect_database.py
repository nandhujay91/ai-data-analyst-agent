import sqlite3

DB_FILE = "database/store.db"

conn = sqlite3.connect(DB_FILE)
cursor = conn.cursor()

# Get all table names
cursor.execute("""
    SELECT name
    FROM sqlite_master
    WHERE type = 'table'
    ORDER BY name
""")

tables = cursor.fetchall()

print("\nDATABASE TABLES")
print("=" * 40)

for table in tables:
    print(table[0])

conn.close()