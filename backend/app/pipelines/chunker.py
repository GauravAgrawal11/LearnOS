import re
import unicodedata
from typing import Any

from app.providers.speech import TranscriptionSegment

MIN_CHUNK_CHARS = 50


def clean_and_normalize_text(text: str) -> str:
    """
    Module Addendum A2: Chunk hygiene.
    - Strips NUL bytes.
    - Normalizes Unicode (NFKC).
    - Strips bidirectional controls so presentation-form text matches typed queries.
    """
    if not text:
        return ""
    # Strip NUL bytes
    cleaned = text.replace("\x00", "")
    # Normalize Unicode NFKC
    cleaned = unicodedata.normalize("NFKC", cleaned)
    # Strip bidi control characters: \u200e, \u200f, \u202a-\u202e, \u2066-\u2069
    cleaned = re.sub(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]", "", cleaned)
    return cleaned.strip()


def merge_small_chunks(chunks: list[dict[str, Any]], min_chars: int = MIN_CHUNK_CHARS) -> list[dict[str, Any]]:
    """
    Module Addendum A2: Merge chunks shorter than MIN_CHUNK_CHARS into a neighbor
    on the same page or document (never drop).
    """
    if len(chunks) <= 1:
        for c in chunks:
            c["content"] = clean_and_normalize_text(c["content"])
        return chunks

    merged: list[dict[str, Any]] = []
    for c in chunks:
        c["content"] = clean_and_normalize_text(c["content"])
        if not c["content"]:
            continue

        if not merged:
            merged.append(c)
            continue

        prev = merged[-1]
        prev_page = prev.get("metadata_json", {}).get("page_number")
        curr_page = c.get("metadata_json", {}).get("page_number")
        if prev_page is not None or curr_page is not None:
            can_merge = (prev_page == curr_page)
        else:
            can_merge = (prev["modality"] == c["modality"])

        if len(c["content"]) < min_chars and can_merge:
            prev["content"] = f"{prev['content']} {c['content']}".strip()
            prev_boxes = prev.get("metadata_json", {}).get("layout_boxes")
            curr_boxes = c.get("metadata_json", {}).get("layout_boxes")
            if prev_boxes is not None and curr_boxes is not None:
                prev["metadata_json"]["layout_boxes"] = prev_boxes + curr_boxes
        elif len(prev["content"]) < min_chars and can_merge:
            c["content"] = f"{prev['content']} {c['content']}".strip()
            prev_boxes = prev.get("metadata_json", {}).get("layout_boxes")
            curr_boxes = c.get("metadata_json", {}).get("layout_boxes")
            if prev_boxes is not None and curr_boxes is not None:
                c["metadata_json"]["layout_boxes"] = prev_boxes + curr_boxes
            merged[-1] = c
        else:
            merged.append(c)

    for idx, c in enumerate(merged):
        c["chunk_index"] = idx

    return merged


def format_timestamp(seconds: float | int) -> str:
    """Formats seconds into MM:SS or HH:MM:SS."""
    total_seconds = int(seconds)
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    secs = total_seconds % 60
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def chunk_youtube_transcript(
    segments: list[dict[str, Any]],
    target_words: int = 250,
) -> list[dict[str, Any]]:
    """
    Groups YouTube transcript segments into citation-ready chunks of ~250 words.
    """
    chunks: list[dict[str, Any]] = []
    if not segments:
        return chunks

    current_texts: list[str] = []
    current_word_count = 0
    chunk_start_sec = segments[0]["start"]
    chunk_end_sec = segments[0]["start"] + segments[0].get("duration", 0.0)
    chunk_idx = 0

    for seg in segments:
        text = clean_and_normalize_text(seg["text"])
        words = text.split()
        if not words:
            continue

        if current_word_count + len(words) > target_words and current_texts:
            content = " ".join(current_texts)
            chunks.append(
                {
                    "chunk_index": chunk_idx,
                    "modality": "transcript",
                    "content": content,
                    "metadata_json": {
                        "start_time": chunk_start_sec,
                        "end_time": chunk_end_sec,
                        "seconds": int(chunk_start_sec),
                        "citation_label": f"[▶️ {format_timestamp(chunk_start_sec)}]",
                    },
                }
            )
            chunk_idx += 1
            current_texts = [text]
            current_word_count = len(words)
            chunk_start_sec = seg["start"]
            chunk_end_sec = seg["start"] + seg.get("duration", 0.0)
        else:
            current_texts.append(text)
            current_word_count += len(words)
            chunk_end_sec = seg["start"] + seg.get("duration", 0.0)

    if current_texts:
        content = " ".join(current_texts)
        chunks.append(
            {
                "chunk_index": chunk_idx,
                "modality": "transcript",
                "content": content,
                "metadata_json": {
                    "start_time": chunk_start_sec,
                    "end_time": chunk_end_sec,
                    "seconds": int(chunk_start_sec),
                    "citation_label": f"[▶️ {format_timestamp(chunk_start_sec)}]",
                },
            }
        )

    return merge_small_chunks(chunks)


