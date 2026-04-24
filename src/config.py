import os
from dotenv import load_dotenv

load_dotenv()

FOUNDRY_PROJECT_ENDPOINT = os.environ.get("FOUNDRY_PROJECT_ENDPOINT", "")
FOUNDRY_MODEL = os.environ.get("FOUNDRY_MODEL", "gpt-4o")
DB_PATH = os.path.join(os.path.dirname(__file__), "..", "db", "ncr_rides.db")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "outputs")
