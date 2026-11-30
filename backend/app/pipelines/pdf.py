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
        logger.warning("PDF %s contains 0 extracted characters. Triggering Windows Native OCR fallback...", pdf_path.name)
        try:
            import json
            import subprocess
            import tempfile

            with tempfile.TemporaryDirectory() as tmp_dir:
                script_path = Path(__file__).resolve().parents[3] / "scripts" / "render_and_ocr_pdf.ps1"
                if script_path.exists():
                    cmd = [
                        "powershell",
                        "-ExecutionPolicy", "Bypass",
                        "-File", str(script_path),
                        "-PdfPath", str(pdf_path.resolve()),
                        "-OutputDir", str(tmp_dir),
                    ]
                    res = subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=120)
                    json_out = Path(tmp_dir) / "extracted_pages.json"
                    if json_out.exists():
                        with open(json_out, "r", encoding="utf-8-sig") as jf:
                            ocr_pages = json.load(jf)
                            ocr_data = []
                            for p in ocr_pages:
                                txt = p.get("text", "").strip()
                                ocr_data.append({
                                    "page_number": p.get("page_number", 1),
                                    "text": txt,
                                    "layout_boxes": [],
                                    "char_count": len(txt),
                                })
                            if sum(p["char_count"] for p in ocr_data) > 0:
                                logger.info(
                                    "OCR fallback successfully extracted %d characters from %s",
                                    sum(p["char_count"] for p in ocr_data),
                                    pdf_path.name,
                                )
                                return ocr_data
        except Exception as ocr_err:
            logger.warning("Windows OCR fallback failed for %s: %s", pdf_path.name, ocr_err)

    return pages_data
