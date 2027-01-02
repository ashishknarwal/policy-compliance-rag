"""Automated evaluation harness for retrieval and end-to-end RAG modes."""

from __future__ import annotations

import argparse
import json
import time
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from evals.judge import FaithfulnessJudge
from evals.metrics import (
    CaseEvalResult,
    EvalMode,
    EvalSummary,
    evaluate_e2e_case,
    evaluate_retrieval_case,
    make_error_result,
    summarize_results,
)
from evals.schemas import EvalCase, load_golden_dataset
from src.config import Settings
from src.generation.models import ComplianceAnswer
from src.generation.pipeline import ComplianceRAGPipeline
from src.retrieval.reranker import CrossEncoderReranker
from src.retrieval.retriever import HybridRetriever


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI parser for the evaluation runner."""
    parser = argparse.ArgumentParser(
        description="Run retrieval or end-to-end RAG evaluations."
    )
    parser.add_argument(
        "--mode",
        choices=("retrieval", "e2e"),
        default="retrieval",
        help="Evaluation mode (default: retrieval).",
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path("evals/golden_dataset.jsonl"),
        help="Path to the JSONL golden dataset.",
    )
    parser.add_argument(
        "--category",
        action="append",
        default=None,
        help="Optional category filter; repeatable or comma-separated.",
    )
    parser.add_argument(
        "--ids",
        default=None,
        help="Optional comma-separated case IDs, e.g. EVAL-001,EVAL-007.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional maximum number of cases after filtering.",
    )
    parser.add_argument(
        "--judge",
        action="store_true",
        default=False,
        help="Enable LLM-as-a-Judge faithfulness scoring in e2e mode.",
    )
    parser.add_argument(
        "--warmup",
        action="store_true",
        default=False,
        help="Call pipeline.warmup() once before an e2e run.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("evals/reports"),
        help="Directory for latest JSON and Markdown reports.",
    )
    parser.add_argument(
        "--min-recall",
        type=float,
        default=0.90,
        help="Minimum Recall@5 required for exit code 0.",
    )
    parser.add_argument(
        "--min-pass-rate",
        type=float,
        default=0.85,
        help="Minimum case pass rate required for exit code 0.",
    )
    return parser


def _parse_category_values(
    values: Iterable[str] | None,
) -> set[str] | None:
    if not values:
        return None
    parsed: set[str] = set()
    for value in values:
        for item in value.split(","):
            stripped = item.strip()
            if stripped:
                parsed.add(stripped)
    return parsed or None


def _parse_ids(ids: str | Iterable[str] | None) -> set[str] | None:
    if ids is None:
        return None
    raw_values = [ids] if isinstance(ids, str) else list(ids)
    parsed: set[str] = set()
    for value in raw_values:
        for item in value.split(","):
            stripped = item.strip()
            if stripped:
                parsed.add(stripped)
    return parsed or None


def filter_cases(
    cases: list[EvalCase],
    *,
    categories: Iterable[str] | None = None,
    ids: str | Iterable[str] | None = None,
    limit: int | None = None,
) -> list[EvalCase]:
    """Filter golden cases by category, ID list, and optional limit."""
    filtered = list(cases)
    category_filter = _parse_category_values(categories)
    if category_filter is not None:
        filtered = [
            case for case in filtered if case.category in category_filter
        ]
    id_filter = _parse_ids(ids)
    if id_filter is not None:
        filtered = [case for case in filtered if case.id in id_filter]
    if limit is not None:
        filtered = filtered[: max(limit, 0)]
    return filtered


def _resolve_min_rerank_score(
    settings: Settings | None,
    resource: Any,
) -> float:
    if settings is not None:
        return float(settings.min_rerank_score)
    resource_settings = getattr(resource, "settings", None)
    if resource_settings is not None:
        value = getattr(resource_settings, "min_rerank_score", None)
        if value is not None:
            return float(value)
    return 0.35


def _close_if_possible(resource: Any) -> None:
    close = getattr(resource, "close", None)
    if callable(close):
        close()


def print_case_progress(
    index: int,
    total: int,
    result: CaseEvalResult,
) -> None:
    """Print the live single-line progress entry for a case."""
    status = "PASS" if result.passed else "FAIL"
    rr = (
        f"{result.reciprocal_rank:.2f}"
        if result.reciprocal_rank is not None
        else "n/a"
    )
    rerank = (
        f"{result.top_rerank_score:.3f}"
        if result.top_rerank_score is not None
        else "n/a"
    )
    print(
        f"[{index}/{total}] {result.id} ({result.category}) {status} | "
        f"rr={rr} | rerank={rerank} | {result.latency_ms:.0f}ms",
        flush=True,
    )


def run_retrieval_cases(
    cases: list[EvalCase],
    *,
    retriever: Any,
    reranker: Any,
    min_rerank_score: float,
    progress: bool = True,
) -> list[CaseEvalResult]:
    """Run retrieval + reranking over selected cases."""
    results: list[CaseEvalResult] = []
    total = len(cases)
    for index, case in enumerate(cases, start=1):
        started_at = time.perf_counter()
        try:
            candidates = retriever.retrieve(case.query)
            reranked_chunks = list(reranker.rerank(case.query, candidates))
            latency_ms = (time.perf_counter() - started_at) * 1000.0
            result = evaluate_retrieval_case(
                case,
                reranked_chunks,
                min_rerank_score=min_rerank_score,
                latency_ms=latency_ms,
            )
        except Exception as exc:  # noqa: BLE001
            latency_ms = (time.perf_counter() - started_at) * 1000.0
            result = make_error_result(
                case,
                "retrieval",
                latency_ms=latency_ms,
                error=f"{type(exc).__name__}: {exc}",
            )
        results.append(result)
        if progress:
            print_case_progress(index, total, result)
    return results


def run_e2e_cases(
    cases: list[EvalCase],
    *,
    pipeline: Any,
    min_rerank_score: float,
    judge: Any | None = None,
    judge_enabled: bool = False,
    progress: bool = True,
) -> list[CaseEvalResult]:
    """Run the full pipeline, with optional judge scoring, over selected cases."""
    results: list[CaseEvalResult] = []
    total = len(cases)
    for index, case in enumerate(cases, start=1):
        started_at = time.perf_counter()
        try:
            answer: ComplianceAnswer = pipeline.run(case.query)
            latency_ms = answer.latency_ms
            faithfulness_score: float | None = None
            faithfulness_reason: str | None = None
            judge_error: str | None = None

            if judge_enabled and judge is not None and not answer.abstained:
                try:
                    verdict = judge.evaluate(
                        case.query,
                        answer.answer,
                        answer.retrieved_chunks,
                    )
                    faithfulness_score = float(verdict.score)
                    faithfulness_reason = str(verdict.reason)
                except Exception as exc:  # noqa: BLE001
                    judge_error = (
                        f"Judge failed: {type(exc).__name__}: {exc}"
                    )

            result = evaluate_e2e_case(
                case,
                answer,
                min_rerank_score=min_rerank_score,
                judge_requested=judge_enabled,
                faithfulness_score=faithfulness_score,
                faithfulness_reason=faithfulness_reason,
                error=judge_error,
            )
        except Exception as exc:  # noqa: BLE001
            latency_ms = (time.perf_counter() - started_at) * 1000.0
            result = make_error_result(
                case,
                "e2e",
                latency_ms=latency_ms,
                error=f"{type(exc).__name__}: {exc}",
            )
        results.append(result)
        if progress:
            print_case_progress(index, total, result)
    return results


def _format_value(value: float | None, digits: int = 4) -> str:
    if value is None:
        return "n/a"
    return f"{value:.{digits}f}"


def _md_cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def render_markdown_report(
    mode: EvalMode,
    results: list[CaseEvalResult],
    summary: EvalSummary,
    *,
    min_recall: float,
    min_pass_rate: float,
) -> str:
    """Render a concise human-readable Markdown evaluation report."""
    thresholds_passed = (
        summary.recall_at_5 >= min_recall
        and summary.pass_rate >= min_pass_rate
    )
    lines = [
        f"# Policy RAG Evaluation Report ({mode})",
        "",
        f"- Total cases: {summary.total_cases}",
        f"- Pass rate: {_format_value(summary.pass_rate)}",
        f"- Recall@5: {_format_value(summary.recall_at_5)}",
        f"- MRR@5: {_format_value(summary.mrr_at_5)}",
        (
            f"- Thresholds: min recall {_format_value(min_recall, 2)}, "
            f"min pass rate {_format_value(min_pass_rate, 2)} — "
            f"{'PASS' if thresholds_passed else 'FAIL'}"
        ),
        "",
        "## Aggregate Metrics",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| total_cases | {summary.total_cases} |",
        f"| pass_rate | {_format_value(summary.pass_rate)} |",
        f"| recall_at_5 | {_format_value(summary.recall_at_5)} |",
        f"| mrr_at_5 | {_format_value(summary.mrr_at_5)} |",
        f"| active_version_purity | {_format_value(summary.active_version_purity)} |",
        (
            "| pre_llm_unanswerable_accuracy | "
            f"{_format_value(summary.pre_llm_unanswerable_accuracy)} |"
        ),
        f"| abstention_accuracy | {_format_value(summary.abstention_accuracy)} |",
        f"| false_refusal_rate | {_format_value(summary.false_refusal_rate)} |",
        (
            "| citation_validity_rate | "
            f"{_format_value(summary.citation_validity_rate)} |"
        ),
        f"| avg_fact_recall | {_format_value(summary.avg_fact_recall)} |",
        f"| forbidden_leakage_rate | {_format_value(summary.forbidden_leakage_rate)} |",
        f"| avg_faithfulness | {_format_value(summary.avg_faithfulness)} |",
        f"| p50_latency_ms | {_format_value(summary.p50_latency_ms, 2)} |",
        f"| p95_latency_ms | {_format_value(summary.p95_latency_ms, 2)} |",
        "",
        "## Per-Category Metrics",
        "",
        "| Category | Cases | Passed | Pass Rate | Recall@5 | MRR@5 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for category, category_summary in summary.per_category.items():
        lines.append(
            f"| {_md_cell(category)} | {category_summary.total_cases} | "
            f"{category_summary.passed_cases} | "
            f"{_format_value(category_summary.pass_rate)} | "
            f"{_format_value(category_summary.recall_at_5)} | "
            f"{_format_value(category_summary.mrr_at_5)} |"
        )
    lines.extend(
        [
            "",
            "## Case Results",
            "",
            (
                "| ID | Category | Passed | RR | Rerank | Abstained | "
                "Fact Recall | Citation Valid | Forbidden Hits | "
                "Latency (ms) | Error |"
            ),
            "|---|---|---|---:|---:|---|---:|---|---|---:|---|",
        ]
    )
    for result in results:
        lines.append(
            f"| {_md_cell(result.id)} | {_md_cell(result.category)} | "
            f"{'yes' if result.passed else 'no'} | "
            f"{_format_value(result.reciprocal_rank, 2)} | "
            f"{_format_value(result.top_rerank_score, 3)} | "
            f"{'' if result.abstained is None else result.abstained} | "
            f"{_format_value(result.fact_recall, 2)} | "
            f"{'' if result.citation_valid is None else result.citation_valid} | "
            f"{len(result.forbidden_fact_hits)} | "
            f"{_format_value(result.latency_ms, 1)} | "
            f"{_md_cell(result.error or '')} |"
        )
    lines.append("")
    return "\n".join(lines)


def write_reports(
    mode: EvalMode,
    results: list[CaseEvalResult],
    summary: EvalSummary,
    *,
    output_dir: Path,
    min_recall: float,
    min_pass_rate: float,
) -> tuple[Path, Path]:
    """Write latest structured JSON and Markdown reports to disk."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    thresholds_passed = (
        summary.recall_at_5 >= min_recall
        and summary.pass_rate >= min_pass_rate
    )
    payload = {
        "mode": mode,
        "summary": summary.model_dump(mode="json"),
        "thresholds": {
            "min_recall": min_recall,
            "min_pass_rate": min_pass_rate,
            "passed": thresholds_passed,
        },
        "cases": [result.model_dump(mode="json") for result in results],
    }
    json_path = output_dir / f"{mode}_latest.json"
    markdown_path = output_dir / f"{mode}_latest.md"
    json_path.write_text(
        json.dumps(payload, indent=2),
        encoding="utf-8",
    )
    markdown_path.write_text(
        render_markdown_report(
            mode,
            results,
            summary,
            min_recall=min_recall,
            min_pass_rate=min_pass_rate,
        ),
        encoding="utf-8",
    )
    return json_path, markdown_path


