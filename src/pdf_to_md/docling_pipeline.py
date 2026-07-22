"""Docling converter configuration for image-heavy engineering PDFs."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DoclingPipelineOptions:
    """High-signal Docling settings for technical PDFs with diagrams and boxes."""

    do_ocr: bool = True
    do_table_structure: bool = True
    do_cell_matching: bool = False
    generate_page_images: bool = False
    generate_picture_images: bool = True
    images_scale: float = 2.0


def build_pdf_converter(options: DoclingPipelineOptions | None = None):
    """Build a Docling PDF converter with OCR, table, and image extraction enabled."""

    opts = options or DoclingPipelineOptions()

    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    pipeline_options = PdfPipelineOptions()
    pipeline_options.do_ocr = opts.do_ocr
    pipeline_options.do_table_structure = opts.do_table_structure
    pipeline_options.generate_page_images = opts.generate_page_images
    pipeline_options.generate_picture_images = opts.generate_picture_images
    pipeline_options.images_scale = opts.images_scale

    if hasattr(pipeline_options, "table_structure_options"):
        pipeline_options.table_structure_options.do_cell_matching = opts.do_cell_matching

    return DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options),
        }
    )
