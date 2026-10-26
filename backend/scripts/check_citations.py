#!/usr/bin/env python
"""
CLI script to verify citation grounding in LearnOS generated answers (Module 10).
Usage:
    python backend/scripts/check_citations.py
"""

import sys
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

if sys.platform == "win32":
    try:
        getattr(sys.stdout, "reconfigure")(encoding="utf-8")
    except Exception:
        pass

from app.evaluation.citation_check import CitationSupportChecker  # noqa: E402


def main() -> None:
    print("Running LearnOS Citation Grounding & Support Verification...")

    # Sample representative answers across modalities
    samples = [
        {
            "answer": "When the MMU raises a page fault hardware trap, the OS loads the page from swap [p.42]. In non-preemptive scheduling, a running task holds the CPU until voluntary release [p.17].",
            "chunks_by_label": {
                "[p.42]": "When a process attempts to access a page table entry with present bit 0, the MMU raises a page fault hardware trap. The OS kernel selects a free physical frame and reads the page from disk swap space.",
                "[p.17]": "In non-preemptive scheduling, once a process is allocated the CPU, it keeps the CPU until it voluntarily terminates or switches to a waiting state.",
            },
        },
        {
            "answer": "TCP initiates connection with a SYN packet [▶️ 02:15]. Then an ACK packet confirms the handshake [▶️ 02:45].",
            "chunks_by_label": {
                "[▶️ 02:15]": "The client begins the 3-way handshake by transmitting a TCP SYN segment with an initial sequence number.",
                "[▶️ 02:45]": "Finally, the client responds with an ACK segment to establish the connection.",
            },
        },
        {
            "answer": "Deep residual networks solve the vanishing gradient problem using identity skip connections [Slide ▶ 07:30]. Regularization creates sparse neural weights [Sheet · row 12].",
            "chunks_by_label": {
                "[Slide ▶ 07:30]": "Residual connections provide identity skip shortcuts F(x) + x, mitigating vanishing gradient degradation during backpropagation.",
                "[Sheet · row 12]": "L1 regularization drives non-essential weights to zero, creating sparse model representations.",
            },
        },
    ]

    checker = CitationSupportChecker(use_llm_judge=True)
    report = checker.evaluate_sample(samples)

    print("\n================ Citation Grounding Report ================")
    print(f"Total Citations Checked: {report.total_citations}")
    print(f"Supported Citations:     {report.supported_count} ({report.supported_rate:.1%})")
    print(f"Partially Supported:     {report.partially_supported_count}")
    print(f"Unsupported/Hallucinated:{report.unsupported_count} ({report.unsupported_rate:.1%})")
    print("\n--- Breakdown by Modality ---")
    for modality, counts in report.by_type.items():
        print(f"  {modality:15} -> Supported: {counts['supported']}, Partial: {counts['partially_supported']}, Unsupported: {counts['unsupported']}")

    print("\n--- Sample Verification Details ---")
    for res in report.results:
        judge_info = f" | {res.llm_judge_reason}" if res.llm_judge_reason else ""
        print(f"[{res.support_level.upper()}] {res.citation_label} ({res.citation_type}): Overlap={res.overlap_score:.2f}{judge_info}")
        print(f"   Claim: \"{res.claim_text}\"")
        print(f"   Source: \"{res.chunk_snippet}\"\n")


if __name__ == "__main__":
    main()