def print_summary_table(
    summary: EvalSummary,
    mode: EvalMode,
    thresholds_passed: bool,
) -> None:
    """Print a clean summary table for the terminal."""
    print(f"\nSummary ({mode})")
    print(f"{'metric':<32} value")
    print("-" * 48)
    metric_rows: list[tuple[str, str]] = [
        ("total_cases", str(summary.total_cases)),
        ("pass_rate", _format_value(summary.pass_rate)),
        ("recall_at_5", _format_value(summary.recall_at_5)),
        ("mrr_at_5", _format_value(summary.mrr_at_5)),
        (
            "active_version_purity",
            _format_value(summary.active_version_purity),
        ),
        (
            "pre_llm_unanswerable_accuracy",
            _format_value(summary.pre_llm_unanswerable_accuracy),
        ),
        (
            "abstention_accuracy",
            _format_value(summary.abstention_accuracy),
        ),
        (
            "false_refusal_rate",
            _format_value(summary.false_refusal_rate),
        ),
        (
            "citation_validity_rate",
            _format_value(summary.citation_validity_rate),
        ),
        ("avg_fact_recall", _format_value(summary.avg_fact_recall)),
        (
            "forbidden_leakage_rate",
            _format_value(summary.forbidden_leakage_rate),
        ),
        ("avg_faithfulness", _format_value(summary.avg_faithfulness)),
        ("p50_latency_ms", _format_value(summary.p50_latency_ms, 2)),
        ("p95_latency_ms", _format_value(summary.p95_latency_ms, 2)),
        ("thresholds_passed", str(thresholds_passed)),
    ]
    for label, value in metric_rows:
        print(f"{label:<32} {value}")

    print("\nPer category")
    print(
        f"{'category':<20} {'cases':>5} {'passed':>7} "
        f"{'pass_rate':>10} {'recall@5':>9} {'mrr@5':>8}"
    )
    print("-" * 65)
    for category, item in summary.per_category.items():
        print(
            f"{category:<20} {item.total_cases:>5} "
            f"{item.passed_cases:>7} {item.pass_rate:>10.4f} "
            f"{item.recall_at_5:>9.4f} {item.mrr_at_5:>8.4f}"
        )


