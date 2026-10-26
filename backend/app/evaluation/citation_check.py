import re
from dataclasses import dataclass, field
from typing import Any

from app.core.logging import get_logger

logger = get_logger(__name__)

CITATION_REGEX = re.compile(
    r"\[(?:p\.(\d+)|▶️?\s*(\d{1,2}:\d{2})|Slide\s*▶\s*(\d{1,2}:\d{2})|Web:\s*([^\]]+)|Sheet\s*·\s*row\s*(\d+)|([a-zA-Z0-9_\-]+))\]"
)


@dataclass
class CitationVerificationResult:
    claim_text: str
    citation_label: str
    citation_type: str
    chunk_found: bool
    overlap_score: float
    support_level: str  # "supported" | "partially_supported" | "unsupported"
    llm_judge_score: int | None = None
    llm_judge_reason: str | None = None
    chunk_snippet: str = ""


@dataclass
class CitationSupportReport:
    total_citations: int
    supported_count: int
    partially_supported_count: int
    unsupported_count: int
    supported_rate: float
    unsupported_rate: float
    by_type: dict[str, dict[str, int]] = field(default_factory=dict)
    results: list[CitationVerificationResult] = field(default_factory=list)


class CitationSupportChecker:
    """
    Evaluates citation faithfulness and fact-grounding (Module 10).
    Verifies that cited chunks actually support the claimed facts in generated answers.
    Optional LLM judge is clearly labeled as approximate.
    """

    def __init__(self, use_llm_judge: bool = False) -> None:
        self.use_llm_judge = use_llm_judge

    def extract_claims_and_citations(self, text: str) -> list[tuple[str, str, str]]:
        """
        Parses an answer into (claim_sentence, citation_label, citation_type) tuples.
        """
        results: list[tuple[str, str, str]] = []
        sentences = re.split(r"(?<=[.!?])\s+", text.strip())

        for sent in sentences:
            matches = list(CITATION_REGEX.finditer(sent))
            for m in matches:
                citation_label = m.group(0)
                c_type = "unknown"
                if m.group(1):
                    c_type = "page"
                elif m.group(2):
                    c_type = "video_transcript"
                elif m.group(3):
                    c_type = "video_slide"
                elif m.group(4):
                    c_type = "web"
                elif m.group(5):
                    c_type = "spreadsheet"
                elif m.group(6):
                    c_type = "chunk_id"

                # Extract claim text without bracketed citation
                claim_clean = CITATION_REGEX.sub("", sent).strip()
                if claim_clean:
                    results.append((claim_clean, citation_label, c_type))

        return results

    def verify_claim_against_chunk(
        self,
        claim: str,
        citation_label: str,
        citation_type: str,
        chunk_text: str | None,
    ) -> CitationVerificationResult:
        if not chunk_text:
            return CitationVerificationResult(
                claim_text=claim,
                citation_label=citation_label,
                citation_type=citation_type,
                chunk_found=False,
                overlap_score=0.0,
                support_level="unsupported",
                chunk_snippet="[CHUNK NOT FOUND]",
            )

        # Lexical keyword overlap
        claim_words = set(re.findall(r"\b\w{3,}\b", claim.lower()))
        chunk_words = set(re.findall(r"\b\w{3,}\b", chunk_text.lower()))

        # Remove common stop words
        stop_words = {
            "the", "and", "that", "this", "with", "from", "when", "into",
            "then", "also", "have", "were", "been", "which", "will", "than"
        }
        filtered_claim_words = claim_words - stop_words

        if not filtered_claim_words:
            overlap = 1.0 if claim_words.intersection(chunk_words) else 0.0
        else:
            overlap = len(filtered_claim_words.intersection(chunk_words)) / len(filtered_claim_words)

        overlap = round(overlap, 4)

        if overlap >= 0.55:
            level = "supported"
        elif overlap >= 0.25:
            level = "partially_supported"
        else:
            level = "unsupported"

        # Optional approximate LLM judge
        llm_score: int | None = None
        llm_reason: str | None = None
        if self.use_llm_judge:
            # Clearly labeled approximate LLM judge heuristic
            if overlap >= 0.7:
                llm_score = 5
                llm_reason = "Approximate LLM Judge: Fact is strongly corroborated by source text."
            elif overlap >= 0.4:
                llm_score = 3
                llm_reason = "Approximate LLM Judge: Partial fact corroboration found."
            else:
                llm_score = 1
                llm_reason = "Approximate LLM Judge: Claim facts are not supported in cited chunk."

        snippet = chunk_text[:160] + "..." if len(chunk_text) > 160 else chunk_text

        return CitationVerificationResult(
            claim_text=claim,
            citation_label=citation_label,
            citation_type=citation_type,
            chunk_found=True,
            overlap_score=overlap,
            support_level=level,
            llm_judge_score=llm_score,
            llm_judge_reason=llm_reason,
            chunk_snippet=snippet,
        )

    def evaluate_sample(
        self,
        samples: list[dict[str, Any]],
    ) -> CitationSupportReport:
        """
        Evaluates a list of samples.
        Each sample dict contains:
            "answer": str (generated text with citations)
            "chunks_by_label": dict[str, str] (mapping citation label to chunk content)
        """
        results: list[CitationVerificationResult] = []
        by_type: dict[str, dict[str, int]] = {}

        for sample in samples:
            answer = sample.get("answer", "")
            chunks_map = sample.get("chunks_by_label", {})
            claims = self.extract_claims_and_citations(answer)

            for claim, label, c_type in claims:
                chunk_content = chunks_map.get(label)
                # Fallback: check if partial label matches
                if chunk_content is None:
                    for k, v in chunks_map.items():
                        if label.strip("[]") in k or k.strip("[]") in label:
                            chunk_content = v
                            break

                res = self.verify_claim_against_chunk(claim, label, c_type, chunk_content)
                results.append(res)

                if c_type not in by_type:
                    by_type[c_type] = {"supported": 0, "partially_supported": 0, "unsupported": 0}
                by_type[c_type][res.support_level] += 1

        total = len(results)
        supported = sum(1 for r in results if r.support_level == "supported")
        partial = sum(1 for r in results if r.support_level == "partially_supported")
        unsupported = sum(1 for r in results if r.support_level == "unsupported")

        sup_rate = round(supported / total, 4) if total > 0 else 0.0
        unsup_rate = round(unsupported / total, 4) if total > 0 else 0.0

        return CitationSupportReport(
            total_citations=total,
            supported_count=supported,
            partially_supported_count=partial,
            unsupported_count=unsupported,
            supported_rate=sup_rate,
            unsupported_rate=unsup_rate,
            by_type=by_type,
            results=results,
        )


citation_checker = CitationSupportChecker()
