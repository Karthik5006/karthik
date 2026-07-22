from pdf_to_md.docling_pipeline import DoclingPipelineOptions


def test_engineering_defaults_keep_visual_content():
    options = DoclingPipelineOptions()

    assert options.do_ocr is True
    assert options.do_table_structure is True
    assert options.generate_picture_images is True
    assert options.images_scale == 2.0
