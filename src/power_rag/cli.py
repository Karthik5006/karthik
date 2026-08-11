from __future__ import annotations

import argparse
import json
from .pdf_index import PdfRagIndex


def main() -> None:
    parser = argparse.ArgumentParser(description="Build/search a PDF RAG index with page-image retrieval.")
    parser.add_argument("path", help="PDF file or directory containing PDFs")
    parser.add_argument("question", nargs="?", help="Question to search for")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--no-images", action="store_true")
    args = parser.parse_args()
    index = PdfRagIndex(args.path)
    meta = index.build()
    if not args.question:
        print(json.dumps(meta, indent=2))
        return
    hits = [hit.__dict__ for hit in index.search(args.question, args.top_k, not args.no_images)]
    print(json.dumps({"metadata": meta, "hits": hits}, indent=2))

if __name__ == "__main__":
    main()
