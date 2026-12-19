
import csv
from huggingface_hub import hf_hub_download

DATASET_NAME = "HariJha/FreeEcommerceTwin14M"

tables = [
    "customers",
    "products",
    "sessions",
    "orders",
    "order_items",
    "returns",
    "support_tickets",
]

for table in tables:
    filename = f"{table}_sample_50rows.csv"

    print("\n" + "=" * 60)
    print(f"TABLE: {table}")
    print("=" * 60)

    file_path = hf_hub_download(
        repo_id=DATASET_NAME,
        filename=filename,
        repo_type="dataset"
    )

    with open(file_path, "r", encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)

        print("Columns:", reader.fieldnames)
        print("\nFirst 2 records:")

        for i, row in enumerate(reader):
            if i == 2:
                break
            print(row)
