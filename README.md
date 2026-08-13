# POWER RAG MCP

A deliberately simple path-based stdio MCP server and CLI for RAG over PDF manuals. It indexes each PDF page as one record, retrieves the most relevant chunks, and returns relevant text chunks plus full-page screenshot paths. Screenshot base64 can be requested explicitly when the MCP/client needs inline image bytes.

## Branch name

The branch is `colpali-power-rag`: short, memorable, and specific to ColPali/POWER ISA retrieval work.

## What this does now

- **PDF to searchable page text**: every PDF page is indexed independently, then search returns only the most relevant chunk from each matched page.
- **Whole-page screenshots**: every indexed page gets a cached PNG screenshot. If PyMuPDF is unavailable, a placeholder PNG is written so the response format remains stable.
- **Relevant chunks + full screenshots**: search returns focused text chunks for readability and full-page screenshots so register bits/tables remain available visually.
- **Hard result cap**: results are capped at `6` pages by default to keep answers focused.
- **Optional header/footer crop**: screenshots are rendered with a small top/bottom crop by default to reduce repeated headers and footers.
- **No page-number guessing**: page numbers are stored during indexing as `page_index + 1`; retrieval ranks these already-numbered page records.
- **IBM Granite ready**: set `IBM_GRANITE_MODEL` to record the Granite model intended for a reranking/synthesis layer. The committed retriever remains deterministic BM25 so it works offline.

## Install on your system

```bash
git clone <your-repo-url>
cd karthik
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
```

For real PDF text extraction and rendered screenshots:

```bash
python -m pip install pymupdf pillow
```

For optional MCP/ColPali/NVIDIA experiments, install PyTorch using the CUDA wheel matching your driver, then:

```bash
python -m pip install -e '.[fastmcp,colpali]'
```

For IBM Granite integration metadata:

```bash
export IBM_GRANITE_MODEL=ibm-granite/granite-3.3-8b-instruct
```

## CLI usage

Return up to 6 relevant chunks with Markdown and screenshot paths:

```bash
power-rag /path/to/PowerISA.pdf "Where are the bits of the MSR register described?" --top-k 6
```

Include inline screenshot PNG base64 only when needed:

```bash
power-rag /path/to/PowerISA.pdf "What does addi do?" --include-screenshot-base64
```

## MCP stdio usage

```bash
power-rag-mcp /path/to/PowerISA.pdf --max-results 6
```

Tools:

- `rag_index_info`: returns page counts, cache path, backend, accelerator, and configured Granite model.
- `rag_search_pdf_pages`: accepts `question`, `top_k`, and `include_screenshot_base64`; returns matching text chunks plus full-page screenshot paths.

## Retrieval model and page numbers

The default retriever does **not** use an LLM to guess page numbers. It indexes each PDF page as a separate record, stores `page_number = page_index + 1`, ranks those page records with BM25, and returns the page number from the winning record.

This is intentionally reliable for manuals: the LLM or downstream client receives the focused matching text chunk plus the full-page screenshot for each hit, so tables, diagrams, and register bit fields stay attached to their original page without dumping every page as Markdown.

## Retrieval comparison check

Run deterministic POWER ISA-style queries against the bundled multi-page fixture and compare top retrieved pages with expected pages:

```bash
PYTHONPATH=src python scripts/evaluate_powerisa_queries.py tests/fixtures/openpower-mini.pdf
```

The check covers register bit-width wording, MSR bit fields, radix MMU translation, and prefixed instructions.

## OpenPOWER ISA smoke test

The helper below downloads a Power ISA PDF when the network allows access, then asks an instruction query:

```bash
PYTHONPATH=src scripts/openpower_smoke.sh
```
