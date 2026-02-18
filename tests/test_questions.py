"""Unit tests for the question bank loader."""

import pytest

from src.questions import (
    DIMENSIONS_ORDER,
    get_all_dimensions,
    get_dimension_questions,
    load_questions,
    score_dimension_responses,
    score_response,
)


class TestLoadQuestions:
    def test_loads_all_dimensions(self):
        questions = load_questions()
        assert set(questions.keys()) == set(DIMENSIONS_ORDER)

    def test_total_question_count(self):
        questions = load_questions()
        total = sum(len(qs) for qs in questions.values())
        assert total == 34, f"Expected 34 questions, got {total}"

    def test_each_dimension_has_questions(self):
        questions = load_questions()
        for dim in DIMENSIONS_ORDER:
            assert len(questions[dim]) >= 6, f"{dim} has fewer than 6 questions"

    def test_question_structure(self):
        questions = load_questions()
        for dim, qs in questions.items():
            for q in qs:
                assert "id" in q, f"Missing id in {dim}"
                assert "text" in q, f"Missing text in {dim}"
                assert "type" in q, f"Missing type in {dim}"
                assert "signal" in q, f"Missing signal in {dim}"
                assert "options" in q, f"Missing options in {dim}"

    def test_unique_question_ids(self):
        questions = load_questions()
        all_ids = []
        for qs in questions.values():
            all_ids.extend(q["id"] for q in qs)
        assert len(all_ids) == len(set(all_ids)), "Duplicate question IDs found"


class TestGetDimensionQuestions:
    def test_returns_questions_for_skills(self):
        qs = get_dimension_questions("skills")
        assert len(qs) == 7

    def test_returns_empty_for_unknown(self):
        qs = get_dimension_questions("nonexistent")
        assert qs == []


class TestGetAllDimensions:
    def test_returns_five_dimensions(self):
        dims = get_all_dimensions()
        assert len(dims) == 5
        assert dims == DIMENSIONS_ORDER


class TestScoreResponse:
    def test_select_question_scoring(self):
        q = {
            "type": "select",
            "options": [
                {"label": "None", "score": 0},
                {"label": "Some", "score": 2},
                {"label": "Full", "score": 4},
            ],
        }
        assert score_response(q, "None") == 0
        assert score_response(q, "Some") == 2
        assert score_response(q, "Full") == 4

    def test_select_unknown_answer(self):
        q = {"type": "select", "options": [{"label": "A", "score": 1}]}
        assert score_response(q, "Unknown") == 0

    def test_multiselect_scoring(self):
        q = {
            "type": "multiselect",
            "options": [
                {"label": "None / Unknown", "score": 0},
                {"label": "SOC 2", "score": 1},
                {"label": "GDPR / CCPA", "score": 1},
                {"label": "HIPAA", "score": 1},
            ],
        }
        assert score_response(q, ["SOC 2", "GDPR / CCPA"]) == 2
        assert score_response(q, ["SOC 2", "GDPR / CCPA", "HIPAA"]) == 3
        assert score_response(q, ["None / Unknown"]) == 0

    def test_multiselect_caps_at_4(self):
        q = {
            "type": "multiselect",
            "options": [
                {"label": "A", "score": 1},
                {"label": "B", "score": 1},
                {"label": "C", "score": 1},
                {"label": "D", "score": 1},
                {"label": "E", "score": 1},
            ],
        }
        assert score_response(q, ["A", "B", "C", "D", "E"]) == 4


class TestScoreDimensionResponses:
    def test_full_dimension_scoring(self):
        qs = get_dimension_questions("skills")
        # Answer every question with the highest option
        answers = {}
        for q in qs:
            last_opt = q["options"][-1]
            answers[q["id"]] = last_opt["label"]

        signals, score = score_dimension_responses("skills", answers)
        assert len(signals) == 7
        assert score == 100.0

    def test_empty_answers_gives_zero(self):
        signals, score = score_dimension_responses("skills", {})
        assert score == 0.0
        assert all(v == 0 for v in signals.values())

    def test_partial_answers(self):
        qs = get_dimension_questions("infrastructure")
        # Answer only first question with mid-range
        first_q = qs[0]
        mid_opt = first_q["options"][2]
        answers = {first_q["id"]: mid_opt["label"]}

        signals, score = score_dimension_responses("infrastructure", answers)
        assert 0 < score < 100
