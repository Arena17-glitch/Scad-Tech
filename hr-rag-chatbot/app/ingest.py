"""Document loader, chunker, and ChromaDB indexer for PDF, DOCX, and TXT files."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterable

import chromadb
from chromadb.api.models.Collection import Collection
from docx import Document as DocxDocument
from fastembed import TextEmbedding
from pypdf import PdfReader

from app.config import settings

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}


@dataclass(frozen=True)
class DocumentChunk:
    """A single chunk of extracted text with source metadata."""

    chunk_id: str
    text: str
    filename: str
    page: int
    section: str
    chunk_index: int


@lru_cache(maxsize=1)
def get_embedding_model() -> TextEmbedding:
    """Load the quantized ONNX fastembed model once to minimize RAM usage."""
    return TextEmbedding(model_name=settings.embedding_model)


@lru_cache(maxsize=1)
def get_chroma_collection() -> Collection:
    """Return the persistent ChromaDB collection configured with cosine distance."""
    settings.chroma_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(settings.chroma_dir))
    return client.get_or_create_collection(
        name=settings.chroma_collection,
        metadata={"hnsw:space": "cosine"},
    )


def chunk_text(
    text: str,
    chunk_tokens: int = settings.chunk_size_tokens,
    overlap_tokens: int = settings.chunk_overlap_tokens,
) -> list[str]:
    """Split text into ~400-token chunks with ~50-token overlap using word approximation."""
    words = text.split()
    if not words:
        return []

    # ~0.75 words per English token keeps chunking fast with zero extra RAM overhead.
    max_words = max(1, int(chunk_tokens * 0.75))
    overlap_words = max(0, min(max_words - 1, int(overlap_tokens * 0.75)))
    step = max(1, max_words - overlap_words)

    chunks: list[str] = []
    for start in range(0, len(words), step):
        slice_words = words[start : start + max_words]
        if not slice_words:
            break
        chunks.append(" ".join(slice_words))
        if start + max_words >= len(words):
            break
    return chunks


def _make_chunk_id(filename: str, page: int, chunk_index: int) -> str:
    raw = f"{filename}|{page}|{chunk_index}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:24]


def _extract_pdf_sections(file_path: Path) -> list[tuple[int, str, str]]:
    reader = PdfReader(str(file_path))
    sections: list[tuple[int, str, str]] = []
    for page_num, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            sections.append((page_num, f"Page {page_num}", text))
    return sections


def _extract_docx_sections(file_path: Path) -> list[tuple[int, str, str]]:
    doc = DocxDocument(str(file_path))
    sections: list[tuple[int, str, str]] = []
    current_heading = "Document"
    buffer: list[str] = []
    section_num = 1

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style_name = (para.style.name if para.style else "") or ""
        if style_name.startswith("Heading"):
            if buffer:
                sections.append((section_num, current_heading, "\n".join(buffer)))
                section_num += 1
                buffer = []
            current_heading = text
        else:
            buffer.append(text)

    if buffer:
        sections.append((section_num, current_heading, "\n".join(buffer)))
    return sections


def _extract_txt_sections(file_path: Path) -> list[tuple[int, str, str]]:
    text = file_path.read_text(encoding="utf-8", errors="ignore").strip()
    if not text:
        return []
    return [(1, "Section 1", text)]


def load_file_chunks(file_path: Path, docs_root: Path) -> list[DocumentChunk]:
    """Extract and chunk a single supported document into DocumentChunk items."""
    ext = file_path.suffix.lower()
    rel_name = file_path.relative_to(docs_root).as_posix()

    if ext == ".pdf":
        raw_sections = _extract_pdf_sections(file_path)
    elif ext == ".docx":
        raw_sections = _extract_docx_sections(file_path)
    elif ext == ".txt":
        raw_sections = _extract_txt_sections(file_path)
    else:
        return []

    chunks: list[DocumentChunk] = []
    for page_num, section_label, section_text in raw_sections:
        for idx, chunk_str in enumerate(chunk_text(section_text)):
            chunks.append(
                DocumentChunk(
                    chunk_id=_make_chunk_id(rel_name, page_num, idx),
                    text=chunk_str,
                    filename=rel_name,
                    page=page_num,
                    section=section_label,
                    chunk_index=idx,
                )
            )
    return chunks


def _batched(items: list[DocumentChunk], batch_size: int = 32) -> Iterable[list[DocumentChunk]]:
    for i in range(0, len(items), batch_size):
        yield items[i : i + batch_size]


def ingest_documents(docs_dir: Path | None = None) -> dict[str, int]:
    """Index all documents from docs_dir into persistent ChromaDB without duplicates."""
    target_dir = (docs_dir or settings.docs_dir).resolve()
    target_dir.mkdir(parents=True, exist_ok=True)

    collection = get_chroma_collection()
    embedder = get_embedding_model()

    files = sorted(
        p for p in target_dir.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    )
    current_filenames = {p.relative_to(target_dir).as_posix() for p in files}

    # Remove chunks belonging to files that were deleted from docs/.
    existing = collection.get(include=["metadatas"])
    existing_filenames = {
        meta["filename"]
        for meta in (existing.get("metadatas") or [])
        if meta and "filename" in meta
    }
    for removed in existing_filenames - current_filenames:
        collection.delete(where={"filename": removed})

    total_chunks = 0
    for file_path in files:
        rel_name = file_path.relative_to(target_dir).as_posix()
        file_chunks = load_file_chunks(file_path, target_dir)

        # Replace this file's prior chunks so re-running never leaves stale or duplicate entries.
        collection.delete(where={"filename": rel_name})
        if not file_chunks:
            continue

        for batch in _batched(file_chunks, batch_size=32):
            texts = [c.text for c in batch]
            vectors = [vec.tolist() for vec in embedder.embed(texts)]
            collection.upsert(
                ids=[c.chunk_id for c in batch],
                documents=texts,
                embeddings=vectors,
                metadatas=[
                    {
                        "filename": c.filename,
                        "page": c.page,
                        "section": c.section,
                        "chunk_index": c.chunk_index,
                    }
                    for c in batch
                ],
            )
        total_chunks += len(file_chunks)

    return {
        "files_processed": len(files),
        "chunks_indexed": total_chunks,
        "collection_count": collection.count(),
    }


if __name__ == "__main__":
    summary = ingest_documents()
    print(f"Ingestion complete: {summary}")
