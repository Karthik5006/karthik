"""Command line interface for converting PDFs to Markdown with Docling."""

from __future__ import annotations

import argparse
from pathlib import Path

from pdf_to_md.docling_pipeline import DoclingPipelineOptions, build_pdf_converter
from pdf_to_md.header_footer import (
    HeaderFooterOptions,
    detect_repeated_marginal_lines,
    remove_repeated_marginal_lines,
)


def convert_pdf_to_markdown(
    input_pdf: Path,
    output_markdown: Path,
    options: HeaderFooterOptions | None = None,
    pipeline_options: DoclingPipelineOptions | None = None,
    image_mode: str = "placeholder",
    traverse_pictures: bool = True,
) -> None:
    """Convert a PDF to Markdown and remove repeated headers/footers."""

    output_markdown.parent.mkdir(parents=True, exist_ok=True)
    converter = build_pdf_converter(pipeline_options)
    result = converter.convert(input_pdf)
    markdown = _export_markdown(result.document, output_markdown, image_mode, traverse_pictures)
    repeated_lines = detect_repeated_marginal_lines(input_pdf, options)
    cleaned_markdown = remove_repeated_marginal_lines(markdown, repeated_lines)
    output_markdown.write_text(cleaned_markdown, encoding="utf-8")


def _export_markdown(document, output_markdown: Path, image_mode: str, traverse_pictures: bool) -> str:
    if image_mode == "placeholder":
        return document.export_to_markdown(traverse_pictures=traverse_pictures)

    from docling_core.types.doc import ImageRefMode

    mode = ImageRefMode.REFERENCED if image_mode == "referenced" else ImageRefMode.EMBEDDED
    document.save_as_markdown(output_markdown, image_mode=mode, traverse_pictures=traverse_pictures)
    return output_markdown.read_text(encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Convert a PDF to Markdown with repeated headers/footers removed.")
    parser.add_argument("input_pdf", type=Path, help="PDF file to convert.")
    parser.add_argument("output_markdown", type=Path, help="Markdown file to write.")
    parser.add_argument("--top-ratio", type=float, default=0.10, help="Top page band considered for headers.")
    parser.add_argument("--bottom-ratio", type=float, default=0.10, help="Bottom page band considered for footers.")
    parser.add_argument("--min-repeat-ratio", type=float, default=0.50, help="Fraction of pages a line must appear on.")
    parser.add_argument(
        "--image-mode",
        choices=("placeholder", "referenced", "embedded"),
        default="referenced",
        help="How images and diagram boxes should appear in Markdown.",
    )
    parser.add_argument(
        "--images-scale",
        type=float,
        default=2.0,
        help="Render scale for extracted page/picture images; 2.0 is a good engineering-doc default.",
    )
    parser.add_argument("--no-ocr", action="store_true", help="Disable OCR for scanned/image-only pages.")
    parser.add_argument("--page-images", action="store_true", help="Also preserve full page images for audit/debugging.")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    options = HeaderFooterOptions(
        top_ratio=args.top_ratio,
        bottom_ratio=args.bottom_ratio,
        min_repeat_ratio=args.min_repeat_ratio,
    )
    pipeline_options = DoclingPipelineOptions(
        do_ocr=not args.no_ocr,
        generate_page_images=args.page_images,
        images_scale=args.images_scale,
    )
    convert_pdf_to_markdown(
        args.input_pdf,
        args.output_markdown,
        options,
        pipeline_options,
        image_mode=args.image_mode,
    )


if __name__ == "__main__":
    main()
