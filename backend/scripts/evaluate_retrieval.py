#!/usr/bin/env python
"""
CLI script to execute the LearnOS retrieval evaluation harness (Module 10).
Usage:
    python backend/scripts/evaluate_retrieval.py [--output docs/eval/report.md]
"""

import argparse
import sys
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.evaluation.retrieval import RetrievalEvaluationHarness  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Run LearnOS Retrieval Evaluation Harness")
    parser.add_argument(
        "--dataset",
        type=str,
        default="docs/eval/benchmark_dataset.json",
        help="Path to evaluation benchmark dataset JSON",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="docs/eval/report.md",
        help="Path to markdown output report",
    )
    args = parser.parse_args()

    print(f"Starting LearnOS Retrieval Evaluation Harness using dataset: {args.dataset}")
    harness = RetrievalEvaluationHarness(dataset_path=args.dataset)
    runs = harness.run_full_suite()

    print(f"Completed {len(runs)} benchmark evaluation configurations.")
    harness.generate_markdown_report(runs=runs, output_path=args.output)

    print(f"Report written to: {args.output}")
    print("\n--- Summary ---")
    for r in runs:
        print(f"[{r.config_name}] Recall@1: {r.recall_at_1:.2%} | Recall@5: {r.recall_at_5:.2%} | MRR: {r.mrr:.3f} | Latency: {r.latency_mean_ms:.2f}ms")


if __name__ == "__main__":
    main()
