import hashlib
import re
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from app.core.errors import AppError

YOUTUBE_REGEX = re.compile(r"^[A-Za-z0-9_-]{11}$")
TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "fbclid",
    "gclid",
    "ref",
    "source",
    "feature",
    "si",
}


def extract_youtube_id(url_or_id: str) -> str | None:
    """
    Extracts canonical 11-character YouTube video ID from various URL formats or raw ID:
    - https://www.youtube.com/watch?v=VIDEO_ID
    - https://youtu.be/VIDEO_ID
    - https://www.youtube.com/shorts/VIDEO_ID
    - https://www.youtube.com/embed/VIDEO_ID
    """
    s = url_or_id.strip()
    if YOUTUBE_REGEX.match(s):
        return s

    parsed = urlparse(s)
    host = parsed.netloc.lower()

    if "youtu.be" in host:
        video_id = parsed.path.strip("/").split("/")[0]
        if YOUTUBE_REGEX.match(video_id):
            return video_id

    if "youtube.com" in host or "youtube-nocookie.com" in host:
        if parsed.path.startswith("/watch"):
            query_params = parse_qs(parsed.query)
            v_list = query_params.get("v")
            if v_list and YOUTUBE_REGEX.match(v_list[0]):
                return v_list[0]
        elif parsed.path.startswith(("/shorts/", "/embed/", "/v/")):
            parts = parsed.path.strip("/").split("/")
            if len(parts) >= 2 and YOUTUBE_REGEX.match(parts[1]):
                return parts[1]

    return None


def extract_google_sheet_id(url: str) -> str | None:
    """
    Extracts spreadsheet ID from public Google Sheet URLs:
    https://docs.google.com/spreadsheets/d/{spreadsheetId}/...
    """
    parsed = urlparse(url.strip())
    if "docs.google.com" in parsed.netloc.lower():
        parts = parsed.path.strip("/").split("/")
        if len(parts) >= 3 and parts[0] == "spreadsheets" and parts[1] == "d":
            return parts[2]
    return None


def get_google_sheet_csv_url(sheet_id: str) -> str:
    """Constructs CSV export URL for public Google Sheet."""
    return f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv"


def normalize_web_url(raw_url: str) -> str:
    """
    Normalizes a website URL:
    - Lowercase scheme and domain
    - Strip tracking query parameters (utm_*, fbclid, etc.)
    - Strip hash fragments
    - Normalize trailing slashes
    """
    parsed = urlparse(raw_url.strip())
    clean_scheme = parsed.scheme.lower()
    clean_host = parsed.netloc.lower()

    query_params = parse_qs(parsed.query, keep_blank_values=False)
    filtered_params = {k: v for k, v in query_params.items() if k.lower() not in TRACKING_PARAMS}
    clean_query = urlencode(filtered_params, doseq=True)

    clean_path = parsed.path or "/"
    if clean_path != "/" and clean_path.endswith("/"):
        clean_path = clean_path.rstrip("/")

    return urlunparse((clean_scheme, clean_host, clean_path, "", clean_query, ""))


def compute_file_sha256(content: bytes) -> str:
    """Computes SHA-256 hash of byte content."""
    return hashlib.sha256(content).hexdigest()


def verify_file_magic(content: bytes, filename: str) -> tuple[str, str]:
    """
    Verifies file magic bytes and extension.
    Allowed formats:
    - PDF: starts with b'%PDF-'
    - Video: MP4 (contains b'ftyp'), MKV/WebM (starts with b'\x1a\x45\xdf\xa3')
    - Audio: MP3 (starts with b'ID3' or 0xFF), WAV (starts with b'RIFF')
    - Text: .txt, .md (decodable text)
    - Spreadsheet: .csv (decodable text), .xlsx (starts with PK zip header)
    Returns: (kind, mime_type)
    """
    if len(content) < 4:
        raise AppError("Uploaded file is empty or too small to be valid", code="INVALID_FILE", status_code=400)

    lower_name = filename.lower()

    # PDF
    if content.startswith(b"%PDF-"):
        if not lower_name.endswith(".pdf"):
            raise AppError("PDF file extension must be .pdf", code="INVALID_FILE_EXTENSION", status_code=400)
        return "file", "application/pdf"

    # XLSX (Zip archive with PK header)
    if content.startswith(b"PK\x03\x04") and lower_name.endswith(".xlsx"):
        return "file", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    # MP4 video
    if len(content) >= 12 and b"ftyp" in content[4:12]:
        if not (lower_name.endswith(".mp4") or lower_name.endswith(".m4v")):
            raise AppError("MP4 video extension must be .mp4 or .m4v", code="INVALID_FILE_EXTENSION", status_code=400)
        return "file", "video/mp4"

    # MKV / WebM
    if content.startswith(b"\x1a\x45\xdf\xa3"):
        if not (lower_name.endswith(".mkv") or lower_name.endswith(".webm")):
            raise AppError("Matroska/WebM video extension must be .mkv or .webm", code="INVALID_FILE_EXTENSION", status_code=400)
        return "file", "video/webm" if lower_name.endswith(".webm") else "video/x-matroska"

    # WAV audio
    if content.startswith(b"RIFF") and lower_name.endswith(".wav"):
        return "file", "audio/wav"

    # MP3 audio
    if (content.startswith(b"ID3") or content[:2] == b"\xff\xfb") and lower_name.endswith(".mp3"):
        return "file", "audio/mpeg"

    # Text / Markdown / CSV / Code files (.py, etc.)
    text_extensions = (".txt", ".md", ".csv", ".py", ".json", ".js", ".ts", ".cpp", ".c", ".java")
    if any(lower_name.endswith(ext) for ext in text_extensions):
        try:
            content.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                content.decode("latin-1")
            except Exception:
                raise AppError("File content is not valid text", code="INVALID_TEXT_FILE", status_code=400)

        if lower_name.endswith(".csv"):
            return "file", "text/csv"
        elif lower_name.endswith(".md"):
            return "file", "text/markdown"
        elif lower_name.endswith(".py"):
            return "file", "text/x-python"
        elif lower_name.endswith(".json"):
            return "file", "application/json"
        return "file", "text/plain"

    raise AppError(
        f"Unsupported file format for '{filename}'. Supported: PDF, MP4, MKV, WebM, MP3, WAV, CSV, XLSX, TXT, MD, PY, JSON.",
        code="UNSUPPORTED_FILE_TYPE",
        status_code=400,
    )
