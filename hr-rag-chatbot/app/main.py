"""FastAPI application for the HR & Attendance RAG chatbot backend."""

from __future__ import annotations

import json
import secrets
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.config import BASE_DIR, settings
from app.ingest import get_chroma_collection, ingest_documents
from app.rag import answer_question


def init_sqlite_db() -> None:
    """Create the SQLite chat log table if it does not already exist."""
    settings.sqlite_db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(settings.sqlite_db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                employee_id TEXT NOT NULL,
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                sources TEXT NOT NULL,
                best_similarity REAL NOT NULL,
                used_llm INTEGER NOT NULL
            )
            """
        )
        conn.commit()


def log_chat_interaction(
    employee_id: str,
    question: str,
    answer: str,
    sources: list[str],
    best_similarity: float,
    used_llm: bool,
) -> None:
    """Persist a single chat Q&A interaction to SQLite for review."""
    init_sqlite_db()
    with sqlite3.connect(settings.sqlite_db_path) as conn:
        conn.execute(
            """
            INSERT INTO chat_logs (
                created_at, employee_id, question, answer, sources, best_similarity, used_llm
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                datetime.now(timezone.utc).isoformat(),
                employee_id,
                question,
                answer,
                json.dumps(sources),
                best_similarity,
                int(used_llm),
            ),
        )
        conn.commit()


def verify_auth_token(authorization: str | None = Header(default=None)) -> str:
    """Placeholder Bearer token validation for API endpoints."""
    expected = settings.api_auth_token
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization Bearer token.",
        )
    token = authorization.removeprefix("Bearer ").strip()
    if not secrets.compare_digest(token, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )
    return token


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_sqlite_db()
    yield


app = FastAPI(
    title="HR & Attendance RAG Chatbot API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    """Request payload for POST /chat."""

    employee_id: str = Field(..., min_length=1, max_length=64, examples=["EMP001"])
    message: str = Field(..., min_length=1, max_length=2000)


class ChatResponse(BaseModel):
    """Response payload for POST /chat."""

    answer: str
    sources: list[str]


class IngestResponse(BaseModel):
    """Response payload for POST /ingest."""

    files_processed: int
    chunks_indexed: int
    collection_count: int


@app.get("/health")
def health_check() -> dict[str, object]:
    """Return service health and current vector store status."""
    collection = get_chroma_collection()
    return {
        "status": "ok",
        "collection_count": collection.count(),
        "embedding_model": settings.embedding_model,
        "llm_model": settings.groq_model,
    }


@app.post("/ingest", response_model=IngestResponse)
def ingest_endpoint(_token: str = Depends(verify_auth_token)) -> IngestResponse:
    """Re-index all PDF/DOCX/TXT documents in the docs/ folder."""
    summary = ingest_documents()
    return IngestResponse(**summary)


@app.post("/chat", response_model=ChatResponse)
def chat_endpoint(
    payload: ChatRequest,
    _token: str = Depends(verify_auth_token),
) -> ChatResponse:
    """Answer an employee's HR/attendance question and log it to SQLite."""
    try:
        result = answer_question(
            employee_id=payload.employee_id,
            question=payload.message,
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc

    log_chat_interaction(
        employee_id=payload.employee_id.strip().upper(),
        question=payload.message.strip(),
        answer=result.answer,
        sources=result.sources,
        best_similarity=result.best_similarity,
        used_llm=result.used_llm,
    )
    return ChatResponse(answer=result.answer, sources=result.sources)


_FRONTEND_DIR = BASE_DIR / "frontend"
if _FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(_FRONTEND_DIR), html=True), name="frontend")
