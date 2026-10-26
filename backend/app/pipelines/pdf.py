from pathlib import Path
from typing import Any

from app.core.logging import get_logger

logger = get_logger(__name__)


def extract_pdf_pages(pdf_path: Path) -> list[dict[str, Any]]:
    """
    Extracts text per page from a local PDF file using pypdf.
    Returns: [{"page_number": 1, "text": "...", "char_count": 1200}, ...]
    """
    import pypdf

    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF file not found at {pdf_path}")

    pages_data: list[dict[str, Any]] = []
    reader = pypdf.PdfReader(str(pdf_path))
    total_pages = len(reader.pages)

    logger.info("Extracting %d pages from %s", total_pages, pdf_path.name)
    total_chars = 0

    for idx, page in enumerate(reader.pages, start=1):
        try:
            page_text = page.extract_text() or ""
            # Clean up extra whitespace and null bytes
            page_text = page_text.replace("\x00", "").strip()
            total_chars += len(page_text)
            pages_data.append(
                {
                    "page_number": idx,
                    "text": page_text,
                    "char_count": len(page_text),
                }
            )
        except Exception as e:
            logger.warning("Error extracting text from page %d of %s: %s", idx, pdf_path.name, e)
            pages_data.append(
                {
                    "page_number": idx,
                    "text": "",
                    "char_count": 0,
                }
            )

    if total_chars == 0 and total_pages > 0:
        logger.warning("PDF %s contains 0 extracted characters. It may be scanned or image-only.", pdf_path.name)

    return pages_data
