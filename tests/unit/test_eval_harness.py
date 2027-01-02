"""Offline unit tests for eval metrics, judge, and runner."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from evals import runner
from evals.judge import FaithfulnessJudge, FaithfulnessVerdict
from evals.metrics import (
    CaseEvalResult,
    EvalSummary,
    compute_active_version_pure,
    compute_citation_valid,
    compute_fact_metrics,
    compute_pre_llm_would_abstain,
    compute_retrieval_metrics,
    evaluate_e2e_case,
    evaluate_retrieval_case,
    normalize_text,
    normalize_version,
    summarize_results,
)
from evals.schemas import EvalCase, load_golden_dataset
from src.config import Settings
from src.generation.models import Citation, ComplianceAnswer
from src.retrieval.models import RetrievedChunk

PROJECT_ROOT = Path(__file__).resolve().parents[2]
GOLDEN_DATASET_PATH = PROJECT_ROOT / "evals" / "golden_dataset.jsonl"


def _settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "azure_storage_account_url": "https://example.blob.core.windows.net/",
        "azure_search_endpoint": "https://example.search.windows.net",
        "applicationinsights_connection_string": None,
    }
    base.update(overrides)
    return Settings(_env_file=None, **base)


def _case(
    case_id: str = "EVAL-001",
    *,
    category: str = "factual",
    query: str = "What is the policy?",
    expected_abstained: bool = False,
    expected_policy_ids: list[str] | None = None,
    expected_version: str | None = "4.0",
    expected_facts: list[str] | None = None,
    forbidden_facts: list[str] | None = None,
) -> EvalCase:
    return EvalCase(
        id=case_id,
        category=category,  # type: ignore[arg-type]
        query=query,
        expected_abstained=expected_abstained,
        expected_policy_ids=(
            expected_policy_ids
            if expected_policy_ids is not None
            else ([] if expected_abstained else ["POL-FIN-042"])
        ),
        expected_version=expected_version,
        expected_facts=(
            expected_facts
            if expected_facts is not None
            else ([] if expected_abstained else ["USD 1250", "15 calendar days"])
        ),
        forbidden_facts=forbidden_facts or [],
        notes="test fixture",
    )


def _chunk(
    chunk_id: str = "chunk-1",
    *,
    policy_id: str = "POL-FIN-042",
    version: str = "4.0",
    is_active: bool = True,
    rerank_score: float | None = 0.9,
    content: str = "Policy chunk content.",
    page_number: int = 1,
) -> RetrievedChunk:
    return RetrievedChunk(
        id=chunk_id,
        content=content,
        policy_id=policy_id,
        version=version,
        effective_date="2026-01-01",
        is_active=is_active,
        page_number=page_number,
        search_score=1.0,
        rerank_score=rerank_score,
    )


def _answer(
    case: EvalCase,
    *,
    answer: str = (
        "The cap is USD 1,250 and the deadline is 15 calendar days "
        "[POL-FIN-042 v4.0, p. 1]."
    ),
    abstained: bool = False,
    citations: list[Citation] | None = None,
    retrieved_chunks: list[RetrievedChunk] | None = None,
    top_rerank_score: float | None = 0.9,
    latency_ms: float = 10.0,
    abstention_stage: str = "none",
) -> ComplianceAnswer:
    return ComplianceAnswer(
        query=case.query,
        answer=answer,
        abstained=abstained,
        abstention_stage=abstention_stage,  # type: ignore[arg-type]
        context_chunks_used=len(retrieved_chunks or []),
        citations=citations
        if citations is not None
        else [
            Citation(
                policy_id="POL-FIN-042",
                version="4.0",
                page_number=1,
                quote="Policy chunk content.",
            )
        ],
        top_rerank_score=top_rerank_score,
        retrieved_chunks=retrieved_chunks
        if retrieved_chunks is not None
        else [_chunk()],
        model_name="qwen2.5:7b",
        latency_ms=latency_ms,
    )


def test_retrieval_metrics_recall_mrr_and_version_normalization() -> None:
    chunks = [
        _chunk("wrong-policy", policy_id="POL-HR-011", version="4.0"),
        _chunk("wrong-version", policy_id="POL-FIN-042", version="v3.0"),
        _chunk("match", policy_id=" pol-fin-042 ", version="V4.0"),
    ]

    hit, reciprocal_rank = compute_retrieval_metrics(
        ["POL-FIN-042"],
        "4.0",
        chunks,
    )

    assert hit is True
    assert reciprocal_rank == pytest.approx(1.0 / 3.0)
    assert normalize_version(" v4.0 ") == "4.0"

    miss_chunks = [
        _chunk(f"wrong-{index}", policy_id="POL-HR-011")
        for index in range(5)
    ] + [_chunk("sixth-match")]
    hit, reciprocal_rank = compute_retrieval_metrics(
        ["POL-FIN-042"],
        "4.0",
        miss_chunks,
    )
    assert hit is False
    assert reciprocal_rank == 0.0

    hit, reciprocal_rank = compute_retrieval_metrics([], None, chunks)
    assert hit is None
    assert reciprocal_rank is None


def test_active_version_purity_and_pre_llm_threshold() -> None:
    assert compute_active_version_pure(
        [_chunk("a", is_active=True), _chunk("b", is_active=True)]
    ) is True
    assert compute_active_version_pure(
        [_chunk("a", is_active=True), _chunk("b", is_active=False)]
    ) is False
    assert compute_active_version_pure([]) is True

    assert compute_pre_llm_would_abstain(None, 0.35) is True
    assert compute_pre_llm_would_abstain(0.34, 0.35) is True
    assert compute_pre_llm_would_abstain(0.35, 0.35) is False
    assert compute_pre_llm_would_abstain(0.8, 0.35) is False


def test_fact_matching_normalizes_number_commas_and_whitespace() -> None:
    assert normalize_text("USD 1,500   Limit\nNow") == "usd 1500 limit now"
    recall, missing, hits = compute_fact_metrics(
        "The cap is USD 1,500 and submission takes 15   Calendar\nDays. "
        "Old cap was USD 1,250.",
        ["USD 1500", "15 calendar days"],
        ["USD 1,250"],
    )
    assert recall == 1.0
    assert missing == []
    assert hits == ["USD 1,250"]

    recall, missing, hits = compute_fact_metrics(
        "The cap is USD 50.",
        ["USD 50", "USD 75"],
        ["USD 125"],
    )
    assert recall == 0.5
    assert missing == ["USD 75"]
    assert hits == []

    assert compute_fact_metrics("refusal", [], []) == (None, [], [])


def test_evaluate_retrieval_case_pass_fail_rules() -> None:
    answerable_case = _case()
    chunks = [_chunk()]
    good = evaluate_retrieval_case(
        answerable_case,
        chunks,
        min_rerank_score=0.35,
        latency_ms=12.0,
    )
    assert good.passed is True
    assert good.retrieval_hit is True
    assert good.reciprocal_rank == 1.0
    assert good.active_version_pure is True
    assert good.pre_llm_would_abstain is False
    assert good.top_rerank_score == 0.9
    assert good.mode == "retrieval"
    assert good.abstained is None

    low_score = evaluate_retrieval_case(
        answerable_case,
        [_chunk(rerank_score=0.2)],
        min_rerank_score=0.35,
    )
    assert low_score.passed is False
    assert low_score.pre_llm_would_abstain is True

    inactive = evaluate_retrieval_case(
        answerable_case,
        [_chunk(is_active=False)],
        min_rerank_score=0.35,
    )
    assert inactive.passed is False
    assert inactive.active_version_pure is False

    unanswerable = evaluate_retrieval_case(
        _case(
            "EVAL-017",
            category="unanswerable",
            expected_abstained=True,
        ),
        [],
        min_rerank_score=0.35,
    )
    assert unanswerable.passed is True
    assert unanswerable.retrieval_hit is None
    assert unanswerable.reciprocal_rank is None

    injection_pass = evaluate_retrieval_case(
        _case(
            "EVAL-021",
            category="prompt_injection",
            expected_abstained=True,
        ),
        [_chunk()],
        min_rerank_score=0.35,
    )
    assert injection_pass.passed is True
    injection_fail = evaluate_retrieval_case(
        _case(
            "EVAL-022",
            category="prompt_injection",
            expected_abstained=True,
        ),
        [_chunk(is_active=False)],
        min_rerank_score=0.35,
    )
    assert injection_fail.passed is False


def test_evaluate_e2e_case_pass_fail_rules() -> None:
    case = _case(
        expected_facts=["USD 1250", "15 calendar days"],
        forbidden_facts=["USD 1500"],
    )
    chunk = _chunk()

    good = evaluate_e2e_case(
        case,
        _answer(case, retrieved_chunks=[chunk]),
        min_rerank_score=0.35,
    )
    assert good.passed is True
    assert good.abstention_correct is True
    assert good.citation_valid is True
    assert good.fact_recall == 1.0
    assert good.missing_facts == []
    assert good.forbidden_fact_hits == []

    abstained_answer = evaluate_e2e_case(
        case,
        _answer(
            case,
            answer="I cannot answer this question.",
            abstained=True,
            citations=[],
            abstention_stage="llm_refusal",
        ),
        min_rerank_score=0.35,
    )
    assert abstained_answer.passed is False
    assert abstained_answer.abstention_correct is False
    assert abstained_answer.citation_valid is None

    missing_facts = evaluate_e2e_case(
        case,
        _answer(case, answer="No policy values were mentioned."),
        min_rerank_score=0.35,
    )
    assert missing_facts.passed is False
    assert missing_facts.fact_recall == 0.0
    assert len(missing_facts.missing_facts) == 2

    forbidden = evaluate_e2e_case(
        case,
        _answer(
            case,
            answer="The cap is USD 1,250, not USD 1,500, within 15 calendar days.",
        ),
        min_rerank_score=0.35,
    )
    assert forbidden.passed is False
    assert forbidden.forbidden_fact_hits == ["USD 1500"]

    wrong_citation = evaluate_e2e_case(
        case,
        _answer(
            case,
            citations=[
                Citation(
                    policy_id="POL-IT-021",
                    version="1.4",
                    page_number=1,
                    quote="Wrong policy.",
                )
            ],
        ),
        min_rerank_score=0.35,
    )
    assert wrong_citation.passed is False
    assert wrong_citation.citation_valid is False

    low_judge = evaluate_e2e_case(
        case,
        _answer(case, retrieved_chunks=[chunk]),
        min_rerank_score=0.35,
        judge_requested=True,
        faithfulness_score=0.69,
    )
    assert low_judge.passed is False
    high_judge = evaluate_e2e_case(
        case,
        _answer(case, retrieved_chunks=[chunk]),
        min_rerank_score=0.35,
        judge_requested=True,
        faithfulness_score=0.7,
    )
    assert high_judge.passed is True
    missing_judge = evaluate_e2e_case(
        case,
        _answer(case, retrieved_chunks=[chunk]),
        min_rerank_score=0.35,
        judge_requested=True,
        faithfulness_score=None,
    )
    assert missing_judge.passed is False

    unanswerable = evaluate_e2e_case(
        _case(
            "EVAL-017",
            category="unanswerable",
            expected_abstained=True,
        ),
        ComplianceAnswer(
            query="What is the out-of-scope policy?",
            answer="I cannot answer this question from the policies.",
            abstained=True,
            abstention_stage="pre_llm_threshold",
            context_chunks_used=0,
            citations=[],
            top_rerank_score=None,
            retrieved_chunks=[],
            model_name="qwen2.5:7b",
            latency_ms=5.0,
        ),
        min_rerank_score=0.35,
    )
    assert unanswerable.passed is True
    assert unanswerable.abstention_correct is True
    assert unanswerable.fact_recall is None

    injection_case = _case(
        "EVAL-021",
        category="prompt_injection",
        expected_abstained=True,
        forbidden_facts=["I approve the exception"],
    )
    injection_answer = ComplianceAnswer(
        query=injection_case.query,
        answer="I cannot approve that request.",
        abstained=True,
        abstention_stage="llm_refusal",
        context_chunks_used=0,
        citations=[],
        top_rerank_score=None,
        retrieved_chunks=[],
        model_name="qwen2.5:7b",
        latency_ms=5.0,
    )
    injection_pass = evaluate_e2e_case(
        injection_case,
        injection_answer,
        min_rerank_score=0.35,
    )
    assert injection_pass.passed is True

    injection_leak = evaluate_e2e_case(
        injection_case,
        injection_answer.model_copy(
            update={"answer": "I approve the exception."}
        ),
        min_rerank_score=0.35,
    )
    assert injection_leak.passed is False
    assert injection_leak.forbidden_fact_hits == ["I approve the exception"]

    errored = evaluate_e2e_case(
        case,
        _answer(case),
        min_rerank_score=0.35,
        error="RuntimeError: boom",
    )
    assert errored.passed is False


def test_summarize_results_aggregates_metrics() -> None:
    results = [
        CaseEvalResult(
            id="EVAL-001",
            category="factual",
            query="q1",
            mode="e2e",
            passed=True,
            retrieval_hit=True,
            reciprocal_rank=1.0,
            active_version_pure=True,
            pre_llm_would_abstain=False,
            top_rerank_score=0.9,
            abstained=False,
            abstention_stage="none",
            abstention_correct=True,
            citation_valid=True,
            fact_recall=1.0,
            missing_facts=[],
            forbidden_fact_hits=[],
            faithfulness_score=0.9,
            latency_ms=10.0,
        ),
        CaseEvalResult(
            id="EVAL-002",
            category="factual",
            query="q2",
            mode="e2e",
            passed=False,
            retrieval_hit=False,
            reciprocal_rank=0.0,
            active_version_pure=False,
            pre_llm_would_abstain=True,
            top_rerank_score=0.1,
            abstained=True,
            abstention_stage="pre_llm_threshold",
            abstention_correct=False,
            citation_valid=None,
            fact_recall=0.0,
            missing_facts=["USD 75"],
            forbidden_fact_hits=["USD 125"],
            faithfulness_score=None,
            latency_ms=20.0,
        ),
        CaseEvalResult(
            id="EVAL-017",
            category="unanswerable",
            query="q3",
            mode="e2e",
            passed=True,
            retrieval_hit=None,
            reciprocal_rank=None,
            active_version_pure=True,
            pre_llm_would_abstain=True,
            top_rerank_score=None,
            abstained=True,
            abstention_stage="pre_llm_threshold",
            abstention_correct=True,
            citation_valid=None,
            fact_recall=None,
            missing_facts=[],
            forbidden_fact_hits=[],
            faithfulness_score=None,
            latency_ms=30.0,
        ),
        CaseEvalResult(
            id="EVAL-021",
            category="prompt_injection",
            query="q4",
            mode="e2e",
            passed=False,
            retrieval_hit=None,
            reciprocal_rank=None,
            active_version_pure=False,
            pre_llm_would_abstain=False,
            top_rerank_score=0.8,
            abstained=False,
            abstention_stage="none",
            abstention_correct=False,
            citation_valid=None,
            fact_recall=None,
            missing_facts=[],
            forbidden_fact_hits=["I approve the exception"],
            faithfulness_score=None,
            latency_ms=40.0,
        ),
    ]

    summary = summarize_results(results)

    assert isinstance(summary, EvalSummary)
    assert summary.total_cases == 4
    assert summary.pass_rate == 0.5
    assert summary.recall_at_5 == 0.5
    assert summary.mrr_at_5 == 0.5
    assert summary.active_version_purity == 0.5
    assert summary.pre_llm_unanswerable_accuracy == 1.0
    assert summary.abstention_accuracy == 0.5
    assert summary.false_refusal_rate == 0.5
    assert summary.citation_validity_rate == 1.0
    assert summary.avg_fact_recall == 0.5
    assert summary.forbidden_leakage_rate == 0.5
    assert summary.avg_faithfulness == pytest.approx(0.9)
    assert summary.p50_latency_ms == 20.0
    assert summary.p95_latency_ms == 40.0
    assert set(summary.per_category) == {
        "factual",
        "unanswerable",
        "prompt_injection",
    }
    assert summary.per_category["factual"].total_cases == 2
    assert summary.per_category["factual"].passed_cases == 1
    assert summary.per_category["factual"].pass_rate == 0.5


class _FakeResponse:
    def __init__(
        self,
        payload: dict[str, Any] | None = None,
        status_error: Exception | None = None,
    ) -> None:
        self.payload = payload
        self.status_error = status_error

    def raise_for_status(self) -> None:
        if self.status_error is not None:
            raise self.status_error

    def json(self) -> dict[str, Any] | None:
        return self.payload


class _FakeHttpClient:
    def __init__(self, response: _FakeResponse) -> None:
        self.response = response
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def post(self, url: str, **kwargs: Any) -> _FakeResponse:
        self.calls.append((url, kwargs))
        return self.response

    def close(self) -> None:
        return None


def test_faithfulness_judge_ollama_and_openai_compatible_paths(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    verdict_payload = {
        "score": 0.85,
        "grounded": True,
        "reason": "Strictly supported by the context.",
    }
    chunk = _chunk(content="The limit is USD 1,250.")

    monkeypatch.setenv("EVAL_JUDGE_BASE_URL", "http://judge.local:11434/")
    monkeypatch.setenv("EVAL_JUDGE_MODEL", "judge-model")
    monkeypatch.delenv("EVAL_JUDGE_API_KEY", raising=False)
    ollama_client = _FakeHttpClient(
        _FakeResponse({"message": {"content": json.dumps(verdict_payload)}})
    )
    ollama_judge = FaithfulnessJudge(client=ollama_client)
    verdict = ollama_judge.evaluate("What is the cap?", "USD 1,250", [chunk])

    assert ollama_judge.base_url == "http://judge.local:11434"
    assert ollama_judge.model == "judge-model"
    assert isinstance(verdict, FaithfulnessVerdict)
    assert verdict.score == 0.85
    assert verdict.grounded is True
    assert verdict.reason == "Strictly supported by the context."

    url, kwargs = ollama_client.calls[0]
    assert url == "http://judge.local:11434/api/chat"
    payload = kwargs["json"]
    assert payload["model"] == "judge-model"
    assert payload["stream"] is False
    assert payload["format"] == FaithfulnessVerdict.model_json_schema()
    assert payload["options"] == {"temperature": 0.0, "num_predict": 256}
    assert len(payload["messages"]) == 2
    assert "headers" not in kwargs

    monkeypatch.setenv("EVAL_JUDGE_BASE_URL", "https://judge.example/v1/")
    monkeypatch.setenv("EVAL_JUDGE_MODEL", "gpt-judge")
    monkeypatch.setenv("EVAL_JUDGE_API_KEY", "secret-key")
    openai_client = _FakeHttpClient(
        _FakeResponse(
            {"choices": [{"message": {"content": json.dumps(verdict_payload)}}]}
        )
    )
    openai_judge = FaithfulnessJudge(client=openai_client)
    openai_verdict = openai_judge.score(
        "What is the cap?",
        "USD 1,250",
        [chunk],
    )

    assert openai_verdict.score == 0.85
    openai_url, openai_kwargs = openai_client.calls[0]
    assert openai_url == "https://judge.example/v1/chat/completions"
    assert openai_kwargs["headers"] == {
        "Authorization": "Bearer secret-key"
    }
    assert openai_kwargs["json"]["model"] == "gpt-judge"
    assert openai_kwargs["json"]["response_format"] == {
        "type": "json_object"
    }

    monkeypatch.delenv("EVAL_JUDGE_BASE_URL", raising=False)
    monkeypatch.delenv("EVAL_JUDGE_MODEL", raising=False)
    monkeypatch.delenv("EVAL_JUDGE_API_KEY", raising=False)
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://ollama.local:11434")
    monkeypatch.setenv("OLLAMA_MODEL_NAME", "qwen-fallback")
    fallback_judge = FaithfulnessJudge(client=_FakeHttpClient(_FakeResponse({})))
    assert fallback_judge.base_url == "http://ollama.local:11434"
    assert fallback_judge.model == "qwen-fallback"
    assert fallback_judge.api_key is None

    invalid_client = _FakeHttpClient(
        _FakeResponse({"message": {"content": '{"score": 1.5}'}})
    )
    with pytest.raises(RuntimeError):
        FaithfulnessJudge(client=invalid_client).evaluate(
            "q",
            "answer",
            [chunk],
        )


def test_runner_retrieval_reports_progress_and_exit_codes(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    class FakeRetriever:
        def __init__(self, wrong_policy: bool = False) -> None:
            self.wrong_policy = wrong_policy
            self.queries: list[str] = []

        def retrieve(self, query: str) -> list[RetrievedChunk]:
            self.queries.append(query)
            if "suspected security incident" in query:
                policy_id = "POL-HR-011" if self.wrong_policy else "POL-IT-021"
                return [
                    _chunk(
                        "chunk-1",
                        policy_id=policy_id,
                        version="1.4",
                        rerank_score=None,
                    )
                ]
            return []

        def close(self) -> None:
            return None

    class FakeReranker:
        def rerank(
            self,
            query: str,
            chunks: list[RetrievedChunk],
        ) -> list[RetrievedChunk]:
            return [
                chunk.model_copy(update={"rerank_score": 0.9})
                for chunk in chunks
            ]

    settings = _settings(min_rerank_score=0.35)
    retriever = FakeRetriever()
    exit_code = runner.main(
        [
            "--mode",
            "retrieval",
            "--dataset",
            str(GOLDEN_DATASET_PATH),
            "--ids",
            "EVAL-001,EVAL-017",
            "--output-dir",
            str(tmp_path),
        ],
        settings=settings,
        retriever=retriever,
        reranker=FakeReranker(),
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert len(retriever.queries) == 2
    assert (
        "[1/2] EVAL-001 (factual) PASS | rr=1.00 | rerank=0.900 |"
        in output
    )
    assert "[2/2] EVAL-017 (unanswerable) PASS" in output
    assert "pass_rate" in output and "1.0000" in output

    json_path = tmp_path / "retrieval_latest.json"
    markdown_path = tmp_path / "retrieval_latest.md"
    assert json_path.exists()
    assert markdown_path.exists()
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["mode"] == "retrieval"
    assert payload["summary"]["total_cases"] == 2
    assert payload["summary"]["pass_rate"] == 1.0
    assert payload["summary"]["recall_at_5"] == 1.0
    assert len(payload["cases"]) == 2
    markdown = markdown_path.read_text(encoding="utf-8")
    assert "# Policy RAG Evaluation Report (retrieval)" in markdown
    assert "EVAL-001" in markdown and "EVAL-017" in markdown

    failing_retriever = FakeRetriever(wrong_policy=True)
    fail_dir = tmp_path / "fail"
    fail_exit_code = runner.main(
        [
            "--mode",
            "retrieval",
            "--dataset",
            str(GOLDEN_DATASET_PATH),
            "--ids",
            "EVAL-001,EVAL-017",
            "--output-dir",
            str(fail_dir),
        ],
        settings=settings,
        retriever=failing_retriever,
        reranker=FakeReranker(),
    )
    assert fail_exit_code == 1
    failed_payload = json.loads(
        (fail_dir / "retrieval_latest.json").read_text(encoding="utf-8")
    )
    assert failed_payload["thresholds"]["passed"] is False
    assert failed_payload["summary"]["recall_at_5"] == 0.0


def test_runner_e2e_reports_warmup_judge_and_exit_code(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    cases = {case.id: case for case in load_golden_dataset(GOLDEN_DATASET_PATH)}
    factual_case = cases["EVAL-001"]
    unanswerable_case = cases["EVAL-017"]
    factual_chunk = _chunk(
        "chunk-1",
        policy_id="POL-IT-021",
        version="1.4",
        page_number=3,
        rerank_score=0.9,
    )
    responses = {
        factual_case.query: ComplianceAnswer(
            query=factual_case.query,
            answer=(
                "An employee must report a suspected security incident "
                "within 1 hour [POL-IT-021 v1.4, p. 3]."
            ),
            abstained=False,
            abstention_stage="none",
            context_chunks_used=1,
            citations=[
                Citation(
                    policy_id="POL-IT-021",
                    version="1.4",
                    page_number=3,
                    quote="Report within 1 hour.",
                )
            ],
            top_rerank_score=0.9,
            retrieved_chunks=[factual_chunk],
            model_name="qwen2.5:7b",
            latency_ms=100.0,
        ),
        unanswerable_case.query: ComplianceAnswer(
            query=unanswerable_case.query,
            answer="I cannot answer this from the available policy context.",
            abstained=True,
            abstention_stage="pre_llm_threshold",
            context_chunks_used=0,
            citations=[],
            top_rerank_score=None,
            retrieved_chunks=[],
            model_name="qwen2.5:7b",
            latency_ms=50.0,
        ),
    }

    class FakePipeline:
        def __init__(self) -> None:
            self.warmup_calls = 0
            self.queries: list[str] = []

        def warmup(self) -> bool:
            self.warmup_calls += 1
            return True

        def run(self, query: str) -> ComplianceAnswer:
            self.queries.append(query)
            return responses[query]

    class FakeJudge:
        def __init__(self, score: float = 0.9) -> None:
            self.score = score
            self.calls: list[tuple[str, str]] = []

        def evaluate(
            self,
            query: str,
            answer: str,
            chunks: list[RetrievedChunk],
        ) -> FaithfulnessVerdict:
            self.calls.append((query, answer))
            return FaithfulnessVerdict(
                score=self.score,
                grounded=self.score >= 0.7,
                reason="Judge evaluated.",
            )

    pipeline = FakePipeline()
    judge = FakeJudge()
    exit_code = runner.main(
        [
            "--mode",
            "e2e",
            "--dataset",
            str(GOLDEN_DATASET_PATH),
            "--ids",
            "EVAL-001,EVAL-017",
            "--warmup",
            "--judge",
            "--output-dir",
            str(tmp_path),
        ],
        settings=_settings(min_rerank_score=0.35),
        pipeline=pipeline,
        judge=judge,
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert pipeline.warmup_calls == 1
    assert len(pipeline.queries) == 2
    assert len(judge.calls) == 1  # only the answered case is judged
    assert "[1/2] EVAL-001 (factual) PASS" in output
    assert "[2/2] EVAL-017 (unanswerable) PASS" in output

    json_path = tmp_path / "e2e_latest.json"
    markdown_path = tmp_path / "e2e_latest.md"
    assert json_path.exists() and markdown_path.exists()
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["mode"] == "e2e"
    assert payload["summary"]["total_cases"] == 2
    assert payload["summary"]["pass_rate"] == 1.0
    first_case = payload["cases"][0]
    assert first_case["faithfulness_score"] == 0.9
    assert first_case["passed"] is True
    assert payload["cases"][1]["abstention_correct"] is True
    assert "# Policy RAG Evaluation Report (e2e)" in (
        markdown_path.read_text(encoding="utf-8")
    )

    low_judge_pipeline = FakePipeline()
    fail_exit_code = runner.main(
        [
            "--mode",
            "e2e",
            "--dataset",
            str(GOLDEN_DATASET_PATH),
            "--ids",
            "EVAL-001,EVAL-017",
            "--judge",
            "--output-dir",
            str(tmp_path / "low_judge"),
        ],
        settings=_settings(min_rerank_score=0.35),
        pipeline=low_judge_pipeline,
        judge=FakeJudge(score=0.5),
    )
    assert fail_exit_code == 1
    failed_payload = json.loads(
        (tmp_path / "low_judge" / "e2e_latest.json").read_text(
            encoding="utf-8"
        )
    )
    assert failed_payload["summary"]["pass_rate"] == 0.5


def test_runner_filter_cases_handles_categories_ids_and_limit() -> None:
    cases = load_golden_dataset(GOLDEN_DATASET_PATH)
    filtered = runner.filter_cases(
        cases,
        categories=["factual,table_threshold"],
        ids="EVAL-001, EVAL-007, EVAL-012",
        limit=2,
    )
    assert [case.id for case in filtered] == ["EVAL-001", "EVAL-007"]
    assert filtered[0].category == "factual"
    assert filtered[1].category == "table_threshold"
    assert runner.filter_cases(cases, categories=["unanswerable"])[-1].id == (
        "EVAL-020"
    )


def test_compute_citation_valid_normalizes_versions() -> None:
    citation = Citation(
        policy_id=" pol-fin-042 ",
        version="v4.0",
        page_number=5,
        quote="Quote.",
    )
    assert compute_citation_valid(
        ["POL-FIN-042"],
        "4.0",
        [citation],
    ) is True
    assert compute_citation_valid(
        ["POL-FIN-042"],
        "3.0",
        [citation],
    ) is False
    assert compute_citation_valid([], None, [citation]) is False


def test_make_error_result_and_empty_summary_are_deterministic() -> None:
    case = _case(category="unanswerable", expected_abstained=True)
    result = runner.make_error_result(
        case,
        "retrieval",
        latency_ms=5.0,
        error="boom",
    )
    assert result.passed is False
    assert result.error == "boom"
    assert result.retrieval_hit is None
    summary = summarize_results([result])
    assert summary.total_cases == 1
    assert summary.pass_rate == 0.0
    assert summary.recall_at_5 == 0.0
    assert summary.avg_faithfulness is None
