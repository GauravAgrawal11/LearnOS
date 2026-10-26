import csv
import io
from pathlib import Path
from typing import Any

from app.core.logging import get_logger
from app.pipelines.chunker import clean_and_normalize_text

logger = get_logger(__name__)


def parse_csv_bytes(content_bytes: bytes, filename: str = "data.csv") -> list[dict[str, Any]]:
    """
    Parses CSV/TSV data bytes:
    - Handles UTF-8 BOM (utf-8-sig).
    - Sniffs delimiter (',', ';', '\t', '|').
    - Returns sheet structure: [{'sheet_name': 'Sheet1', 'headers': [...], 'rows': [[...]]}]
    """
    try:
        text = content_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content_bytes.decode("latin-1")

    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        return [{"sheet_name": Path(filename).stem or "Sheet1", "headers": [], "rows": []}]

    # Delimiter detection
    first_few_lines = "\n".join(lines[:5])
    try:
        dialect = csv.Sniffer().sniff(first_few_lines, delimiters=",\t;|")
        delimiter = dialect.delimiter
    except Exception:
        delimiter = ","
        for d in [",", "\t", ";", "|"]:
            if d in lines[0]:
                delimiter = d
                break

    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    all_rows = list(reader)
    if not all_rows:
        return [{"sheet_name": Path(filename).stem or "Sheet1", "headers": [], "rows": []}]

    headers = [col.strip() for col in all_rows[0]]
    data_rows = [[cell.strip() for cell in r] for r in all_rows[1:] if any(cell.strip() for cell in r)]

    return [
        {
            "sheet_name": Path(filename).stem or "Sheet1",
            "headers": headers,
            "rows": data_rows,
        }
    ]


def parse_xlsx_file(file_path: str | Path) -> list[dict[str, Any]]:
    """
    Parses XLSX spreadsheet files using openpyxl:
    - Skips hidden sheets.
    - Extracts visible sheets with headers and rows.
    """
    import openpyxl

    wb = openpyxl.load_workbook(str(file_path), data_only=True, read_only=True)
    sheets_data: list[dict[str, Any]] = []

    for sheet_name in wb.sheetnames:
        sheet = wb[sheet_name]
        # Skip hidden sheets per Module Addendum A1
        if getattr(sheet, "sheet_state", "visible") != "visible":
            logger.info("Skipping hidden XLSX sheet '%s'", sheet_name)
            continue

        rows_iter = sheet.iter_rows(values_only=True)
        try:
            first_row = next(rows_iter)
        except StopIteration:
            continue

        if not first_row:
            continue

        headers = [clean_and_normalize_text(str(cell or "")) for cell in first_row]
        data_rows: list[list[str]] = []

        for row in rows_iter:
            str_row = [clean_and_normalize_text(str(cell)) if cell is not None else "" for cell in row]
            if any(str_row):
                data_rows.append(str_row)

        sheets_data.append(
            {
                "sheet_name": sheet_name,
                "headers": headers,
                "rows": data_rows,
            }
        )

    wb.close()
    return sheets_data
