import hashlib
import re
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from app.core.errors import AppError

YOUTUBE_REGEX = re.compile(r"^[A-Za-z0-9_-]{11}$")
TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "fbclid", "gclid", "ref", "source", "feature", "si",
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

    # Filter out tracking query parameters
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
    Returns: (kind, mime_type) e.g. ("file", "application/pdf")
    """
    if len(content) < 8:
        raise AppError("Uploaded file is empty or too small to be valid", code="INVALID_FILE", status_code=400)

    lower_name = filename.lower()

    # PDF validation
    if content.startswith(b"%PDF-"):
        if not lower_name.endswith(".pdf"):
            raise AppError("PDF file extension must be .pdf", code="INVALID_FILE_EXTENSION", status_code=400)
        return "file", "application/pdf"

    # MP4 validation
    if b"ftyp" in content[4:12]:
        if not (lower_name.endswith(".mp4") or lower_name.endswith(".m4v")):
            raise AppError("MP4 video extension must be .mp4 or .m4v", code="INVALID_FILE_EXTENSION", status_code=400)
        return "file", "video/mp4"

    # MKV / WebM validation
    if content.startswith(b"\x1a\x45\xdf\xa3"):
        if not (lower_name.endswith(".mkv") or lower_name.endswith(".webm")):
            raise AppError("Matroska/WebM video extension must be .mkv or .webm", code="INVALID_FILE_EXTENSION", status_code=400)
        return "file", "video/webm" if lower_name.endswith(".webm") else "video/x-matroska"

    raise AppError(
        "Unsupported or invalid file format. Supported formats: PDF, MP4, MKV, WebM.",
        code="UNSUPPORTED_FILE_TYPE",
        status_code=400,
    )
