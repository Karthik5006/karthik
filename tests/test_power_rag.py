from pathlib import Path

from power_rag.pdf_index import PdfRagIndex


def test_search_returns_relevant_page_and_image():
    pdf = Path(__file__).parent / "fixtures" / "openpower-mini.pdf"
    index = PdfRagIndex(pdf, cache_dir=pdf.parent / ".test_power_rag_cache")
    meta = index.build()
    hits = index.search("Where is radix MMU address translation described?", top_k=1, include_images=True)

    assert meta["pages"] == 4
    assert hits[0].page_number == 3
    assert "Radix MMU" in hits[0].text_excerpt
    assert Path(hits[0].image_path).exists()
    assert hits[0].image_base64
