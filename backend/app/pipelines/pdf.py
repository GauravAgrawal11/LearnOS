from pathlib import Path
from typing import Any

from app.core.logging import get_logger

logger = get_logger(__name__)


def extract_pdf_pages(pdf_path: Path) -> list[dict[str, Any]]:
    """
    Extracts text and layout bounding boxes per page from a local PDF file using pypdf.
    Module Addendum A3: Stores layout boxes per page for exact reader highlights.
    Returns: [{"page_number": 1, "text": "...", "layout_boxes": [...], "char_count": 1200}, ...]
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
        boxes: list[dict[str, float]] = []

        def visitor_text(text: str, cm: Any, tm: Any, font_dict: Any, font_size: float | None) -> None:
            if text and text.strip() and tm is not None and len(tm) >= 6:
                try:
                    x0 = float(tm[4])
                    y0 = float(tm[5])
                    fs = float(font_size) if font_size else 11.0
                    width = len(text.strip()) * (fs * 0.52)
                    boxes.append(
                        {
                            "x0": round(x0, 1),
                            "y0": round(y0, 1),
                            "x1": round(x0 + width, 1),
                            "y1": round(y0 + fs, 1),
                        }
                    )
                except Exception:
                    pass

        try:
            try:
                page_text = page.extract_text(visitor_text=visitor_text) or ""
            except Exception:
                page_text = page.extract_text() or ""

            page_text = page_text.replace("\x00", "").strip()
            total_chars += len(page_text)

            pages_data.append(
                {
                    "page_number": idx,
                    "text": page_text,
                    "layout_boxes": boxes,
                    "char_count": len(page_text),
                }
            )
        except Exception as e:
            logger.warning("Error extracting text from page %d of %s: %s", idx, pdf_path.name, e)
            pages_data.append(
                {
                    "page_number": idx,
                    "text": "",
                    "layout_boxes": [],
                    "char_count": 0,
                }
            )

    if total_chars == 0 and total_pages > 0:
        logger.warning("PDF %s contains 0 extracted characters. It may be scanned or image-only.", pdf_path.name)

    return pages_data
