from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.models.asset import ContentAsset
from app.models.job import Job
from app.models.resource import Resource
from app.pipelines.chunker import (
    chunk_pdf_pages,
    chunk_speech_transcript,
    chunk_web_content,
    chunk_youtube_transcript,
)
from app.pipelines.indexer import index_chunks
from app.pipelines.pdf import extract_pdf_pages
from app.pipelines.web import extract_web_content
from app.pipelines.youtube import extract_youtube_metadata, extract_youtube_transcript
from app.providers.speech import get_stt_provider
from app.services.job_queue import job_queue

logger = get_logger(__name__)


class PipelineExecutor:
    """
    Coordinates multi-stage asset processing:
    metadata -> text -> chunk -> index
    Ensures sequential model execution and transactional safety.
    """

    def execute_stage(self, job: Job, db: Session) -> None:
        asset = db.get(ContentAsset, job.asset_id)
        if not asset:
            logger.warning("Pipeline skipping job %s because asset %s was deleted", job.id, job.asset_id)
            return

        stage = job.stage
        logger.info("Executing pipeline stage '%s' for asset %s (kind=%s)", stage, asset.id, asset.kind)

        try:
            if stage == "metadata":
                self._handle_metadata_stage(asset, db)
            elif stage in ("text", "transcribe", "extract"):
                self._handle_text_and_index_stage(asset, db)
            elif stage == "visual":
                from app.pipelines.visual import process_visual_pipeline
                process_visual_pipeline(asset, db)
            elif stage == "index":
                # Direct re-indexing if needed
                self._handle_text_and_index_stage(asset, db)
            else:
                logger.warning("Unknown stage '%s'; marking completed", stage)
        except Exception as e:
            logger.error("Pipeline stage '%s' failed for asset %s: %s", stage, asset.id, e, exc_info=True)
            asset.error = {"stage": stage, "error": str(e)}
            if stage == "metadata":
                asset.metadata_status = "failed"
            elif stage == "visual":
                asset.visual_status = "failed"
            else:
                asset.text_status = "failed"
                asset.index_status = "failed"
                # Update associated resources to failed
                resources = db.execute(select(Resource).where(Resource.asset_id == asset.id)).scalars().all()
                for r in resources:
                    r.status = "failed"
            db.commit()
            raise

    def _handle_metadata_stage(self, asset: ContentAsset, db: Session) -> None:
        if asset.kind == "youtube":
            meta = extract_youtube_metadata(asset.external_key)
            asset.title = meta.get("title", asset.title)
            asset.metadata_json = meta
            asset.metadata_status = "ready"
            db.commit()

            # Enqueue next stage: text extraction
            job_queue.enqueue_job(asset_id=asset.id, stage="text", resource_id=None, db=db)
        else:
            asset.metadata_status = "ready"
            db.commit()
            job_queue.enqueue_job(asset_id=asset.id, stage="text", resource_id=None, db=db)

    def _handle_text_and_index_stage(self, asset: ContentAsset, db: Session) -> None:
        chunks = []

        if asset.kind == "youtube":
            transcript = extract_youtube_transcript(asset.external_key)
            chunks = chunk_youtube_transcript(transcript)
            asset.text_status = "ready"

        elif asset.kind == "web":
            web_data = extract_web_content(asset.external_key)
            if web_data.get("title") and not asset.title:
                asset.title = web_data["title"]
            chunks = chunk_web_content(web_data)
            asset.text_status = "ready"

        elif asset.kind == "spreadsheet" or (asset.kind == "file" and asset.file_path and Path(asset.file_path).suffix.lower() in (".csv", ".xlsx", ".tsv")):
            if not asset.file_path:
                raise ValueError(f"ContentAsset {asset.id} has no file_path specified")

            resolved_path = settings.DATA_DIR / asset.file_path
            ext = resolved_path.suffix.lower()

            from app.pipelines.chunker import chunk_spreadsheet_rows
            from app.pipelines.spreadsheet import parse_csv_bytes, parse_xlsx_file

            if ext == ".xlsx":
                sheets = parse_xlsx_file(resolved_path)
            else:
                sheets = parse_csv_bytes(resolved_path.read_bytes(), resolved_path.name)

            chunks = []
            for s in sheets:
                chunks.extend(
                    chunk_spreadsheet_rows(
                        sheet_name=s["sheet_name"],
                        headers=s["headers"],
                        rows=s["rows"],
                    )
                )
            asset.text_status = "ready"

        elif asset.kind == "file":
            if not asset.file_path:
                raise ValueError(f"ContentAsset {asset.id} has no file_path specified")

            resolved_path = settings.DATA_DIR / asset.file_path
            ext = resolved_path.suffix.lower()

            is_video = ext in (".mp4", ".mov", ".mkv", ".webm")
            if ext == ".pdf":
                pages = extract_pdf_pages(resolved_path)
                chunks = chunk_pdf_pages(pages)
                asset.text_status = "ready"
            elif ext in (".mp4", ".mov", ".mkv", ".mp3", ".wav", ".m4a", ".webm"):
                stt = get_stt_provider()
                segments = stt.transcribe(resolved_path)
                chunks = chunk_speech_transcript(segments)
                asset.text_status = "ready"
            elif ext in (".txt", ".md", ".py", ".json", ".js", ".ts", ".cpp", ".c", ".java"):
                from app.pipelines.chunker import chunk_text_content
                raw_text = resolved_path.read_text(encoding="utf-8", errors="replace")
                chunks = chunk_text_content(raw_text, title=asset.title or resolved_path.name)
                asset.text_status = "ready"
            else:
                # Fallback text
                from app.pipelines.chunker import chunk_text_content
                raw_text = resolved_path.read_text(encoding="utf-8", errors="replace")
                chunks = chunk_text_content(raw_text, title=asset.title or resolved_path.name)
                asset.text_status = "ready"

        # Index the chunks into asset_chunks table
        index_chunks(asset.id, chunks, db)
        asset.index_status = "ready"
        asset.error = None

        # Mark all associated resources ready so user can chat immediately
        resources = db.execute(select(Resource).where(Resource.asset_id == asset.id)).scalars().all()
        for r in resources:
            r.status = "ready"

        db.commit()
        logger.info("ContentAsset %s fully indexed with %d chunks and resources marked ready", asset.id, len(chunks))

        # Enqueue background visual pipeline for uploaded videos (Module 9)
        if asset.kind == "file" and is_video:
            job_queue.enqueue_job(asset_id=asset.id, stage="visual", resource_id=None, db=db)
            logger.info("Enqueued visual pipeline job for video asset %s", asset.id)


pipeline_executor = PipelineExecutor()
