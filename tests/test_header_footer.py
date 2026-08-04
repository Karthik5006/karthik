from pdf_to_md.header_footer import normalize_line, remove_repeated_marginal_lines


def test_normalize_line_ignores_page_numbers():
    assert normalize_line("Confidential Report - Page 1 of 10") == normalize_line(
        "Confidential Report - Page 2 of 10"
    )


def test_remove_repeated_marginal_lines_removes_markdown_headers():
    repeated = {normalize_line("Confidential Report")}
    markdown = "# Confidential Report\n\nBody content\n\nConfidential Report\n"

    assert remove_repeated_marginal_lines(markdown, repeated) == "Body content\n"