def main(
    argv: list[str] | None = None,
    *,
    settings: Settings | None = None,
    retriever: Any | None = None,
    reranker: Any | None = None,
    pipeline: Any | None = None,
    judge: Any | None = None,
) -> int:
    """Run the eval harness and return 0 on threshold pass, 1 otherwise."""
    parser = build_parser()
    args = parser.parse_args(argv)
    cases = load_golden_dataset(Path(args.dataset))
    cases = filter_cases(
        cases,
        categories=args.category,
        ids=args.ids,
        limit=args.limit,
    )

    if args.mode == "retrieval":
        owns_retriever = retriever is None
        resolved_settings = settings
        if retriever is None or reranker is None:
            resolved_settings = resolved_settings or Settings()
            if retriever is None:
                retriever = HybridRetriever(resolved_settings)
            if reranker is None:
                reranker = CrossEncoderReranker(resolved_settings)
        min_rerank_score = _resolve_min_rerank_score(
            resolved_settings,
            retriever,
        )
        try:
            results = run_retrieval_cases(
                cases,
                retriever=retriever,
                reranker=reranker,
                min_rerank_score=min_rerank_score,
            )
        finally:
            if owns_retriever and retriever is not None:
                _close_if_possible(retriever)
    else:
        owns_pipeline = pipeline is None
        resolved_settings = settings
        if pipeline is None:
            resolved_settings = resolved_settings or Settings()
            pipeline = ComplianceRAGPipeline(resolved_settings)
        min_rerank_score = _resolve_min_rerank_score(
            resolved_settings,
            pipeline,
        )
        if args.warmup:
            warmed = pipeline.warmup()
            if not warmed:
                print("warning: Ollama warmup failed; continuing e2e run.")
        judge_target = judge if args.judge else None
        owns_judge = False
        if args.judge and judge_target is None:
            judge_target = FaithfulnessJudge(settings=resolved_settings)
            owns_judge = True
        try:
            results = run_e2e_cases(
                cases,
                pipeline=pipeline,
                min_rerank_score=min_rerank_score,
                judge=judge_target,
                judge_enabled=args.judge,
            )
        finally:
            if owns_pipeline and pipeline is not None:
                _close_if_possible(pipeline)
            if owns_judge and judge_target is not None:
                _close_if_possible(judge_target)

    summary = summarize_results(results)
    thresholds_passed = (
        summary.recall_at_5 >= args.min_recall
        and summary.pass_rate >= args.min_pass_rate
    )
    write_reports(
        args.mode,
        results,
        summary,
        output_dir=Path(args.output_dir),
        min_recall=args.min_recall,
        min_pass_rate=args.min_pass_rate,
    )
    print_summary_table(summary, args.mode, thresholds_passed)
    return 0 if thresholds_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