def chunk_pdf_pages(
    pages: list[dict[str, Any]],
    target_words: int = 350,
) -> list[dict[str, Any]]:
    """
    Splits PDF pages into chunks with page citation references [p.X] and layout boxes.
    """
    chunks: list[dict[str, Any]] = []
    chunk_idx = 0

    for page_data in pages:
        page_num = page_data["page_number"]
        page_text = clean_and_normalize_text(page_data["text"])
        layout_boxes = page_data.get("layout_boxes", [])
        words = page_text.split()
        if not words:
            continue

        # If page fits in target words, make it one chunk
        if len(words) <= target_words * 1.5:
            chunks.append(
                {
                    "chunk_index": chunk_idx,
                    "modality": "text",
                    "content": page_text,
                    "metadata_json": {
                        "page_number": page_num,
                        "citation_label": f"[p.{page_num}]",
                        "layout_boxes": layout_boxes,
                        "approximate": False,
                    },
                }
            )
            chunk_idx += 1
        else:
            # Split large page into multiple sub-chunks
            for i in range(0, len(words), target_words):
                sub_slice = words[i : i + target_words]
                content = " ".join(sub_slice)
                chunks.append(
                    {
                        "chunk_index": chunk_idx,
                        "modality": "text",
                        "content": content,
                        "metadata_json": {
                            "page_number": page_num,
                            "citation_label": f"[p.{page_num}]",
                            "layout_boxes": layout_boxes,
                            "approximate": True,
                        },
                    }
                )
                chunk_idx += 1

    return merge_small_chunks(chunks)


def chunk_web_content(
    web_data: dict[str, Any],
    target_words: int = 300,
) -> list[dict[str, Any]]:
    """
    Groups web paragraphs into chunks preserving page title and source URL.
    """
    chunks: list[dict[str, Any]] = []
    paragraphs = web_data.get("paragraphs", [])
    title = clean_and_normalize_text(web_data.get("title", "Web Page"))
    url = web_data.get("url", "")
    chunk_idx = 0

    current_paras: list[str] = []
    current_word_count = 0

    for raw_para in paragraphs:
        para = clean_and_normalize_text(raw_para)
        words = para.split()
        if not words:
            continue

        if current_word_count + len(words) > target_words and current_paras:
            content = "\n\n".join(current_paras)
            chunks.append(
                {
                    "chunk_index": chunk_idx,
                    "modality": "web",
                    "content": content,
                    "metadata_json": {
                        "title": title,
                        "url": url,
                        "citation_label": f"[{title[:30]}]",
                    },
                }
            )
            chunk_idx += 1
            current_paras = [para]
            current_word_count = len(words)
        else:
            current_paras.append(para)
            current_word_count += len(words)

    if current_paras:
        content = "\n\n".join(current_paras)
        chunks.append(
            {
                "chunk_index": chunk_idx,
                "modality": "web",
                "content": content,
                "metadata_json": {
                    "title": title,
                    "url": url,
                    "citation_label": f"[{title[:30]}]",
                },
            }
        )

    return merge_small_chunks(chunks)


