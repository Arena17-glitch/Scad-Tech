"""Tiny evaluation runner for questions.json against /chat or local RAG."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import httpx

from app.config import settings

UNKNOWN_MARKERS = (
    "don't have that information",
    "do not have that information",
    "don't know",
    "do not know",
    "contact hr",
)


def is_unknown_answer(answer: str) -> bool:
    """Return True if the bot abstained instead of guessing."""
    lowered = answer.lower()
    return any(marker in lowered for marker in UNKNOWN_MARKERS)


def evaluate_case(case: dict[str, Any], answer: str) -> tuple[bool, str]:
    """Check whether answer satisfies expected_keywords and abstention expectation."""
    expect_unknown = bool(case.get("expect_unknown", False))
    expected_keywords: list[str] = case.get("expected_keywords", [])
    lowered = answer.lower()

    if expect_unknown:
        passed = is_unknown_answer(answer)
        reason = "Abstained as expected" if passed else "Expected 'I don't know' abstention"
        return passed, reason

    missing = [kw for kw in expected_keywords if kw.lower() not in lowered]
    if missing:
        return False, f"Missing keyword(s): {', '.join(missing)}"
    return True, "Matched all expected keywords"


def run_evaluation(
    questions_path: Path,
    *,
    base_url: str,
    employee_id: str,
    use_local: bool,
) -> int:
    """Execute all evaluation cases and print pass/fail and abstention summary."""
    cases: list[dict[str, Any]] = json.loads(questions_path.read_text(encoding="utf-8"))
    if not cases:
        print("No questions found in questions.json.")
        return 1

    passed_count = 0
    unknown_total = 0
    unknown_correct = 0

    for idx, case in enumerate(cases, start=1):
        question = str(case["question"])
        expect_unknown = bool(case.get("expect_unknown", False))
        if expect_unknown:
            unknown_total += 1

        if use_local:
            from app.rag import answer_question

            rag_resp = answer_question(employee_id=employee_id, question=question)
            answer = rag_resp.answer
            sources = rag_resp.sources
        else:
            resp = httpx.post(
                f"{base_url.rstrip('/')}/chat",
                headers={"Authorization": f"Bearer {settings.api_auth_token}"},
                json={"employee_id": employee_id, "message": question},
                timeout=30.0,
            )
            resp.raise_for_status()
            payload = resp.json()
            answer = str(payload.get("answer", ""))
            sources = payload.get("sources", [])

        passed, reason = evaluate_case(case, answer)
        if passed:
            passed_count += 1
        if expect_unknown and is_unknown_answer(answer):
            unknown_correct += 1

        status_label = "PASS" if passed else "FAIL"
        print(f"[{status_label}] Q{idx}: {question}")
        print(f"       Answer : {answer}")
        print(f"       Sources: {sources} | {reason}\n")

    total = len(cases)
    print("=" * 60)
    print(f"Total Passed             : {passed_count}/{total} ({(passed_count / total) * 100:.1f}%)")
    if unknown_total > 0:
        print(
            f"Correct 'Don't Know' Rate: {unknown_correct}/{unknown_total} "
            f"({(unknown_correct / unknown_total) * 100:.1f}%)"
        )
    else:
        print("Correct 'Don't Know' Rate: N/A (no unknown questions in dataset)")

    return 0 if passed_count == total else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate HR RAG chatbot on questions.json")
    parser.add_argument("--questions", type=Path, default=Path("questions.json"))
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--employee-id", default="EMP001")
    parser.add_argument(
        "--local",
        action="store_true",
        help="Call app.rag.answer_question directly instead of HTTP /chat.",
    )
    args = parser.parse_args()
    sys.exit(
        run_evaluation(
            args.questions,
            base_url=args.base_url,
            employee_id=args.employee_id,
            use_local=args.local,
        )
    )


if __name__ == "__main__":
    main()
