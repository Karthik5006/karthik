"""Simple page-level PDF RAG: relevant text chunks + whole page screenshots."""
from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import re
import zlib
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable

from .accelerator import AcceleratorConfig, detect_accelerator

DEFAULT_MAX_RESULTS = 6
_PLACEHOLDER_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGNgaGAAAAEEANbVP2UAAAAASUVORK5CYII="
)


@dataclass(frozen=True)
class PageHit:
    pdf_path: str
    page_number: int
    score: float
    text_chunk: str
    screenshot_path: str
    screenshot_base64: str | None = None


class PdfRagIndex:
    """Indexes every PDF page as one retrievable document and returns focused chunks.

    Page numbers are exact because they are stored at indexing time as
    one-based PDF page positions. Retrieval only ranks already-numbered pages.
    """

    def __init__(
        self,
        root: str | Path,
        cache_dir: str | Path | None = None,
        render_dpi: int = 180,
        max_results: int = DEFAULT_MAX_RESULTS,
        crop_header_footer_pct: float = 0.04,
    ):
        self.root = Path(root).expanduser().resolve()
        default_cache = (self.root.parent if self.root.suffix.lower() == ".pdf" else self.root) / ".power_rag_cache"
        self.cache_dir = Path(cache_dir or default_cache).resolve()
        self.render_dpi = render_dpi
        self.max_results = max(1, max_results)
        self.crop_header_footer_pct = max(0.0, min(0.20, crop_header_footer_pct))
        self.accelerator: AcceleratorConfig = detect_accelerator()
        self.pages: list[dict[str, Any]] = []
        self.doc_freq: dict[str, int] = {}
        self.backend = "bm25-relevant-chunks+full-page-screenshots"
        if os.getenv("IBM_GRANITE_MODEL"):
            self.backend += "+granite-rerank-ready"
        try:
            import colpali_engine  # noqa: F401
            self.backend += "+colpali-ready"
        except ImportError:
            pass

    def build(self) -> dict[str, Any]:
        if not self.root.exists():
            raise FileNotFoundError(f"RAG root does not exist: {self.root}")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        pdfs = [self.root] if self.root.is_file() else sorted(self.root.rglob("*.pdf"))
        self.pages = []
        for pdf in pdfs:
            self._index_pdf(pdf.resolve())
        self.doc_freq = {}
        for page in self.pages:
            for token in set(page["tokens"]):
                self.doc_freq[token] = self.doc_freq.get(token, 0) + 1
        return self.metadata()

    def metadata(self) -> dict[str, Any]:
        return {
            "root": str(self.root),
            "cache_dir": str(self.cache_dir),
            "backend": self.backend,
            "max_results": self.max_results,
            "pages": len(self.pages),
            "pdfs": len({p["pdf_path"] for p in self.pages}),
            "accelerator": asdict(self.accelerator),
            "granite_model": os.getenv("IBM_GRANITE_MODEL"),
        }

    def search(self, question: str, top_k: int | None = None, include_screenshots: bool = False) -> list[PageHit]:
        if not self.pages:
            self.build()
        limit = min(max(1, top_k or self.max_results), self.max_results)
        query = _tokens(question)
        scored = sorted(((self._bm25(query, p), p) for p in self.pages), key=lambda item: item[0], reverse=True)[:limit]
        hits: list[PageHit] = []
        for score, page in scored:
            screenshot_b64 = None
            screenshot_path = Path(page["screenshot_path"])
            if include_screenshots and screenshot_path.exists():
                screenshot_b64 = base64.b64encode(screenshot_path.read_bytes()).decode("ascii")
            hits.append(
                PageHit(
                    pdf_path=page["pdf_path"],
                    page_number=page["page_number"],
                    score=float(score),
                    text_chunk=_relevant_chunk(page["page_markdown"], question),
                    screenshot_path=str(screenshot_path),
                    screenshot_base64=screenshot_b64,
                )
            )
        return hits

    def _bm25(self, query: list[str], page: dict[str, Any]) -> float:
        if not query:
            return 0.0
        n = max(1, len(self.pages))
        avgdl = sum(len(p["tokens"]) for p in self.pages) / n or 1
        counts = page["counts"]
        dl = max(1, len(page["tokens"]))
        score = 0.0
        for term in query:
            tf = counts.get(term, 0)
            if not tf:
                continue
            df = self.doc_freq.get(term, 0)
            idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
            score += idf * (tf * 2.2) / (tf + 1.2 * (1 - 0.75 + 0.75 * dl / avgdl))
        return score

    def _index_pdf(self, pdf: Path) -> None:
        pages = _extract_pages(pdf)
        pdf_hash = hashlib.sha256(str(pdf).encode()).hexdigest()[:12]
        screenshot_dir = self.cache_dir / "screenshots" / pdf_hash
        screenshot_dir.mkdir(parents=True, exist_ok=True)
        for page_index, text in enumerate(pages or [f"PDF page 1 from {pdf.name}"]):
            page_number = page_index + 1
            screenshot_path = screenshot_dir / f"page-{page_number:04d}.png"
            self._render_screenshot_or_placeholder(pdf, page_index, screenshot_path)
            page_markdown = _page_to_markdown(pdf.name, page_number, text)
            tokens = _tokens(page_markdown)
            counts = {token: tokens.count(token) for token in set(tokens)}
            self.pages.append(
                {
                    "pdf_path": str(pdf),
                    "page_number": page_number,
                    "page_markdown": page_markdown,
                    "tokens": tokens,
                    "counts": counts,
                    "screenshot_path": str(screenshot_path),
                }
            )

    def _render_screenshot_or_placeholder(self, pdf: Path, page_index: int, screenshot_path: Path) -> None:
        if screenshot_path.exists():
            return
        try:
            import fitz

            doc = fitz.open(pdf)
            page = doc[page_index]
            clip = None
            if self.crop_header_footer_pct:
                rect = page.rect
                crop = rect.height * self.crop_header_footer_pct
                clip = fitz.Rect(rect.x0, rect.y0 + crop, rect.x1, rect.y1 - crop)
            pix = page.get_pixmap(dpi=self.render_dpi, alpha=False, clip=clip)
            pix.save(screenshot_path)
        except Exception:
            screenshot_path.write_bytes(_PLACEHOLDER_PNG)

    def save_manifest(self) -> Path:
        path = self.cache_dir / "manifest.json"
        path.write_text(json.dumps({"metadata": self.metadata(), "pages": self.pages}, indent=2), encoding="utf-8")
        return path


