
from huggingface_hub import HfApi

DATASET_NAME = "HariJha/FreeEcommerceTwin14M"

api = HfApi()

print("Checking Hugging Face repository files...\n")

files = api.list_repo_files(
    repo_id=DATASET_NAME,
    repo_type="dataset"
)

for file in files:
    print(file)

print(f"\nTotal files: {len(files)}")
