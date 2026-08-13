from pathlib import Path

from power_rag.pdf_index import DEFAULT_MAX_RESULTS, PdfRagIndex


def test_search_returns_relevant_chunk_and_full_page_screenshot():
    pdf = Path(__file__).parent / "fixtures" / "openpower-mini.pdf"
    index = PdfRagIndex(pdf, cache_dir=pdf.parent / ".test_power_rag_cache")
    meta = index.build()
    hits = index.search("Where is radix MMU address translation described?", top_k=20, include_screenshots=True)

    assert meta["pages"] == 4
    assert len(hits) <= DEFAULT_MAX_RESULTS
    assert hits[0].page_number == 3
    assert "# openpower-mini.pdf — page 3" in hits[0].text_chunk
    assert "Radix MMU" in hits[0].text_chunk
    assert Path(hits[0].screenshot_path).exists()
    assert hits[0].screenshot_base64
