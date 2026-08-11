"""PDF indexing and retrieval with text plus rendered page-image artifacts."""
from __future__ import annotations

import base64
import hashlib
import json
import math
import re
import zlib
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .accelerator import AcceleratorConfig, detect_accelerator

_PLACEHOLDER_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGNgaGAAAAEEANbVP2UAAAAASUVORK5CYII="
)


@dataclass
class PageHit:
    pdf_path: str
    page_number: int
    score: float
    text_excerpt: str
    image_path: str
    image_base64: str | None = None


class PdfRagIndex:
    def __init__(self, root: str | Path, cache_dir: str | Path | None = None, render_dpi: int = 144):
        self.root = Path(root).expanduser().resolve()
        default_cache = (self.root.parent if self.root.suffix.lower() == ".pdf" else self.root) / ".power_rag_cache"
        self.cache_dir = Path(cache_dir or default_cache).resolve()
        self.render_dpi = render_dpi
        self.accelerator: AcceleratorConfig = detect_accelerator()
        self.pages: list[dict[str, Any]] = []
        self.doc_freq: dict[str, int] = {}
        self.backend = "bm25+page-images"
        try:
            import colpali_engine  # noqa: F401
            self.backend = "colpali-ready+bm25-fallback"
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
        return {"root": str(self.root), "cache_dir": str(self.cache_dir), "backend": self.backend, "pages": len(self.pages), "pdfs": len({p["pdf_path"] for p in self.pages}), "accelerator": asdict(self.accelerator)}

    def search(self, question: str, top_k: int = 5, include_images: bool = True) -> list[PageHit]:
        if not self.pages:
            self.build()
        query = _tokens(question)
        scored = sorted(((self._bm25(query, p), p) for p in self.pages), key=lambda x: x[0], reverse=True)[:top_k]
        hits: list[PageHit] = []
        for score, page in scored:
            image_b64 = base64.b64encode(Path(page["image_path"]).read_bytes()).decode("ascii") if include_images and Path(page["image_path"]).exists() else None
            hits.append(PageHit(page["pdf_path"], page["page_number"], float(score), self._excerpt(page["text"], question), page["image_path"], image_b64))
        return hits

    def _bm25(self, query: list[str], page: dict[str, Any]) -> float:
        if not query:
            return 0.0
        n = max(1, len(self.pages)); avgdl = sum(len(p["tokens"]) for p in self.pages) / n or 1
        counts = page["counts"]; dl = max(1, len(page["tokens"])); score = 0.0
        for term in query:
            tf = counts.get(term, 0)
            if not tf: continue
            idf = math.log(1 + (n - self.doc_freq.get(term, 0) + 0.5) / (self.doc_freq.get(term, 0) + 0.5))
            score += idf * (tf * 2.2) / (tf + 1.2 * (1 - 0.75 + 0.75 * dl / avgdl))
        return score

    def _index_pdf(self, pdf: Path) -> None:
        pages = _extract_pages(pdf)
        pdf_hash = hashlib.sha256(str(pdf).encode()).hexdigest()[:12]
        image_dir = self.cache_dir / "pages" / pdf_hash; image_dir.mkdir(parents=True, exist_ok=True)
        for i, text in enumerate(pages or [f"PDF page 1 from {pdf.name}"]):
            image_path = image_dir / f"page-{i+1:04d}.png"
            self._render_or_placeholder(pdf, i, image_path)
            toks = _tokens(text); counts = {t: toks.count(t) for t in set(toks)}
            self.pages.append({"pdf_path": str(pdf), "page_number": i + 1, "text": text.strip(), "tokens": toks, "counts": counts, "image_path": str(image_path)})

    def _render_or_placeholder(self, pdf: Path, page_index: int, image_path: Path) -> None:
        if image_path.exists(): return
        try:
            import fitz
            doc = fitz.open(pdf); pix = doc[page_index].get_pixmap(dpi=self.render_dpi, alpha=False); pix.save(image_path); return
        except Exception:
            image_path.write_bytes(_PLACEHOLDER_PNG)

    @staticmethod
    def _excerpt(text: str, question: str, width: int = 900) -> str:
        clean = " ".join(text.split())
        if len(clean) <= width: return clean
        terms = [t for t in _tokens(question) if len(t) > 3]; lower = clean.lower()
        pos = min((lower.find(t) for t in terms if lower.find(t) >= 0), default=0)
        return clean[max(0, pos - width // 3):max(0, pos - width // 3) + width]

    def save_manifest(self) -> Path:
        path = self.cache_dir / "manifest.json"; path.write_text(json.dumps({"metadata": self.metadata(), "pages": self.pages}, indent=2), encoding="utf-8"); return path


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_+-]{2,}", text.lower())


def _extract_pages(pdf: Path) -> list[str]:
    try:
        import fitz
        return [p.get_text("text").strip() for p in fitz.open(pdf)]
    except Exception:
        data = pdf.read_bytes()
        return _extract_pages_from_pdf_bytes(data)


def _extract_pages_from_pdf_bytes(data: bytes) -> list[str]:
    objects = {
        int(match.group(1)): match.group(2)
        for match in re.finditer(rb"(\d+)\s+0\s+obj(.*?)endobj", data, flags=re.S)
    }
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


def _text_from_content_streams(stream_objects) -> str:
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
    cleaned = [s[1:-1].replace(r"\(", "(").replace(r"\)", ")") for s in strings]
    return " ".join(cleaned).strip()
