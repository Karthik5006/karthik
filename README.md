# Single-file Markdown conversion with embedded images

This repository provides a single Python script that converts documents such as
PDF, DOCX, PPTX, XLSX, HTML, images, and other Docling-supported formats to one
portable Markdown file with images embedded directly in the Markdown.

The script **does not remove anything**. Headers, footers, page numbers, boxed
notes, diagrams, screenshots, tables, and other detected content are preserved as
Docling exports them.

## macOS installation

Install Python 3.10+ if needed:

```bash
brew install python
```

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements-mac.txt
```

If you do not use Homebrew, install Python 3.10+ from <https://www.python.org/>
and then run the same virtual environment commands.

## Usage

Convert any Docling-supported input to one Markdown file:

```bash
python scripts/convert_to_md.py input.pdf output.md
python scripts/convert_to_md.py input.docx output.md
python scripts/convert_to_md.py input.pptx output.md
```

Images are embedded in the Markdown as data URIs, so the output is a single file
that can be moved without a separate image folder.

## Notes for engineering documents

For systems-engineering files with many diagrams, boxes, and screenshots, this
single-file mode is the safest portable output. The tradeoff is file size: the
Markdown can become large because every image is embedded inline.

## Speed on Mac

Docling can use accelerator settings for the PDF pipeline. On Apple Silicon Macs,
try the Metal/MPS backend:

```bash
python scripts/convert_to_md.py input.pdf output.md --accelerator mps --num-threads 8 --profile
```

Use `--accelerator auto` to let Docling choose the best available device, or
`--accelerator cpu` if MPS causes compatibility issues for a specific file. The
`--profile` flag prints pipeline timing so you can compare CPU vs MPS on your own
documents. GPU acceleration mainly helps model-heavy PDF steps; DOCX/PPTX files
may be limited more by parsing and embedded media extraction than GPU compute.

To check whether PyTorch can see MPS on your Mac:

```bash
python -c "import torch; print(torch.backends.mps.is_available())"
```

## Progress bar and ETA

The script shows a Rich terminal progress bar while Docling is converting and
includes elapsed time plus an estimated time remaining. Docling's library API
currently exposes completion at the document-conversion level rather than exact
per-page callbacks, so the ETA is based on input file size and format while the
blocking conversion runs.

Disable it for logs or CI with:

```bash
python scripts/convert_to_md.py input.pdf output.md --no-progress
```
