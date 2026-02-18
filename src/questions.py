"""Question bank loader — loads assessment questions from YAML config."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

_CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"
_questions: dict | None = None

DIMENSIONS_ORDER = ["skills", "infrastructure", "governance", "use_case", "change"]

DIMENSION_DISPLAY = {
    "skills": "Skills Readiness",
    "infrastructure": "Infrastructure Maturity",
    "governance": "Governance & Compliance",
    "use_case": "Use Case Pipeline",
    "change": "Change Readiness",
}


def _load_questions() -> dict[str, list[dict]]:
    global _questions
    if _questions is None:
        with open(_CONFIG_DIR / "questions.yaml") as f:
            _questions = yaml.safe_load(f)
    return _questions


def load_questions() -> dict[str, list[dict]]:
    """Return the full question bank organized by dimension."""
    return _load_questions()


def get_dimension_questions(dimension: str) -> list[dict]:
    """Return questions for a single dimension."""
    questions = _load_questions()
    return questions.get(dimension, [])


def get_all_dimensions() -> list[str]:
    """Return ordered dimension list."""
    return list(DIMENSIONS_ORDER)


def score_response(question: dict, answer: Any) -> int:
    """Score a single response (0-4).

    For multiselect questions, score = min(count_of_selected, 4).
    For select questions, return the score of the chosen option.
    """
    if question.get("type") == "multiselect":
        if isinstance(answer, list):
            # Count non-zero selections
            count = sum(1 for a in answer if a != "None / Unknown")
            return min(count, 4)
        return 0

    # select type — match label to score
    for opt in question.get("options", []):
        if opt["label"] == answer:
            return opt["score"]

    return 0


def score_dimension_responses(
    dimension: str, answers: dict[str, Any]
) -> tuple[dict[str, int], float]:
    """Score all responses for a dimension.

    Args:
        dimension: dimension key
        answers: dict of question_id -> answer value

    Returns:
        (signal_scores, weighted_normalized_score)
        signal_scores: {signal_name: score_0_to_4}
        weighted_normalized_score: 0-100 float
    """
    questions = get_dimension_questions(dimension)
    signal_scores: dict[str, int] = {}
    weighted_sum = 0.0
    weight_total = 0.0

    for q in questions:
        qid = q["id"]
        if qid in answers:
            raw = score_response(q, answers[qid])
        else:
            raw = 0
        signal_scores[q["signal"]] = raw
        w = q.get("weight", 1.0)
        weighted_sum += raw * w
        weight_total += 4 * w  # max per signal is 4

    normalized = round((weighted_sum / weight_total) * 100, 1) if weight_total > 0 else 0.0
    return signal_scores, normalized
