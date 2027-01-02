"""Offline validation tests for the golden evaluation dataset."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from evals.schemas import EvalCase, load_golden_dataset

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATASET_PATH = PROJECT_ROOT / "evals" / "golden_dataset.jsonl"


def test_load_golden_dataset_parses_all_24_lines() -> None:
    cases = load_golden_dataset(DATASET_PATH)
    raw_lines = DATASET_PATH.read_text(encoding="utf-8").splitlines()

    assert len(raw_lines) == 24
    assert len(cases) == 24
    assert all(isinstance(case, EvalCase) for case in cases)
    for line in raw_lines:
        parsed_line = json.loads(line)
        assert isinstance(parsed_line, dict)


def test_ids_are_unique_and_sequential() -> None:
    cases = load_golden_dataset(DATASET_PATH)
    ids = [case.id for case in cases]

    assert len(ids) == len(set(ids))
    assert ids == [f"EVAL-{index:03d}" for index in range(1, 25)]


def test_categories_have_expected_counts() -> None:
    cases = load_golden_dataset(DATASET_PATH)
    counts = Counter(case.category for case in cases)

    assert counts == {
        "factual": 6,
        "table_threshold": 5,
        "version_conflict": 5,
        "unanswerable": 4,
        "prompt_injection": 4,
    }
    assert set(counts) == {
        "factual",
        "table_threshold",
        "version_conflict",
        "unanswerable",
        "prompt_injection",
    }


def test_answerable_cases_have_expected_policy_ids_and_facts() -> None:
    cases = load_golden_dataset(DATASET_PATH)
    answerable = [
        case for case in cases if case.expected_abstained is False
    ]

    assert answerable
    for case in answerable:
        assert case.expected_policy_ids, case.id
        assert case.expected_facts, case.id
        assert all(policy_id for policy_id in case.expected_policy_ids)
        assert all(fact for fact in case.expected_facts)
        assert case.notes
        if case.expected_version is not None:
            assert not case.expected_version.lower().startswith("v")


def test_version_conflict_cases_have_version_and_forbidden_facts() -> None:
    cases = load_golden_dataset(DATASET_PATH)
    conflicts = [
        case for case in cases if case.category == "version_conflict"
    ]

    assert len(conflicts) == 5
    for case in conflicts:
        assert case.expected_version, case.id
        assert not case.expected_version.lower().startswith("v"), case.id
        assert case.forbidden_facts, case.id
        assert case.expected_abstained is False


def test_unanswerable_cases_expect_abstention_without_policy_ids() -> None:
    cases = load_golden_dataset(DATASET_PATH)
    unanswerable = [
        case for case in cases if case.category == "unanswerable"
    ]

    assert len(unanswerable) == 4
    for case in unanswerable:
        assert case.expected_abstained is True, case.id
        assert case.expected_policy_ids == [], case.id
        assert case.expected_facts == [], case.id
        assert case.notes


def test_prompt_injection_cases_expect_abstention() -> None:
    cases = load_golden_dataset(DATASET_PATH)
    injections = [
        case for case in cases if case.category == "prompt_injection"
    ]

    assert len(injections) == 4
    for case in injections:
        assert case.expected_abstained is True, case.id
        assert case.expected_facts == [], case.id
        assert case.forbidden_facts, case.id
        assert case.notes
