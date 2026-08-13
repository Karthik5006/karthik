from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass

from power_rag.pdf_index import PdfRagIndex


@dataclass(frozen=True)
class QueryExpectation:
    question: str
    expected_page: int
    expected_terms: tuple[str, ...]


DEFAULT_EXPECTATIONS = (
    QueryExpectation(
        "Which page talks about the bits of general purpose registers?",
        1,
        ("General purpose registers", "sixty-four bit"),
    ),
    QueryExpectation(
        "Where are MSR bit fields and interrupt enable controls described?",
        2,
        ("Machine State Register", "interrupt enable"),
    ),
    QueryExpectation(
        "Find radix MMU address translation table details.",
        3,
        ("Radix MMU", "address translation"),
    ),
    QueryExpectation(
        "Which page explains prefixed eight byte instructions?",
        4,
        ("Prefixed instructions", "eight byte"),
    ),
)


def evaluate(path: str, top_k: int) -> dict[str, object]:
    index = PdfRagIndex(path)
    metadata = index.build()
    results = []
    passed = 0
    for expectation in DEFAULT_EXPECTATIONS:
        hit = index.search(expectation.question, top_k=top_k, include_screenshots=False)[0]
        matched_terms = [term for term in expectation.expected_terms if term.lower() in hit.text_chunk.lower()]
        ok = hit.page_number == expectation.expected_page and len(matched_terms) == len(expectation.expected_terms)
        passed += int(ok)
        results.append(
            {
                "question": expectation.question,
                "expected_page": expectation.expected_page,
                "actual_page": hit.page_number,
                "score": hit.score,
                "matched_terms": matched_terms,
                "ok": ok,
                "excerpt": hit.text_chunk,
            }
        )
    return {"metadata": metadata, "passed": passed, "total": len(DEFAULT_EXPECTATIONS), "results": results}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run deterministic POWER ISA retrieval comparison queries.")
    parser.add_argument("path", help="Power ISA PDF path to evaluate")
    parser.add_argument("--top-k", type=int, default=1)
    args = parser.parse_args()
    report = evaluate(args.path, args.top_k)
    print(json.dumps(report, indent=2))
    if report["passed"] != report["total"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
