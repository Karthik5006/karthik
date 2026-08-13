"""Path-based stdio MCP server for chunk-plus-screenshot PDF RAG.

Run: power-rag-mcp /path/to/pdf-or-directory
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from .pdf_index import DEFAULT_MAX_RESULTS, PdfRagIndex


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
                out = _result(req_id, {"tools": [{"name": "rag_search_pdf_pages", "description": "Return up to six relevant text chunks with full-page screenshot paths.", "inputSchema": {"type": "object", "properties": {"question": {"type": "string"}, "top_k": {"type": "integer", "default": DEFAULT_MAX_RESULTS, "maximum": DEFAULT_MAX_RESULTS}, "include_screenshot_base64": {"type": "boolean", "default": False}}, "required": ["question"]}}, {"name": "rag_index_info", "description": "Return index metadata and accelerator/model details.", "inputSchema": {"type": "object", "properties": {}}}]})
            elif method == "tools/call":
                params = req.get("params", {})
                name = params.get("name")
                args = params.get("arguments", {})
                if name == "rag_index_info":
                    payload = index.metadata()
                elif name == "rag_search_pdf_pages":
                    payload = [h.__dict__ for h in index.search(args["question"], int(args.get("top_k", DEFAULT_MAX_RESULTS)), bool(args.get("include_screenshot_base64", False)))]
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
    parser.add_argument("--render-dpi", type=int, default=180)
    parser.add_argument("--max-results", type=int, default=DEFAULT_MAX_RESULTS)
    args = parser.parse_args()
    serve(PdfRagIndex(args.path, args.cache_dir, args.render_dpi, args.max_results))


if __name__ == "__main__":
    main()
