# PDF to Markdown with Docling

This project provides a small Python CLI that converts PDFs to Markdown with
[Docling](https://github.com/docling-project/docling) and removes repeated
headers and footers across every document.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Usage

```bash
pdf-to-md input.pdf output.md
```

Tune repeated header/footer detection when needed:

```bash
pdf-to-md input.pdf output.md --top-ratio 0.12 --bottom-ratio 0.12 --min-repeat-ratio 0.5
```

## How header/footer removal works

PDF headers and footers are layout elements, not semantic fields, so no converter
can remove them perfectly for every possible PDF without using position and
repetition heuristics. This CLI uses a document-agnostic approach:

1. Extract words with their page coordinates using PyMuPDF.
2. Build candidate lines from the top and bottom page bands.
3. Normalize each candidate by removing page numbers and punctuation noise.
4. Treat candidates that repeat on enough pages as headers or footers.
5. Remove those repeated lines from Docling's exported Markdown.

This removes running titles, dates, document IDs, page numbers, and similar
repeated content while preserving ordinary body content.

## Recommended setup for systems-engineering PDFs

For image-heavy systems-engineering documents with diagrams, callouts, boxed
notes, scanned pages, and tables, use Docling rather than plain text extractors.
The CLI now enables the important Docling PDF pipeline features by default:

- OCR for scanned or image-only pages.
- Table structure recognition for tabular engineering data.
- Picture extraction at `--images-scale 2.0` so diagrams and boxed figures can be
  referenced from Markdown instead of being reduced to `<!-- image -->`.
- `traverse_pictures=True` during Markdown export so OCR text nested under large
  picture regions is still emitted.

Recommended command:

```bash
pdf-to-md system-design.pdf system-design.md --image-mode referenced --images-scale 2.0
```

Use `--image-mode embedded` when the Markdown must be a single portable file, or
`--page-images` when you also need full-page renderings for QA/auditing.

## Tool choice: Docling vs ColPali

No single tool wins every benchmark because Docling and ColPali-style models sit
at different layers:

- Use Docling when you need Markdown, hierarchy, tables, and extracted images.
- Use ColPali/ColQwen-style visual retrieval when questions depend on diagrams,
  boxed callouts, schematics, charts, page layout, or scanned visual evidence.
- For systems-engineering corpora, the strongest design is hybrid: Docling for
  conversion plus visual page retrieval for diagram-heavy queries. See
  `docs_tooling.md` for the benchmark-guided recommendation.
