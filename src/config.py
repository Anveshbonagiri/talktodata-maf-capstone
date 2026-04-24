"""
Configuration loader.

Reads settings from environment variables (or .env file via python-dotenv).
Authentication is handled by DefaultAzureCredential (Entra ID) — no API keys needed.

For GitHub Codespaces: set FOUNDRY_PROJECT_ENDPOINT and FOUNDRY_MODEL as
Codespaces Secrets (repo Settings → Secrets and variables → Codespaces).
"""

import os
from dotenv import load_dotenv

load_dotenv()

FOUNDRY_PROJECT_ENDPOINT = os.environ.get("FOUNDRY_PROJECT_ENDPOINT", "")
FOUNDRY_MODEL = os.environ.get("FOUNDRY_MODEL", "gpt-4o")
DB_PATH = os.path.join(os.path.dirname(__file__), "..", "db", "ncr_rides.db")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "outputs")
