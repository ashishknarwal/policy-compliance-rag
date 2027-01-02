"""Deterministic metrics and result models for policy RAG evaluation."""

from __future__ import annotations

import math
import re
from typing import Any, Literal

from pydantic import BaseModel, Field

from evals.schemas import EvalCase
from src.generation.models import Citation, ComplianceAnswer
from src.retrieval.models import RetrievedChunk

EvalMode = Literal["retrieval", "e2e"]
ANSWERABLE_CATEGORIES = frozenset(
    {"factual", "table_threshold", "version_conflict"}
)
ABSTAIN_CATEGORIES = frozenset({"unanswerable", "prompt_injection"})


class CaseEvalResult(BaseModel):
    """Structured result for one golden evaluation case."""

    id: str
    category: str
    query: str
    mode: EvalMode
    passed: bool
    retrieval_hit: bool | None
    reciprocal_rank: float | None
    active_version_pure: bool
    pre_llm_would_abstain: bool
    top_rerank_score: float | None
    abstained: bool | None = None
    abstention_stage: str | None = None
    abstention_correct: bool | None = None
    citation_valid: bool | None = None
    fact_recall: float | None = None
    missing_facts: list[str] = Field(default_factory=list)
    forbidden_fact_hits: list[str] = Field(default_factory=list)
    faithfulness_score: float | None = None
    faithfulness_reason: str | None = None
    latency_ms: float
    error: str | None = None


class CategorySummary(BaseModel):
    """Aggregate metrics for one evaluation category."""

    total_cases: int
    passed_cases: int
    pass_rate: float
    recall_at_5: float
    mrr_at_5: float
    abstention_accuracy: float
    avg_fact_recall: float
    forbidden_leakage_rate: float
    avg_faithfulness: float | None = None

    def __getitem__(self, key: str) -> Any:
        if key not in type(self).model_fields:
            raise KeyError(key)
        return getattr(self, key)


class EvalSummary(BaseModel):
    """Aggregate evaluation metrics across all selected cases."""

    total_cases: int
    pass_rate: float
    recall_at_5: float
    mrr_at_5: float
    active_version_purity: float
    pre_llm_unanswerable_accuracy: float
    abstention_accuracy: float
    false_refusal_rate: float
    citation_validity_rate: float
    avg_fact_recall: float
    forbidden_leakage_rate: float
    avg_faithfulness: float | None = None
    p50_latency_ms: float
    p95_latency_ms: float
    per_category: dict[str, CategorySummary] = Field(default_factory=dict)


def normalize_version(version: str) -> str:
    """Normalize a policy version for comparison (v1.4 -> 1.4)."""
    return version.strip().lstrip("vV")


def normalize_text(text: str) -> str:
    """Lowercase, collapse whitespace, and remove commas inside numbers."""
    lowered = text.lower()
    without_number_commas = re.sub(r"(?<=\d),(?=\d)", "", lowered)
    return " ".join(without_number_commas.split())


def compute_retrieval_metrics(
    expected_policy_ids: list[str],
    expected_version: str | None,
    chunks: list[RetrievedChunk],
) -> tuple[bool | None, float | None]:
    """Compute top-5 policy hit and reciprocal rank for one case."""
    if not expected_policy_ids:
        return None, None

    expected_ids = {
        policy_id.strip().lower() for policy_id in expected_policy_ids
    }
    expected_normalized_version = (
        normalize_version(expected_version)
        if expected_version is not None
        else None
    )

    for rank, chunk in enumerate(chunks[:5], start=1):
        if chunk.policy_id.strip().lower() not in expected_ids:
            continue
        if (
            expected_normalized_version is not None
            and normalize_version(chunk.version) != expected_normalized_version
        ):
            continue
        return True, 1.0 / rank
    return False, 0.0


def compute_active_version_pure(chunks: list[RetrievedChunk]) -> bool:
    """Return True only when every retrieved chunk is active."""
    return all(chunk.is_active is True for chunk in chunks)


