import sqlite3

DB_FILE = "database/store.db"

conn = sqlite3.connect(DB_FILE)
cursor = conn.cursor()

cursor.execute("""
    SELECT name
    FROM sqlite_master
    WHERE type = 'table'
    ORDER BY name
""")

tables = cursor.fetchall()

for (table_name,) in tables:

    print(f"\nTABLE: {table_name}")
    print("-" * 50)

    cursor.execute(f'PRAGMA table_info("{table_name}")')

    columns = cursor.fetchall()

    for column in columns:
        column_name = column[1]
        data_type = column[2]

        print(f"{column_name:<25} {data_type}")

conn.close()