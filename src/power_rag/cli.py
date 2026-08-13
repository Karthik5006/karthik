from __future__ import annotations

import argparse
import json

from .pdf_index import DEFAULT_MAX_RESULTS, PdfRagIndex


def main() -> None:
    parser = argparse.ArgumentParser(description="Retrieve relevant PDF text chunks plus full-page screenshots.")
    parser.add_argument("path", help="PDF file or directory containing PDFs")
    parser.add_argument("question", nargs="?", help="Question to search for")
    parser.add_argument("--top-k", type=int, default=DEFAULT_MAX_RESULTS, help=f"Maximum pages to return, capped at {DEFAULT_MAX_RESULTS}")
    parser.add_argument("--include-screenshot-base64", action="store_true", help="Embed screenshot PNG bytes as base64 in JSON output")
    parser.add_argument("--render-dpi", type=int, default=180)
    args = parser.parse_args()
    index = PdfRagIndex(args.path, render_dpi=args.render_dpi)
    metadata = index.build()
    if not args.question:
        print(json.dumps(metadata, indent=2))
        return
    hits = [hit.__dict__ for hit in index.search(args.question, args.top_k, args.include_screenshot_base64)]
    print(json.dumps({"metadata": metadata, "hits": hits}, indent=2))


if __name__ == "__main__":
    main()
