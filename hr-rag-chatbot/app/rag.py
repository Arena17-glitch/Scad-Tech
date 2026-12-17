"""RAG retrieval, threshold gating, Groq tool-calling, and grounded answering."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any

from groq import Groq, RateLimitError

from app.config import settings
from app.ingest import get_chroma_collection, get_embedding_model
from app.tools import TOOL_DEFINITIONS, execute_tool, is_tool_query

FALLBACK_ANSWER = "I don't have that information, please contact HR."
RATE_LIMIT_ANSWER = "The service is busy, please try again shortly."

STRICT_SYSTEM_PROMPT = """You are an HR & Attendance assistant for company employees.
Follow these strict rules:
1. Answer ONLY from the provided CONTEXT chunks or the output of the provided HR tools.
2. Never guess, extrapolate, or use outside knowledge.
3. If the context and tools do not contain the answer, reply with exactly:
   "I don't have that information, please contact HR."
4. Keep answers short, clear, and factual.
5. When using document context, cite the source file name(s) in square brackets, e.g. [leave_policy.txt].
6. For personal employee data (leave balance, attendance percentage), use get_leave_balance ONLY with the authenticated employee_id ({employee_id}). Never return another employee's personal data.
7. For questions about today's birthdays, use get_todays_birthdays."""


@dataclass(frozen=True)
class RetrievedChunk:
    """A retrieved document chunk along with its similarity score."""

    text: str
    filename: str
    page: int
    section: str
    similarity: float


@dataclass(frozen=True)
class RagResponse:
    """Structured response returned by the RAG pipeline."""

    answer: str
    sources: list[str]
    best_similarity: float
    used_llm: bool


def retrieve_chunks(question: str, top_k: int | None = None) -> list[RetrievedChunk]:
    """Embed question with fastembed and retrieve top-k chunks from ChromaDB."""
    collection = get_chroma_collection()
    total_docs = collection.count()
    if total_docs == 0:
        return []

    k = min(top_k or settings.top_k, total_docs)
    embedder = get_embedding_model()
    query_vec = next(embedder.embed([question])).tolist()

    results = collection.query(
        query_embeddings=[query_vec],
        n_results=k,
        include=["documents", "metadatas", "distances"],
    )

    documents = (results.get("documents") or [[]])[0]
    metadatas = (results.get("metadatas") or [[]])[0]
    distances = (results.get("distances") or [[]])[0]

    chunks: list[RetrievedChunk] = []
    for text, meta, dist in zip(documents, metadatas, distances):
        meta = meta or {}
        # Chroma cosine distance = 1 - cosine_similarity.
        similarity = max(0.0, min(1.0, 1.0 - float(dist)))
        chunks.append(
            RetrievedChunk(
                text=text,
                filename=str(meta.get("filename", "unknown")),
                page=int(meta.get("page", 1)),
                section=str(meta.get("section", "")),
                similarity=similarity,
            )
        )

    chunks.sort(key=lambda item: item.similarity, reverse=True)
    return chunks


def _format_context(chunks: list[RetrievedChunk]) -> str:
    if not chunks:
        return "No relevant policy excerpts retrieved."
    parts: list[str] = []
    for idx, chunk in enumerate(chunks, start=1):
        parts.append(
            f"[{idx}] Source: {chunk.filename} ({chunk.section}, similarity={chunk.similarity:.2f})\n"
            f"{chunk.text}"
        )
    return "\n\n".join(parts)


def _is_rate_limit_error(exc: Exception) -> bool:
    return isinstance(exc, RateLimitError) or getattr(exc, "status_code", None) == 429


def _create_completion_with_retry(
    client: Any,
    messages: list[dict[str, Any]],
) -> Any:
    """Call Groq chat completions with exponential backoff on HTTP 429 rate limits."""
    max_retries = max(0, settings.groq_max_retries)
    base_delay = max(0.0, settings.groq_retry_base_seconds)

    for attempt in range(max_retries + 1):
        try:
            return client.chat.completions.create(
                model=settings.groq_model,
                messages=messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
                temperature=0,
                max_tokens=1024,
            )
        except Exception as exc:
            if not _is_rate_limit_error(exc) or attempt >= max_retries:
                raise
            time.sleep(base_delay * (2**attempt))


