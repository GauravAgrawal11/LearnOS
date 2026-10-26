from typing import Any

from app.providers.speech import TranscriptionSegment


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
        text = seg["text"].strip()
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

    return chunks


def chunk_pdf_pages(
    pages: list[dict[str, Any]],
    target_words: int = 350,
) -> list[dict[str, Any]]:
    """
    Splits PDF pages into chunks with page citation references [p.X].
    """
    chunks: list[dict[str, Any]] = []
    chunk_idx = 0

    for page_data in pages:
        page_num = page_data["page_number"]
        page_text = page_data["text"]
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
                        },
                    }
                )
                chunk_idx += 1

    return chunks


def chunk_web_content(
    web_data: dict[str, Any],
    target_words: int = 300,
) -> list[dict[str, Any]]:
    """
    Groups web paragraphs into chunks preserving page title and source URL.
    """
    chunks: list[dict[str, Any]] = []
    paragraphs = web_data.get("paragraphs", [])
    title = web_data.get("title", "Web Page")
    url = web_data.get("url", "")
    chunk_idx = 0

    current_paras: list[str] = []
    current_word_count = 0

    for para in paragraphs:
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
