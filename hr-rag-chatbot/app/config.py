"""Typed configuration loader for the HR RAG chatbot backend."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _resolve_path(raw: str, default_rel: str) -> Path:
    value = raw.strip() if raw else default_rel
    path = Path(value)
    return path if path.is_absolute() else (BASE_DIR / path).resolve()


def _parse_cors_origins(raw: str) -> list[str]:
    if not raw.strip():
        return ["*"]
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment variables."""

    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    groq_model: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    groq_max_retries: int = int(os.getenv("GROQ_MAX_RETRIES", "3"))
    groq_retry_base_seconds: float = float(os.getenv("GROQ_RETRY_BASE_SECONDS", "1.0"))
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")

    chroma_dir: Path = field(
        default_factory=lambda: _resolve_path(os.getenv("CHROMA_DIR", ""), "data/chroma")
    )
    chroma_collection: str = os.getenv("CHROMA_COLLECTION", "hr_docs")
    docs_dir: Path = field(
        default_factory=lambda: _resolve_path(os.getenv("DOCS_DIR", ""), "docs")
    )
    sqlite_db_path: Path = field(
        default_factory=lambda: _resolve_path(os.getenv("SQLITE_DB_PATH", ""), "data/chat_logs.db")
    )

    top_k: int = int(os.getenv("TOP_K", "5"))
    similarity_threshold: float = float(os.getenv("SIMILARITY_THRESHOLD", "0.45"))
    chunk_size_tokens: int = int(os.getenv("CHUNK_SIZE_TOKENS", "400"))
    chunk_overlap_tokens: int = int(os.getenv("CHUNK_OVERLAP_TOKENS", "50"))

    api_auth_token: str = os.getenv("API_AUTH_TOKEN", "dev-hr-token")
    cors_origins: list[str] = field(
        default_factory=lambda: _parse_cors_origins(
            os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173")
        )
    )


settings = Settings()