def chunk_spreadsheet_rows(
    sheet_name: str,
    headers: list[str],
    rows: list[list[str]],
    start_row_num: int = 2,
    max_chunk_chars: int = 600,
) -> list[dict[str, Any]]:
    """
    Module Addendum A1: Spreadsheets chunked one chunk per row.
    Each value labelled with its column name (`name: Ada`).
    Long rows repeat their short identifying cells on continuation chunks.
    Citation location = `Sheet · row N`, numbered as in Excel (header is row 1).
    """
    chunks: list[dict[str, Any]] = []
    chunk_idx = 0

    clean_headers = [clean_and_normalize_text(h) or f"Column_{i+1}" for i, h in enumerate(headers)]
    seen_headers: dict[str, int] = {}
    dedup_headers: list[str] = []
    for h in clean_headers:
        if h in seen_headers:
            seen_headers[h] += 1
            dedup_headers.append(f"{h}_{seen_headers[h]}")
        else:
            seen_headers[h] = 1
            dedup_headers.append(h)

    key_col_count = min(2, len(dedup_headers))

    for offset, row in enumerate(rows):
        row_num = start_row_num + offset
        row_fields: list[str] = []
        key_identifying_prefix = ""

        for col_idx, col_name in enumerate(dedup_headers):
            val = clean_and_normalize_text(row[col_idx]) if col_idx < len(row) else ""
            if val:
                row_fields.append(f"{col_name}: {val}")
                if col_idx < key_col_count:
                    key_identifying_prefix += f"{col_name}: {val} | "

        if not row_fields:
            continue

        citation_label = f"[{sheet_name} · row {row_num}]"
        row_text = " | ".join(row_fields)

        if len(row_text) <= max_chunk_chars:
            chunks.append(
                {
                    "chunk_index": chunk_idx,
                    "modality": "spreadsheet",
                    "content": row_text,
                    "metadata_json": {
                        "sheet_name": sheet_name,
                        "row_number": row_num,
                        "citation_label": citation_label,
                        "approximate": False,
                    },
                }
            )
            chunk_idx += 1
        else:
            prefix = key_identifying_prefix.rstrip(" | ")
            current_parts: list[str] = [prefix] if prefix else []
            current_len = len(prefix)

            for f in row_fields:
                if current_len + len(f) + 3 > max_chunk_chars and len(current_parts) > 1:
                    chunk_text = " | ".join(current_parts)
                    chunks.append(
                        {
                            "chunk_index": chunk_idx,
                            "modality": "spreadsheet",
                            "content": chunk_text,
                            "metadata_json": {
                                "sheet_name": sheet_name,
                                "row_number": row_num,
                                "citation_label": citation_label,
                                "approximate": False,
                            },
                        }
                    )
                    chunk_idx += 1
                    current_parts = [prefix, f] if prefix else [f]
                    current_len = len(prefix) + len(f) + 3
                else:
                    current_parts.append(f)
                    current_len += len(f) + 3

            if current_parts:
                chunks.append(
                    {
                        "chunk_index": chunk_idx,
                        "modality": "spreadsheet",
                        "content": " | ".join(current_parts),
                        "metadata_json": {
                            "sheet_name": sheet_name,
                            "row_number": row_num,
                            "citation_label": citation_label,
                            "approximate": False,
                        },
                    }
                )
                chunk_idx += 1

    return chunks


def chunk_text_content(
    text: str,
    title: str = "Document",
    target_words: int = 350,
) -> list[dict[str, Any]]:
    """
    Module Addendum A1: Chunker for text and markdown documents (.txt, .md).
    """
    cleaned = clean_and_normalize_text(text)
    paragraphs = [p.strip() for p in cleaned.split("\n\n") if p.strip()]
    if not paragraphs:
        paragraphs = [cleaned]

    web_payload = {"title": title, "url": "", "paragraphs": paragraphs}
    chunks = chunk_web_content(web_payload, target_words=target_words)
    for c in chunks:
        c["modality"] = "text"
        c["metadata_json"]["citation_label"] = f"[{title[:30]}]"
    return chunks


def chunk_speech_transcript(
    segments: list[TranscriptionSegment],
    target_words: int = 250,
) -> list[dict[str, Any]]:
    """
    Chunks faster-whisper speech transcription segments with timestamp citations.
    """
    dict_segments = [
        {
            "start": s.start_seconds,
            "duration": max(0.1, s.end_seconds - s.start_seconds),
            "text": s.text,
        }
        for s in segments
    ]
    return chunk_youtube_transcript(dict_segments, target_words=target_words)
