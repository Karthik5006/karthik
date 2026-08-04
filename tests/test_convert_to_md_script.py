import importlib.util
from pathlib import Path


def load_script_module():
    script_path = Path(__file__).resolve().parents[1] / "scripts" / "convert_to_md.py"
    spec = importlib.util.spec_from_file_location("convert_to_md", script_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_parser_describes_no_removal_and_embedded_images():
    module = load_script_module()
    help_text = module.build_parser().format_help()

    assert "embedded images" in help_text
    assert "headers, footers, page numbers" in help_text
    assert "removed" in help_text


def test_parser_exposes_mac_acceleration_options():
    module = load_script_module()
    parser = module.build_parser()
    args = parser.parse_args(
        ["input.pdf", "output.md", "--accelerator", "mps", "--num-threads", "4", "--profile"]
    )

    assert args.accelerator == "mps"
    assert args.num_threads == 4
    assert args.profile is True


def test_estimate_conversion_seconds_has_minimum(tmp_path):
    module = load_script_module()
    source = tmp_path / "small.pdf"
    source.write_bytes(b"pdf")

    assert module.estimate_conversion_seconds(source) == 5.0


def test_parser_exposes_progress_toggle():
    module = load_script_module()
    parser = module.build_parser()
    args = parser.parse_args(["input.pdf", "output.md", "--no-progress"])

    assert args.no_progress is True


def test_save_markdown_retries_without_traverse_pictures(tmp_path):
    module = load_script_module()
    calls = []

    class Document:
        def save_as_markdown(self, output_path, **kwargs):
            calls.append(kwargs)
            if "traverse_pictures" in kwargs:
                raise TypeError("unexpected keyword argument 'traverse_pictures'")
            output_path.write_text("ok", encoding="utf-8")

    output = tmp_path / "out.md"
    module._save_markdown_embedded(Document(), output, image_mode="embedded")

    assert calls == [
        {"image_mode": "embedded", "traverse_pictures": True},
        {"image_mode": "embedded"},
    ]
    assert output.read_text(encoding="utf-8") == "ok"


def test_parser_exposes_images_scale():
    module = load_script_module()
    parser = module.build_parser()
    args = parser.parse_args(["input.pdf", "output.md", "--images-scale", "0.5"])

    assert args.images_scale == 0.5


def test_output_summary_requires_written_file(tmp_path):
    module = load_script_module()
    missing = tmp_path / "missing.md"

    try:
        module._print_output_summary(missing)
    except FileNotFoundError as exc:
        assert "did not create output file" in str(exc)
    else:
        raise AssertionError("expected FileNotFoundError")