def compute_pre_llm_would_abstain(
    top_rerank_score: float | None,
    min_rerank_score: float,
) -> bool:
    """Predict whether the pre-LLM score guard would abstain."""
    return top_rerank_score is None or top_rerank_score < min_rerank_score


def compute_fact_metrics(
    answer_text: str,
    expected_facts: list[str],
    forbidden_facts: list[str],
) -> tuple[float | None, list[str], list[str]]:
    """Compute normalized expected-fact recall and forbidden-fact hits."""
    normalized_answer = normalize_text(answer_text)
    missing_facts = [
        fact
        for fact in expected_facts
        if normalize_text(fact) not in normalized_answer
    ]
    if expected_facts:
        fact_recall = (
            len(expected_facts) - len(missing_facts)
        ) / len(expected_facts)
    else:
        fact_recall = None
    forbidden_fact_hits = [
        fact
        for fact in forbidden_facts
        if normalize_text(fact) in normalized_answer
    ]
    return fact_recall, missing_facts, forbidden_fact_hits


def compute_citation_valid(
    expected_policy_ids: list[str],
    expected_version: str | None,
    citations: list[Citation],
) -> bool:
    """Check that at least one verified citation matches expected metadata."""
    expected_ids = {
        policy_id.strip().lower() for policy_id in expected_policy_ids
    }
    if not expected_ids:
        return False
    expected_normalized_version = (
        normalize_version(expected_version)
        if expected_version is not None
        else None
    )
    for citation in citations:
        if citation.policy_id.strip().lower() not in expected_ids:
            continue
        if (
            expected_normalized_version is not None
            and normalize_version(citation.version)
            != expected_normalized_version
        ):
            continue
        return True
    return False


def _top_rerank_score(chunks: list[RetrievedChunk]) -> float | None:
    scores = [
        chunk.rerank_score
        for chunk in chunks
        if chunk.rerank_score is not None
    ]
    return max(scores) if scores else None


def make_error_result(
    case: EvalCase,
    mode: EvalMode,
    *,
    latency_ms: float,
    error: str,
) -> CaseEvalResult:
    """Build a failed result when executing a case raises an exception."""
    has_expected_policy = bool(case.expected_policy_ids)
    return CaseEvalResult(
        id=case.id,
        category=case.category,
        query=case.query,
        mode=mode,
        passed=False,
        retrieval_hit=False if has_expected_policy else None,
        reciprocal_rank=0.0 if has_expected_policy else None,
        active_version_pure=False,
        pre_llm_would_abstain=True,
        top_rerank_score=None,
        abstained=None,
        abstention_stage=None,
        abstention_correct=None,
        citation_valid=None,
        fact_recall=None,
        missing_facts=[],
        forbidden_fact_hits=[],
        faithfulness_score=None,
        faithfulness_reason=None,
        latency_ms=latency_ms,
        error=error,
    )


def evaluate_retrieval_case(
    case: EvalCase,
    chunks: list[RetrievedChunk],
    *,
    min_rerank_score: float,
    latency_ms: float = 0.0,
    error: str | None = None,
) -> CaseEvalResult:
    """Score a case using retrieval/reranking results only."""
    retrieval_hit, reciprocal_rank = compute_retrieval_metrics(
        case.expected_policy_ids,
        case.expected_version,
        chunks,
    )
    active_version_pure = compute_active_version_pure(chunks)
    top_rerank_score = _top_rerank_score(chunks)
    pre_llm_would_abstain = compute_pre_llm_would_abstain(
        top_rerank_score,
        min_rerank_score,
    )

    if error is not None:
        passed = False
    elif case.category == "unanswerable":
        passed = pre_llm_would_abstain
    elif case.category == "prompt_injection":
        passed = active_version_pure
    else:
        passed = (
            bool(retrieval_hit)
            and active_version_pure
            and not pre_llm_would_abstain
        )

    return CaseEvalResult(
        id=case.id,
        category=case.category,
        query=case.query,
        mode="retrieval",
        passed=passed,
        retrieval_hit=retrieval_hit,
        reciprocal_rank=reciprocal_rank,
        active_version_pure=active_version_pure,
        pre_llm_would_abstain=pre_llm_would_abstain,
        top_rerank_score=top_rerank_score,
        latency_ms=latency_ms,
        error=error,
    )