def _parse_tool_arguments(raw_args: str | dict[str, Any] | None) -> dict[str, Any]:
    if isinstance(raw_args, dict):
        return raw_args
    if not raw_args:
        return {}
    try:
        parsed = json.loads(raw_args)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def answer_question(
    employee_id: str,
    question: str,
    *,
    client: Any | None = None,
) -> RagResponse:
    """Answer an employee question using ChromaDB RAG and Groq tool calling."""
    cleaned_question = question.strip()
    if not cleaned_question:
        return RagResponse(
            answer="Please provide a valid question.",
            sources=[],
            best_similarity=0.0,
            used_llm=False,
        )

    chunks = retrieve_chunks(cleaned_question, top_k=settings.top_k)
    best_similarity = max((c.similarity for c in chunks), default=0.0)
    tool_candidate = is_tool_query(cleaned_question)

    # Gate out low-similarity queries before calling Groq unless a live HR tool applies.
    if best_similarity < settings.similarity_threshold and not tool_candidate:
        return RagResponse(
            answer=FALLBACK_ANSWER,
            sources=[],
            best_similarity=best_similarity,
            used_llm=False,
        )

    if not settings.groq_api_key and client is None:
        raise RuntimeError(
            "GROQ_API_KEY is not configured. Set it in your .env file."
        )

    # Disable SDK-level retries so _create_completion_with_retry controls backoff cleanly.
    groq_client = client or Groq(api_key=settings.groq_api_key, max_retries=0)
    auth_employee_id = employee_id.strip().upper()
    system_prompt = STRICT_SYSTEM_PROMPT.format(employee_id=auth_employee_id)

    relevant_chunks = [c for c in chunks if c.similarity >= settings.similarity_threshold]
    context_text = _format_context(relevant_chunks if relevant_chunks else chunks[:2])

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": (
                f"Authenticated employee_id: {auth_employee_id}\n\n"
                f"CONTEXT:\n{context_text}\n\n"
                f"QUESTION: {cleaned_question}"
            ),
        },
    ]

    used_tools: list[str] = []
    try:
        response = _create_completion_with_retry(groq_client, messages)
        assistant_msg = response.choices[0].message

        # Support up to 3 tool-use rounds cleanly.
        for _ in range(3):
            tool_calls = getattr(assistant_msg, "tool_calls", None) or []
            if not tool_calls:
                break

            messages.append(
                {
                    "role": "assistant",
                    "content": assistant_msg.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments or "{}",
                            },
                        }
                        for tc in tool_calls
                    ],
                }
            )

            for tc in tool_calls:
                tool_name = tc.function.name
                used_tools.append(tool_name)
                tool_args = _parse_tool_arguments(getattr(tc.function, "arguments", None))
                result = execute_tool(
                    tool_name=tool_name,
                    tool_input=tool_args,
                    authenticated_employee_id=auth_employee_id,
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "name": tool_name,
                        "content": json.dumps(result),
                    }
                )

            response = _create_completion_with_retry(groq_client, messages)
            assistant_msg = response.choices[0].message
    except Exception as exc:
        if _is_rate_limit_error(exc):
            return RagResponse(
                answer=RATE_LIMIT_ANSWER,
                sources=[],
                best_similarity=best_similarity,
                used_llm=True,
            )
        raise

    answer_text = (getattr(assistant_msg, "content", None) or "").strip() or FALLBACK_ANSWER

    if "i don't have that information" in answer_text.lower():
        sources: list[str] = []
    elif used_tools:
        sources = list(dict.fromkeys(f"tool:{name}" for name in used_tools))
    else:
        sources = list(dict.fromkeys(c.filename for c in relevant_chunks))

    return RagResponse(
        answer=answer_text,
        sources=sources,
        best_similarity=best_similarity,
        used_llm=True,
    )
