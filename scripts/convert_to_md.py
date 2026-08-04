#!/usr/bin/env python3
"""Convert Docling-supported files to one Markdown file with embedded images.

This script intentionally does not remove headers, footers, page numbers, or any
other detected content. It exports Markdown with images embedded as data URIs so
the output is a single portable `.md` file.
"""

from __future__ import annotations

import argparse
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


SUPPORTED_EXAMPLES = "PDF, DOCX, PPTX, XLSX, HTML, images, and other Docling-supported formats"
ACCELERATOR_DEVICES = ("auto", "mps", "cpu", "cuda")


def convert_to_single_markdown(
    input_path: Path,
    output_path: Path,
    accelerator: str = "auto",
    num_threads: int = 8,
    profile: bool = False,
    progress: bool = True,
    images_scale: float = 1.0,
) -> None:
    """Convert an input document to one Markdown file with embedded images."""

    if not input_path.exists():
        raise FileNotFoundError(f"Input file does not exist: {input_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    from docling_core.types.doc import ImageRefMode

    converter = build_converter(
        accelerator=accelerator,
        num_threads=num_threads,
        profile=profile,
        images_scale=images_scale,
    )
    result = _convert_with_progress(converter, input_path, progress=progress)
    _save_markdown_embedded(result.document, output_path, ImageRefMode.EMBEDDED)
    _print_output_summary(output_path)

    if profile and "pipeline_total" in result.timings:
        timings = result.timings["pipeline_total"].times
        if timings:
            print(f"Conversion seconds: {timings[-1]:.2f}")


def _convert_with_progress(converter, input_path: Path, progress: bool):
    if not progress:
        return converter.convert(input_path)

    from rich.progress import (
        BarColumn,
        Progress,
        SpinnerColumn,
        TextColumn,
        TimeElapsedColumn,
        TimeRemainingColumn,
    )

    estimated_seconds = estimate_conversion_seconds(input_path)
    with Progress(
        SpinnerColumn(),
        TextColumn("[bold cyan]Docling converting[/] {task.fields[file]}"),
        BarColumn(bar_width=None),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        TextColumn("ETA"),
        TimeRemainingColumn(),
    ) as progress_bar:
        task_id = progress_bar.add_task(
            "convert",
            total=estimated_seconds,
            file=input_path.name,
        )
        started = time.monotonic()
        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(converter.convert, input_path)
            while not future.done():
                elapsed = time.monotonic() - started
                progress_bar.update(task_id, completed=min(elapsed, estimated_seconds * 0.95))
                time.sleep(0.2)
            progress_bar.update(task_id, completed=estimated_seconds)
            return future.result()


def _save_markdown_embedded(document, output_path: Path, image_mode) -> None:
    """Save embedded-image Markdown across Docling/Core versions.

    Some installed Docling/Core versions do not accept the newer
    ``traverse_pictures`` keyword on ``save_as_markdown``. Retry without it so a
    long conversion does not fail at the final write step.
    """

    try:
        document.save_as_markdown(
            output_path,
            image_mode=image_mode,
            traverse_pictures=True,
        )
    except TypeError as exc:
        if "traverse_pictures" not in str(exc):
            raise
        document.save_as_markdown(
            output_path,
            image_mode=image_mode,
        )


def _print_output_summary(output_path: Path) -> None:
    if not output_path.exists():
        raise FileNotFoundError(f"Markdown export did not create output file: {output_path}")

    size_mb = output_path.stat().st_size / (1024 * 1024)
    print(f"Wrote {output_path.resolve()} ({size_mb:.1f} MB)")
    if size_mb > 500:
        print(
            "Note: this embedded-image Markdown file is very large. "
            "Some macOS preview/editor apps may fail to open it; use a code editor "
            "or rerun with a lower --images-scale value."
        )


def estimate_conversion_seconds(input_path: Path) -> float:
    """Estimate conversion duration for the progress bar from file size.

    Docling's public converter API currently reports document-level completion,
    not per-page progress, so this estimate gives users visible liveness and ETA
    while the blocking conversion call runs.
    """

    size_mb = max(input_path.stat().st_size / (1024 * 1024), 0.1)
    suffix = input_path.suffix.lower()
    seconds_per_mb = {
        ".pdf": 6.0,
        ".pptx": 3.0,
        ".docx": 2.0,
        ".xlsx": 2.5,
        ".html": 1.0,
    }.get(suffix, 4.0)
    return max(5.0, min(15 * 60.0, size_mb * seconds_per_mb))


def build_converter(
    accelerator: str = "auto",
    num_threads: int = 8,
    profile: bool = False,
    images_scale: float = 1.0,
):
    """Build a Docling converter with PDF accelerator settings.

    On Apple Silicon Macs, use ``--accelerator mps`` to request the Metal-backed
    PyTorch MPS device. ``auto`` lets Docling choose the best available device.
    """

    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import (
        AcceleratorDevice,
        AcceleratorOptions,
        PdfPipelineOptions,
    )
    from docling.datamodel.settings import settings
    from docling.document_converter import DocumentConverter, PdfFormatOption

    if profile:
        settings.debug.profile_pipeline_timings = True

    device = _accelerator_device(accelerator, AcceleratorDevice)
    pipeline_options = PdfPipelineOptions()
    pipeline_options.accelerator_options = AcceleratorOptions(num_threads=num_threads, device=device)
    pipeline_options.generate_picture_images = True
    pipeline_options.images_scale = images_scale

    return DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options),
        }
    )


def _accelerator_device(accelerator: str, accelerator_device_enum):
    normalized = accelerator.lower()
    if normalized == "auto":
        return accelerator_device_enum.AUTO
    if normalized == "mps":
        return accelerator_device_enum.MPS
    if normalized == "cpu":
        return accelerator_device_enum.CPU
    if normalized == "cuda":
        return accelerator_device_enum.CUDA
    return accelerator


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Convert a document to a single Markdown file with embedded images. "
            "No headers, footers, page numbers, or other content are removed."
        ),
    )
    parser.add_argument("input", type=Path, help=f"Input file ({SUPPORTED_EXAMPLES}).")
    parser.add_argument("output", type=Path, help="Output Markdown file, for example output.md.")
    parser.add_argument(
        "--accelerator",
        choices=ACCELERATOR_DEVICES,
        default="auto",
        help="Docling accelerator for PDF model steps. Use mps on Apple Silicon Macs; auto is the default.",
    )
    parser.add_argument(
        "--num-threads",
        type=int,
        default=8,
        help="CPU worker threads used by Docling accelerator options.",
    )
    parser.add_argument(
        "--profile",
        action="store_true",
        help="Print Docling pipeline timing information after conversion.",
    )
    parser.add_argument(
        "--images-scale",
        type=float,
        default=1.0,
        help="Scale for generated PDF images before embedding. Lower values make huge Markdown files easier to open.",
    )
    parser.add_argument(
        "--no-progress",
        action="store_true",
        help="Disable the Rich progress bar and ETA display.",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    convert_to_single_markdown(
        args.input,
        args.output,
        accelerator=args.accelerator,
        num_threads=args.num_threads,
        profile=args.profile,
        progress=not args.no_progress,
        images_scale=args.images_scale,
    )


if __name__ == "__main__":
    main()