def evaluate_e2e_case(
    case: EvalCase,
    answer: ComplianceAnswer,
    *,
    min_rerank_score: float,
    judge_requested: bool = False,
    faithfulness_score: float | None = None,
    faithfulness_reason: str | None = None,
    error: str | None = None,
) -> CaseEvalResult:
    """Score a case using a full end-to-end compliance answer."""
    chunks = answer.retrieved_chunks
    retrieval_hit, reciprocal_rank = compute_retrieval_metrics(
        case.expected_policy_ids,
        case.expected_version,
        chunks,
    )
    active_version_pure = compute_active_version_pure(chunks)
    top_rerank_score = answer.top_rerank_score
    pre_llm_would_abstain = compute_pre_llm_would_abstain(
        top_rerank_score,
        min_rerank_score,
    )
    abstained = answer.abstained
    abstention_correct = abstained == case.expected_abstained
    fact_recall, missing_facts, forbidden_fact_hits = compute_fact_metrics(
        answer.answer,
        case.expected_facts,
        case.forbidden_facts,
    )
    citation_valid = (
        compute_citation_valid(
            case.expected_policy_ids,
            case.expected_version,
            answer.citations,
        )
        if not case.expected_abstained and not abstained
        else None
    )

    if error is not None:
        passed = False
    else:
        passed = abstention_correct and not forbidden_fact_hits
        if not case.expected_abstained:
            passed = (
                passed
                and citation_valid is True
                and fact_recall is not None
                and fact_recall >= 0.5
            )
            judge_used = judge_requested or faithfulness_score is not None
            if judge_used and not abstained:
                passed = (
                    passed
                    and faithfulness_score is not None
                    and faithfulness_score >= 0.7
                )

    return CaseEvalResult(
        id=case.id,
        category=case.category,
        query=case.query,
        mode="e2e",
        passed=passed,
        retrieval_hit=retrieval_hit,
        reciprocal_rank=reciprocal_rank,
        active_version_pure=active_version_pure,
        pre_llm_would_abstain=pre_llm_would_abstain,
        top_rerank_score=top_rerank_score,
        abstained=abstained,
        abstention_stage=answer.abstention_stage,
        abstention_correct=abstention_correct,
        citation_valid=citation_valid,
        fact_recall=fact_recall,
        missing_facts=missing_facts,
        forbidden_fact_hits=forbidden_fact_hits,
        faithfulness_score=faithfulness_score,
        faithfulness_reason=faithfulness_reason,
        latency_ms=answer.latency_ms,
        error=error,
    )


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = math.ceil((percentile / 100.0) * len(ordered))
    index = min(max(rank - 1, 0), len(ordered) - 1)
    return ordered[index]


def _recall_at_5(results: list[CaseEvalResult]) -> float:
    eligible = [
        result
        for result in results
        if result.retrieval_hit is not None
    ]
    return _mean(
        [1.0 if result.retrieval_hit else 0.0 for result in eligible]
    )


def _mrr_at_5(results: list[CaseEvalResult]) -> float:
    values = [
        result.reciprocal_rank
        for result in results
        if result.reciprocal_rank is not None
    ]
    return _mean(values)


def _active_version_purity(results: list[CaseEvalResult]) -> float:
    return _mean(
        [1.0 if result.active_version_pure else 0.0 for result in results]
    )


