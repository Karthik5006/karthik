# Benchmark-guided PDF tooling choices

For systems-engineering PDFs, do not treat "PDF to Markdown" and "visual RAG"
as one interchangeable tool choice. They solve different layers of the stack.

## Recommended stack

| Need | Best fit | Why |
| --- | --- | --- |
| Durable Markdown, tables, sections, citations, and extracted assets | Docling | Converts documents into a structured representation that can be cleaned, chunked, reviewed, and stored. |
| Searching visually rich pages with diagrams, boxes, schematics, charts, or scanned layouts | ColPali/ColQwen-style visual retrieval | Embeds page images directly, so retrieval can use layout and visual evidence that may never become clean text. |
| Highest-quality QA over technical corpora | Hybrid Docling + visual retrieval | Use Docling text/structure for answer context and ColPali-style page retrieval to find diagram-heavy evidence. |

## Benchmark takeaways

- Docling is the right default conversion layer when the deliverable is Markdown or
  structured text. Its technical report describes a PDF pipeline based on layout
  analysis and table-structure models, which is exactly what engineering PDFs need
  before chunking or review.
- ColPali is not a Markdown converter. It is a retrieval model for visually rich
  pages. Its benchmark contribution is visual document retrieval, where embedding
  screenshots/pages can outperform text-only retrieval pipelines on visual tasks.
- Recent RAG-oriented PDF benchmark work shows conversion quality matters, but the
  best downstream accuracy comes from combining conversion with hierarchy-aware
  chunking, metadata, and image descriptions rather than assuming the converter
  alone solves retrieval.

## Practical recommendation

Keep this CLI focused on Docling-based conversion, but use it as one part of a
hybrid ingestion pipeline:

1. Run `pdf-to-md` to produce clean Markdown plus referenced image assets.
2. Store Docling Markdown chunks with section/page metadata for text retrieval.
3. Index page images with a ColPali/ColQwen-style retriever for visual retrieval.
4. At query time, merge text hits and visual page hits, then pass both the
   relevant Markdown and page images/figures to a multimodal answer model.

That hybrid design is stronger for systems engineering than replacing Docling
with ColPali or replacing visual retrieval with Markdown alone.
