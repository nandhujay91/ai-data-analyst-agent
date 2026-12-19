
import sqlite3
from pathlib import Path
import pyarrow as pa
import pyarrow.parquet as pq

# Database and dataset paths
BASE_DIR = Path(__file__).resolve().parent
DB_FILE = BASE_DIR / "database" / "store.db"
DATA_DIR = BASE_DIR / "data" / "raw"

BATCH_SIZE = 10_000

# Dataset files
DATASETS = {
    "customers": "customers.parquet",
    "products": "products.parquet",
    "sessions": "sessions.parquet",
    "orders": "orders.parquet",
    "order_items": "order_items.parquet",
    "returns": "returns.parquet",
    "support_tickets": "support_tickets.parquet",
}


def sqlite_type(arrow_type):
    """Convert a PyArrow data type into a SQLite data type."""

    if pa.types.is_integer(arrow_type) or pa.types.is_boolean(arrow_type):
        return "INTEGER"

    if pa.types.is_floating(arrow_type):
        return "REAL"

    if pa.types.is_string(arrow_type) or pa.types.is_large_string(arrow_type):
        return "TEXT"

    if pa.types.is_binary(arrow_type) or pa.types.is_large_binary(arrow_type):
        return "BLOB"

    # Dates, timestamps and other values are stored as text.
    return "TEXT"


def convert_value(value):
    """Convert Python values into SQLite-compatible values."""

    if value is None:
        return None

    if hasattr(value, "isoformat"):
        return value.isoformat()

    if isinstance(value, (str, int, float, bytes)):
        return value

    return str(value)


# Check dataset files
for filename in DATASETS.values():
    file_path = DATA_DIR / filename

    if not file_path.exists():
        raise FileNotFoundError(f"Dataset not found: {file_path}")


# Connect to SQLite
DB_FILE.parent.mkdir(parents=True, exist_ok=True)

conn = sqlite3.connect(DB_FILE)
cursor = conn.cursor()

# Running this again resets all the data
cursor.execute("PRAGMA foreign_keys = OFF")

cursor.executescript("""
DROP TABLE IF EXISTS support_tickets;
DROP TABLE IF EXISTS returns;
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS sessions;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS customers;
""")

# Create tables and load dataset
for table, filename in DATASETS.items():

    print(f"\nLoading table: {table}")

    file_path = DATA_DIR / filename
    parquet_file = pq.ParquetFile(file_path)

    # Read column names and data types from Parquet
    schema = parquet_file.schema_arrow

    columns = [
        f'"{field.name}" {sqlite_type(field.type)}'
        for field in schema
    ]

    create_sql = f"""
    CREATE TABLE "{table}" (
        {", ".join(columns)}
    )
    """

    cursor.execute(create_sql)

    column_names = schema.names
    placeholders = ", ".join(["?"] * len(column_names))

    insert_sql = f"""
    INSERT INTO "{table}" ({", ".join(f'"{name}"' for name in column_names)})
    VALUES ({placeholders})
    """

    # Insert records in batches to control memory usage
    total_inserted = 0

    for batch in parquet_file.iter_batches(batch_size=BATCH_SIZE):

        rows = []

        for record in batch.to_pylist():
            row = tuple(
                convert_value(record[column])
                for column in column_names
            )
            rows.append(row)

        cursor.executemany(insert_sql, rows)
        total_inserted += len(rows)

        conn.commit()

    print(f"Inserted rows: {total_inserted:,}")


# Final verification
print("\nDATABASE VERIFICATION")
print("=" * 50)

for table in DATASETS:
    count = cursor.execute(
        f'SELECT COUNT(*) FROM "{table}"'
    ).fetchone()[0]

    print(f"{table}: {count:,}")

conn.close()

print("\nDatabase ready!")
print(f"Database file: {DB_FILE}")
