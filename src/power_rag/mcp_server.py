"""Path-based stdio MCP server for PDF RAG.

Run: power-rag-mcp /path/to/pdf-or-directory
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from .pdf_index import PdfRagIndex


def _result(req_id: Any, payload: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": payload}


def _error(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def serve(index: PdfRagIndex) -> None:
    index.build()
    for line in sys.stdin:
        req = json.loads(line)
        method = req.get("method")
        req_id = req.get("id")
        try:
            if method == "initialize":
                out = _result(req_id, {"protocolVersion": "2024-11-05", "serverInfo": {"name": "power-rag-mcp", "version": "0.1.0"}, "capabilities": {"tools": {}}})
            elif method == "tools/list":
                out = _result(req_id, {"tools": [{"name": "rag_search_pdf_pages", "description": "Retrieve relevant PDF pages with text excerpts and rendered page images.", "inputSchema": {"type": "object", "properties": {"question": {"type": "string"}, "top_k": {"type": "integer", "default": 5}, "include_images": {"type": "boolean", "default": True}}, "required": ["question"]}}, {"name": "rag_index_info", "description": "Return index metadata and accelerator details.", "inputSchema": {"type": "object", "properties": {}}}]})
            elif method == "tools/call":
                params = req.get("params", {})
                name = params.get("name")
                args = params.get("arguments", {})
                if name == "rag_index_info":
                    payload = index.metadata()
                elif name == "rag_search_pdf_pages":
                    payload = [h.__dict__ for h in index.search(args["question"], int(args.get("top_k", 5)), bool(args.get("include_images", True)))]
                else:
                    raise ValueError(f"unknown tool: {name}")
                out = _result(req_id, {"content": [{"type": "text", "text": json.dumps(payload)}]})
            else:
                out = _error(req_id, -32601, f"unknown method: {method}")
        except Exception as exc:
            out = _error(req_id, -32000, str(exc))
        sys.stdout.write(json.dumps(out) + "\n")
        sys.stdout.flush()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("path", help="PDF file or directory to index")
    parser.add_argument("--cache-dir")
    parser.add_argument("--render-dpi", type=int, default=144)
    args = parser.parse_args()
    serve(PdfRagIndex(args.path, args.cache_dir, args.render_dpi))

if __name__ == "__main__":
    main()
