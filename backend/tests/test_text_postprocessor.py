import pytest
from app.services.text_postprocessor import (
    clean_answer_postprocess,
    heal_streaming_markdown,
    normalize_markdown_text,
)


def test_normalizer_bullets_and_spacing():
    # • bullets and * bullets converted to -
    raw = "• Item one\n* Item two\n  • Nested item"
    expected = "- Item one\n- Item two\n  - Nested item"
    assert normalize_markdown_text(raw) == expected

    # Fix **text ** spacing
    raw_bold = "Here is **bold text ** followed by regular text."
    assert normalize_markdown_text(raw_bold) == "Here is **bold text** followed by regular text."

    # Collapse 3+ newlines
    raw_newlines = "Para 1\n\n\n\nPara 2"
    assert normalize_markdown_text(raw_newlines) == "Para 1\n\nPara 2"

    # Ensure blank line before headings
    raw_heading = "Intro paragraph\n## Section Title\nText."
    assert normalize_markdown_text(raw_heading) == "Intro paragraph\n\n## Section Title\nText."


def test_leak_phrases_stripped():
    raw = (
        "Based on the web search results provided, Adele released Hello in 2015. "
        "According to the documents provided, gradient descent is an optimization algorithm."
    )
    cleaned, _ = clean_answer_postprocess(raw, available_citations=[])
    assert "web search results provided" not in cleaned.lower()
    assert "according to the documents provided" not in cleaned.lower()
    assert "Adele released Hello in 2015." in cleaned
    assert "gradient descent is an optimization algorithm." in cleaned


def test_raw_web_urls_stripped():
    raw = (
        "Hello is a magazine [Web: https://en.wikipedia.org/wiki/Hello_(magazine)] "
        "and also a song [https://en.wikipedia.org/wiki/Hello_(Adele_song)]."
    )
    cleaned, _ = clean_answer_postprocess(raw, available_citations=[])
    assert "[Web:" not in cleaned
    assert "https://en.wikipedia.org" not in cleaned


def test_citation_markers_validated():
    raw = "Fact A [1]. Fact B [2]. Fact C [99]."
    cites = [
        {"id": "c1", "label": "Source 1", "source_type": "pdf"},
        {"id": "c2", "label": "Source 2", "source_type": "youtube"},
    ]
    cleaned, used = clean_answer_postprocess(raw, available_citations=cites)
    assert "[1]" in cleaned
    assert "[2]" in cleaned
    # Marker [99] must be dropped because it is out of range
    assert "[99]" not in cleaned
    assert len(used) == 2
    assert used[0]["id"] == "c1"
    assert used[1]["id"] == "c2"


def test_chitchat_drops_all_citations():
    raw = "Hello! How can I help you today? [1] [Web: https://test.com]"
    cites = [{"id": "c1", "label": "Source 1", "source_type": "pdf"}]
    cleaned, used = clean_answer_postprocess(raw, available_citations=cites, is_chitchat=True)
    assert "[1]" not in cleaned
    assert "[Web:" not in cleaned
    assert len(used) == 0
    assert "Hello! How can I help you today?" in cleaned


def test_streaming_healer():
    # Incomplete code block
    inc_code = "Here is code:\n```python\nprint('hello')"
    healed_code = heal_streaming_markdown(inc_code)
    assert healed_code.endswith("\n```")

    # Incomplete bold
    inc_bold = "This is **bold concept"
    assert heal_streaming_markdown(inc_bold) == "This is **bold concept**"

    # Incomplete inline backtick
    inc_tick = "Call `getUserData("
    assert heal_streaming_markdown(inc_tick) == "Call `getUserData(`"
