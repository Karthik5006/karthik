"""Detect and remove repeated PDF headers and footers from Markdown."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import fitz

_PAGE_NUMBER_RE = re.compile(r"\b(?:page\s*)?\d+(?:\s*/\s*\d+)?\b", re.IGNORECASE)
_NON_WORD_RE = re.compile(r"[^a-z0-9]+")


@dataclass(frozen=True)
class HeaderFooterOptions:
    """Options for repeated header and footer detection."""

    top_ratio: float = 0.10
    bottom_ratio: float = 0.10
    min_repeat_ratio: float = 0.50
    min_pages: int = 2


def normalize_line(text: str) -> str:
    """Normalize a line so repeated headers/footers match across page numbers."""

    without_numbers = _PAGE_NUMBER_RE.sub(" ", text.lower())
    normalized = _NON_WORD_RE.sub(" ", without_numbers).strip()
    return re.sub(r"\s+", " ", normalized)


def detect_repeated_marginal_lines(
    pdf_path: str | Path,
    options: HeaderFooterOptions | None = None,
) -> set[str]:
    """Return normalized top/bottom lines that repeat across pages in a PDF."""

    opts = options or HeaderFooterOptions()
    import fitz

    document = fitz.open(pdf_path)
    try:
        if document.page_count < opts.min_pages:
            return set()

        candidates: Counter[str] = Counter()
        for page in document:
            page_height = page.rect.height
            top_limit = page_height * opts.top_ratio
            bottom_limit = page_height * (1 - opts.bottom_ratio)
            seen_on_page: set[str] = set()

            for line in _extract_lines(page):
                if line["bottom"] <= top_limit or line["top"] >= bottom_limit:
                    normalized = normalize_line(line["text"])
                    if normalized:
                        seen_on_page.add(normalized)

            candidates.update(seen_on_page)

        minimum_repeats = max(opts.min_pages, int(document.page_count * opts.min_repeat_ratio + 0.999))
        return {line for line, count in candidates.items() if count >= minimum_repeats}
    finally:
        document.close()


def remove_repeated_marginal_lines(markdown: str, repeated_lines: set[str]) -> str:
    """Remove Markdown lines whose normalized text matches repeated margins."""

    if not repeated_lines:
        return markdown

    kept_lines = []
    for line in markdown.splitlines():
        normalized = normalize_line(_strip_markdown_markup(line))
        if normalized and normalized in repeated_lines:
            continue
        kept_lines.append(line)

    return "\n".join(kept_lines).strip() + "\n"


def _extract_lines(page: "fitz.Page") -> list[dict[str, float | str]]:
    lines: list[dict[str, float | str]] = []
    page_dict = page.get_text("dict")
    for block in page_dict.get("blocks", []):
        for line in block.get("lines", []):
            spans = line.get("spans", [])
            text = " ".join(span.get("text", "").strip() for span in spans).strip()
            if not text:
                continue
            x0, y0, x1, y1 = line["bbox"]
            lines.append({"text": text, "top": y0, "bottom": y1, "left": x0, "right": x1})
    return lines


def _strip_markdown_markup(line: str) -> str:
    stripped = line.strip()
    stripped = re.sub(r"^#{1,6}\s+", "", stripped)
    stripped = re.sub(r"^[*>\-+]+\s*", "", stripped)
    return stripped.strip("`*_ ")
