from typing import Any

import httpx

from app.core.logging import get_logger

logger = get_logger(__name__)


def extract_youtube_metadata(video_id: str) -> dict[str, Any]:
    """
    Extracts YouTube metadata using YouTube's public oEmbed endpoint.
    No API key required; strictly public metadata.
    """
    url = f"https://www.youtube.com/watch?v={video_id}"
    oembed_url = f"https://www.youtube.com/oembed?url={url}&format=json"
    try:
        with httpx.Client(timeout=10.0) as client:
            res = client.get(oembed_url)
            if res.status_code == 200:
                data = res.json()
                return {
                    "title": data.get("title", f"YouTube Video ({video_id})"),
                    "author_name": data.get("author_name", "YouTube Creator"),
                    "author_url": data.get("author_url", ""),
                    "thumbnail_url": data.get("thumbnail_url", ""),
                    "provider_name": "YouTube",
                }
    except Exception as e:
        logger.warning("Could not fetch oEmbed metadata for %s: %s", video_id, e)

    return {
        "title": f"YouTube Video ({video_id})",
        "author_name": "YouTube Creator",
        "thumbnail_url": f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg",
    }


def extract_youtube_transcript(video_id: str) -> list[dict[str, Any]]:
    """
    Fetches official or auto-generated captions for a YouTube video.
    Returns list of dicts: [{"start": 0.0, "duration": 4.5, "text": "..."}]
    If no captions are available, raises RuntimeError with user guidance.
    """
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        transcript_list = YouTubeTranscriptApi.get_transcript(video_id)  # type: ignore[attr-defined]
        results = []
        for item in transcript_list:
            text = str(item.get("text", "")).strip()
            if text:
                results.append(
                    {
                        "start": float(item.get("start", 0.0)),
                        "duration": float(item.get("duration", 0.0)),
                        "text": text,
                    }
                )
        return results
    except Exception as e:
        err_msg = str(e)
        logger.error("Failed to extract transcript for YouTube video %s: %s", video_id, err_msg)
        raise RuntimeError(
            f"No captions or transcript available for YouTube video '{video_id}'. "
            "Please upload the lecture recording file (.mp4, .m4a, .mp3) directly to transcribe locally using Whisper."
        ) from e
