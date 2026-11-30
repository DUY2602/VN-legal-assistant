import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

METADATA_CSV = BASE_DIR / "data" / "metadata" / "target_195_documents.csv"
if not METADATA_CSV.exists():
    METADATA_CSV = BASE_DIR / "data" / "metadata" / "vbpl_master.csv"
RAW_TEXT_DIR = BASE_DIR / "data" / "raw_text"
POLICIES_DIR = BASE_DIR / "data" / "policies"
POLICIES_METADATA_JSON = POLICIES_DIR / "policies_metadata.json"
LLAMAINDEX_STORAGE_DIR = BASE_DIR / "data" / "llamaindex_storage"
LLAMAINDEX_STORAGE_DIR.mkdir(parents=True, exist_ok=True)

# LLM Config
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
LLM_MODEL = os.getenv("LIGHTRAG_LLM_MODEL", "gemini-2.5-flash")
GEMINI_BASE_URL = os.getenv("GEMINI_OPENAI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")

# Embedding Config
EMBEDDING_MODEL_NAME = os.getenv("LIGHTRAG_EMBEDDING_MODEL", "BAAI/bge-m3")
EMBEDDING_DIM = int(os.getenv("LIGHTRAG_EMBEDDING_DIMENSION", "1024"))
