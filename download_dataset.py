
from pathlib import Path
from huggingface_hub import hf_hub_download

DATASET_NAME = "HariJha/FreeEcommerceTwin14M"

# Local destination
DATA_DIR = Path("data/raw")
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Seven full dataset files
files = [
    "customers.parquet",
    "products.parquet",
    "sessions.parquet",
    "orders.parquet",
    "order_items.parquet",
    "returns.parquet",
    "support_tickets.parquet",
]

print("Starting full dataset download...\n")

for filename in files:
    print(f"\nDownloading: {filename}")

    downloaded_path = hf_hub_download(
        repo_id=DATASET_NAME,
        filename=filename,
        repo_type="dataset",
        local_dir=DATA_DIR,
    )

    print(f"Saved to: {downloaded_path}")

print("\nAll seven dataset files downloaded successfully!")