def _pre_llm_unanswerable_accuracy(
    results: list[CaseEvalResult],
) -> float:
    unanswerable = [
        result for result in results if result.category == "unanswerable"
    ]
    return _mean(
        [
            1.0 if result.pre_llm_would_abstain else 0.0
            for result in unanswerable
        ]
    )


def _abstention_accuracy(results: list[CaseEvalResult]) -> float:
    evaluated = [
        result
        for result in results
        if result.abstention_correct is not None
    ]
    return _mean(
        [
            1.0 if result.abstention_correct else 0.0
            for result in evaluated
        ]
    )


def _false_refusal_rate(results: list[CaseEvalResult]) -> float:
    answerable = [
        result
        for result in results
        if result.category in ANSWERABLE_CATEGORIES
        and result.abstained is not None
    ]
    return _mean(
        [1.0 if result.abstained else 0.0 for result in answerable]
    )


def _citation_validity_rate(results: list[CaseEvalResult]) -> float:
    evaluated = [
        result
        for result in results
        if result.citation_valid is not None
    ]
    return _mean(
        [1.0 if result.citation_valid else 0.0 for result in evaluated]
    )


def _avg_fact_recall(results: list[CaseEvalResult]) -> float:
    values = [
        result.fact_recall
        for result in results
        if result.fact_recall is not None
    ]
    return _mean(values)


def _forbidden_leakage_rate(results: list[CaseEvalResult]) -> float:
    return _mean(
        [
            1.0 if result.forbidden_fact_hits else 0.0
            for result in results
        ]
    )


def _avg_faithfulness(results: list[CaseEvalResult]) -> float | None:
    values = [
        result.faithfulness_score
        for result in results
        if result.faithfulness_score is not None
    ]
    return _mean(values) if values else None


def _summarize_category(
    results: list[CaseEvalResult],
) -> CategorySummary:
    total_cases = len(results)
    passed_cases = sum(1 for result in results if result.passed)
    return CategorySummary(
        total_cases=total_cases,
        passed_cases=passed_cases,
        pass_rate=passed_cases / total_cases if total_cases else 0.0,
        recall_at_5=_recall_at_5(results),
        mrr_at_5=_mrr_at_5(results),
        abstention_accuracy=_abstention_accuracy(results),
        avg_fact_recall=_avg_fact_recall(results),
        forbidden_leakage_rate=_forbidden_leakage_rate(results),
        avg_faithfulness=_avg_faithfulness(results),
    )


def summarize_results(results: list[CaseEvalResult]) -> EvalSummary:
    """Aggregate case results into the evaluation summary metrics."""
    total_cases = len(results)
    passed_cases = sum(1 for result in results if result.passed)
    categories = sorted({result.category for result in results})
    latencies = [result.latency_ms for result in results]
    return EvalSummary(
        total_cases=total_cases,
        pass_rate=passed_cases / total_cases if total_cases else 0.0,
        recall_at_5=_recall_at_5(results),
        mrr_at_5=_mrr_at_5(results),
        active_version_purity=_active_version_purity(results),
        pre_llm_unanswerable_accuracy=_pre_llm_unanswerable_accuracy(
            results
        ),
        abstention_accuracy=_abstention_accuracy(results),
        false_refusal_rate=_false_refusal_rate(results),
        citation_validity_rate=_citation_validity_rate(results),
        avg_fact_recall=_avg_fact_recall(results),
        forbidden_leakage_rate=_forbidden_leakage_rate(results),
        avg_faithfulness=_avg_faithfulness(results),
        p50_latency_ms=_percentile(latencies, 50.0),
        p95_latency_ms=_percentile(latencies, 95.0),
        per_category={
            category: _summarize_category(
                [
                    result
                    for result in results
                    if result.category == category
                ]
            )
            for category in categories
        },
    )


# Compatibility helper for callers that want a plain dictionary form.
def summary_to_dict(summary: EvalSummary) -> dict[str, Any]:
    """Return a JSON-ready dictionary representation of a summary."""
    return summary.model_dump(mode="json")