def _page_to_markdown(pdf_name: str, page_number: int, text: str) -> str:
    body = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    return f"# {pdf_name} — page {page_number}\n\n{body}".strip()


def _relevant_chunk(page_markdown: str, question: str, width: int = 1200) -> str:
    clean = " ".join(page_markdown.split())
    if len(clean) <= width:
        return clean
    terms = [token for token in _tokens(question) if len(token) > 3]
    lower = clean.lower()
    positions = [lower.find(term) for term in terms if lower.find(term) >= 0]
    center = min(positions) if positions else 0
    start = max(0, center - width // 3)
    chunk = clean[start : start + width]
    prefix = "…" if start > 0 else ""
    suffix = "…" if start + width < len(clean) else ""
    return f"{prefix}{chunk}{suffix}"


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_+-]{2,}", text.lower())


def _extract_pages(pdf: Path) -> list[str]:
    try:
        import fitz

        return [page.get_text("text").strip() for page in fitz.open(pdf)]
    except Exception:
        return _extract_pages_from_pdf_bytes(pdf.read_bytes())


def _extract_pages_from_pdf_bytes(data: bytes) -> list[str]:
    objects = {int(match.group(1)): match.group(2) for match in re.finditer(rb"(\d+)\s+0\s+obj(.*?)endobj", data, flags=re.S)}
    page_texts: list[str] = []
    for obj_id in sorted(objects):
        obj = objects[obj_id]
        if not re.search(rb"/Type\s*/Page\b", obj) or re.search(rb"/Type\s*/Pages\b", obj):
            continue
        array_match = re.search(rb"/Contents\s*\[(.*?)\]", obj, flags=re.S)
        if array_match:
            content_ids = [int(cid) for cid in re.findall(rb"(\d+)\s+0\s+R", array_match.group(1))]
        else:
            ref_match = re.search(rb"/Contents\s+(\d+)\s+0\s+R", obj)
            content_ids = [int(ref_match.group(1))] if ref_match else []
        page_texts.append(_text_from_content_streams(objects.get(cid, b"") for cid in content_ids))
    if page_texts:
        return page_texts
    return [_text_from_content_streams(re.findall(rb"stream\r?\n(.*?)\r?\nendstream", data, flags=re.S))]


def _text_from_content_streams(stream_objects: Iterable[bytes]) -> str:
    chunks: list[bytes] = []
    for stream_object in stream_objects:
        stream_match = re.search(rb"stream\r?\n(.*?)\r?\nendstream", stream_object, flags=re.S)
        stream = stream_match.group(1) if stream_match else stream_object
        try:
            chunks.append(zlib.decompress(stream))
        except Exception:
            chunks.append(stream)
    text = b"\n".join(chunks).decode("latin-1", errors="ignore")
    strings = re.findall(r"\((?:\\.|[^()])*\)", text)
    return " ".join(s[1:-1].replace(r"\(", "(").replace(r"\)", ")") for s in strings).strip()
