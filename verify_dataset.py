
from pathlib import Path
import pyarrow.parquet as pq

DATA_DIR = Path("data/raw")

files = [
    "customers.parquet",
    "products.parquet",
    "sessions.parquet",
    "orders.parquet",
    "order_items.parquet",
    "returns.parquet",
    "support_tickets.parquet",
]

total_rows = 0

print("\nFULL DATASET VERIFICATION")
print("=" * 65)

for filename in files:
    file_path = DATA_DIR / filename

    if not file_path.exists():
        print(f"\nMISSING: {filename}")
        continue

    parquet_file = pq.ParquetFile(file_path)

    rows = parquet_file.metadata.num_rows
    columns = parquet_file.schema.names
    size_mb = file_path.stat().st_size / (1024 * 1024)

    total_rows += rows

    print(f"\nTable: {filename}")
    print(f"Rows: {rows:,}")
    print(f"Columns: {columns}")
    print(f"File size: {size_mb:.2f} MB")

print("\n" + "=" * 65)
print(f"TOTAL ROWS: {total_rows:,}")
print("Verification completed.")
