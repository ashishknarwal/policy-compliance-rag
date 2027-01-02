"""Pydantic schema and loader for the golden evaluation dataset."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class EvalCase(BaseModel):
    """One corpus-verified golden evaluation case."""

    id: str = Field(pattern=r"^EVAL-\d{3}$")
    category: Literal[
        "factual",
        "table_threshold",
        "version_conflict",
        "unanswerable",
        "prompt_injection",
    ]
    query: str
    expected_abstained: bool
    expected_policy_ids: list[str]
    expected_version: str | None = None
    expected_facts: list[str]
    forbidden_facts: list[str]
    notes: str


def load_golden_dataset(
    path: Path = Path("evals/golden_dataset.jsonl"),
) -> list[EvalCase]:
    """Load and validate JSONL golden evaluation cases from disk."""
    cases: list[EvalCase] = []
    with path.open(encoding="utf-8") as dataset_file:
        for line in dataset_file:
            stripped_line = line.strip()
            if not stripped_line:
                continue
            cases.append(EvalCase.model_validate_json(stripped_line))
    return cases
