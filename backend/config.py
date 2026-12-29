import os
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
BASE_DIR = BACKEND_DIR.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BACKEND_DIR / "data"
SAMPLE_DOCS_DIR = DATA_DIR / "sample-docs"
UPLOADS_DIR = DATA_DIR / "uploads"
FAISS_INDEX_PATH = DATA_DIR / "faiss.index"
METADATA_PATH = DATA_DIR / "metadata.json"
EMBEDDING_CACHE_PATH = DATA_DIR / "embedding_cache.json"
QUERY_LOGS_PATH = DATA_DIR / "query_logs.jsonl"
METRICS_PATH = DATA_DIR / "metrics.json"


def ensure_directories():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SAMPLE_DOCS_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


def get_ai_provider():
    return os.getenv("AI_PROVIDER", "openai").strip().lower()


def get_openai_api_key():
    return os.getenv("OPENAI_API_KEY", "").strip()


def get_embedding_model():
    return os.getenv("EMBEDDING_MODEL", "text-embedding-3-small").strip()


def get_chat_model():
    return os.getenv("CHAT_MODEL", "gpt-4o-mini").strip()


def get_chunk_size_words():
    return int(os.getenv("CHUNK_SIZE_WORDS", "140"))


def get_chunk_overlap_words():
    return int(os.getenv("CHUNK_OVERLAP_WORDS", "25"))


def get_default_top_k():
    return int(os.getenv("DEFAULT_TOP_K", "3"))


def get_min_similarity_score():
    return float(os.getenv("MIN_SIMILARITY_SCORE", "0.15"))


def get_request_timeout():
    return float(os.getenv("REQUEST_TIMEOUT_SECONDS", "30"))


def get_admin_password():
    return os.getenv("ADMIN_PASSWORD", "admin123")
