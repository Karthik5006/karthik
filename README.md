# POWER RAG MCP

A path-based stdio MCP server and CLI for retrieval-augmented generation over PDF manuals. It targets x86 hosts, renders every PDF page as an image, retrieves relevant pages, and returns both text excerpts and page-image payloads so a multimodal model can inspect diagrams, tables, and scanned-like pages.

## Why this branch name?

The current branch is `colpali-power-rag`: short, memorable, and specific to ColPali-style POWER ISA PDF retrieval.

## Features

- **Path-based stdio MCP**: start the server with a PDF file or directory path and connect via MCP stdio.
- **PDF page retrieval**: each page is indexed independently so answers can cite exact page numbers.
- **Image retrieval**: pages are rendered to PNG and can be returned as base64 for multimodal consumers.
- **ColPali-ready design**: detects `colpali_engine` when installed and exposes a stable backend hook while shipping with a robust BM25 fallback.
- **x86/NVIDIA aware**: enables optimized in-process BM25 retrieval on x86 and TF32/FP16-friendly CUDA settings when PyTorch sees NVIDIA CUDA.

## Install

```bash
python -m pip install -e '.[dev]'
```

For a ColPali deployment, add the optional multimodal dependencies in an environment with the matching CUDA/PyTorch wheels:

```bash
python -m pip install -e '.[colpali,fastmcp]'
```

## System installation

From this repository root, create an environment and install the package:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
```

For better PDF text extraction and real rendered page PNGs, install PyMuPDF support:

```bash
python -m pip install pymupdf pillow
```

For the optional ColPali/NVIDIA stack, install PyTorch using the CUDA wheel that matches your driver, then install the optional package extras:

```bash
python -m pip install -e '.[colpali,fastmcp]'
```

After installation, run a quick local check:

```bash
power-rag tests/fixtures/openpower-mini.pdf "Where are MSR bit fields described?" --top-k 1
power-rag-mcp tests/fixtures/openpower-mini.pdf
```

## CLI usage

```bash
power-rag /path/to/pdfs "What does the Power ISA say about prefixed instructions?" --top-k 3
```

The response includes metadata, page numbers, text excerpts, rendered image paths, and base64 page images unless `--no-images` is set.

## MCP stdio usage

```bash
power-rag-mcp /path/to/pdfs
```

Available tools:

- `rag_index_info`: returns page counts, backend, cache path, and accelerator configuration.
- `rag_search_pdf_pages`: accepts `question`, `top_k`, and `include_images`, then returns matching PDF pages.

## Retrieval model and page numbers

The default retriever does **not** use an LLM to guess page numbers. It indexes each PDF page as a separate record, stores `page_number = page_index + 1`, ranks those page records with an in-process BM25 scorer, and returns the page number from the winning record. This is why page numbers are deterministic and auditable.

When PyMuPDF is installed, text and rendered page images come from PyMuPDF page objects. In constrained environments, the fallback parser extracts simple PDF page content streams and writes a small placeholder PNG so the API shape remains stable.

The package is ColPali-ready: if `colpali_engine` is installed, the backend metadata reports `colpali-ready+bm25-fallback`. The current committed retriever still uses BM25 ranking by default; a production ColPali deployment can plug multimodal embeddings into the same page-level index and MCP response shape.

## Retrieval comparison check

For a deterministic sanity check, run several POWER ISA-style queries against the bundled multi-page fixture and compare the top retrieved pages with expected pages:

```bash
PYTHONPATH=src python scripts/evaluate_powerisa_queries.py tests/fixtures/openpower-mini.pdf
```

The check covers register bit-width wording, MSR bit fields, radix MMU translation, and prefixed instructions.

## OpenPOWER ISA smoke test

The official OpenPOWER ISA page publishes Power ISA v3.1c with a 2024-05-26 download. Download that PDF from the OpenPOWER Foundation specifications page, then run:

```bash
python -m power_rag.cli ./PowerISA.pdf "What are prefixed instructions?" --top-k 3 --no-images
```

