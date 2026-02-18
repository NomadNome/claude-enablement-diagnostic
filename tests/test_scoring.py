"""Unit tests for the scoring engine."""

import pytest

from src.schemas import OrganizationInput
from src.scoring import (
    calculate_composite_score,
    calculate_dimension_scores,
    run_assessment,
    score_from_responses,
)
from src.questions import get_dimension_questions, DIMENSIONS_ORDER


def _make_input(**overrides) -> OrganizationInput:
    defaults = dict(
        name="Test Corp",
        industry="technology",
        size="1K-5K",
        ai_maturity="experimenting",
        primary_goal="operational_efficiency",
        engineering_team_size=200,
        data_team_size=20,
        cloud_providers=["aws"],
        ai_tools=["Bedrock"],
        annual_budget="500K-1M",
        governance_framework="documented",
        change_management="structured",
    )
    defaults.update(overrides)
    return OrganizationInput(**defaults)


class TestDimensionScores:
    def test_returns_five_dimensions(self):
        dims = calculate_dimension_scores(_make_input())
        assert len(dims) == 5
        names = {d.name for d in dims}
        assert names == {"skills", "infrastructure", "governance", "use_case", "change"}

    def test_scores_in_range(self):
        dims = calculate_dimension_scores(_make_input())
        for d in dims:
            assert 0 <= d.score <= 100, f"{d.name} score {d.score} out of range"

    def test_weights_sum_to_one(self):
        dims = calculate_dimension_scores(_make_input())
        total = sum(d.weight for d in dims)
        assert abs(total - 1.0) < 0.01

    def test_technology_default_weights(self):
        dims = calculate_dimension_scores(_make_input(industry="technology"))
        weight_map = {d.name: d.weight for d in dims}
        assert weight_map["skills"] == 0.25
        assert weight_map["governance"] == 0.20

    def test_financial_services_governance_boost(self):
        dims = calculate_dimension_scores(_make_input(industry="financial_services"))
        weight_map = {d.name: d.weight for d in dims}
        assert weight_map["governance"] == 0.30
        assert weight_map["skills"] == 0.15

    def test_government_governance_boost(self):
        dims = calculate_dimension_scores(_make_input(industry="government"))
        weight_map = {d.name: d.weight for d in dims}
        assert weight_map["governance"] == 0.30
        assert weight_map["infrastructure"] == 0.10

    def test_higher_maturity_raises_scores(self):
        low = calculate_dimension_scores(_make_input(ai_maturity="exploring"))
        high = calculate_dimension_scores(_make_input(ai_maturity="optimizing"))
        low_skills = next(d for d in low if d.name == "skills")
        high_skills = next(d for d in high if d.name == "skills")
        assert high_skills.score > low_skills.score

    def test_no_data_team_lowers_skills(self):
        with_team = calculate_dimension_scores(_make_input(data_team_size=50))
        without_team = calculate_dimension_scores(_make_input(data_team_size=0))
        s_with = next(d for d in with_team if d.name == "skills")
        s_without = next(d for d in without_team if d.name == "skills")
        assert s_with.score > s_without.score

    def test_signals_populated(self):
        dims = calculate_dimension_scores(_make_input())
        for d in dims:
            assert len(d.signals) > 0, f"{d.name} has no signals"

    def test_signal_labels_populated(self):
        dims = calculate_dimension_scores(_make_input())
        for d in dims:
            assert len(d.signal_labels) > 0, f"{d.name} has no signal labels"
            assert len(d.signal_labels) == len(d.signals)


class TestCompositeScore:
    def test_tier_1_foundation(self):
        dims = calculate_dimension_scores(
            _make_input(
                ai_maturity="exploring",
                data_team_size=0,
                ai_tools=[],
                cloud_providers=["on_prem"],
                annual_budget="<100K",
                governance_framework="none",
                change_management="none",
            )
        )
        score, tier, label = calculate_composite_score(dims)
        assert tier == 1
        assert label == "Foundation Building"

    def test_tier_4_optimization(self):
        dims = calculate_dimension_scores(
            _make_input(
                ai_maturity="optimizing",
                size="500-1K",
                data_team_size=100,
                engineering_team_size=200,
                ai_tools=["Bedrock", "SageMaker", "Databricks", "Custom"],
                cloud_providers=["aws", "azure"],
                annual_budget="5M+",
                governance_framework="enforced",
                change_management="mature",
            )
        )
        score, tier, label = calculate_composite_score(dims)
        assert tier >= 3  # Should be 3 or 4
        assert score > 50

    def test_composite_in_range(self):
        score, tier, label = calculate_composite_score(
            calculate_dimension_scores(_make_input())
        )
        assert 0 <= score <= 100
        assert tier in (1, 2, 3, 4)


class TestRunAssessment:
    def test_returns_assessment_result(self):
        result = run_assessment(_make_input())
        assert result.composite_score > 0
        assert len(result.dimensions) == 5
        assert result.tier in (1, 2, 3, 4)
        assert result.tier_label

    def test_deterministic(self):
        inp = _make_input()
        r1 = run_assessment(inp)
        r2 = run_assessment(inp)
        assert r1.composite_score == r2.composite_score
        for d1, d2 in zip(r1.dimensions, r2.dimensions):
            assert d1.score == d2.score

    def test_industry_differences(self):
        tech = run_assessment(_make_input(industry="technology"))
        fin = run_assessment(_make_input(industry="financial_services"))
        gov = run_assessment(_make_input(industry="government"))
        # Same inputs but different industries should produce different composites
        scores = {tech.composite_score, fin.composite_score, gov.composite_score}
        assert len(scores) >= 2, "Industries should produce different scores"


class TestResponseBasedScoring:
    def _make_full_answers(self, score_level: str = "high"):
        """Create full dimension answers. score_level: 'high' or 'low'."""
        answers = {}
        for dim in DIMENSIONS_ORDER:
            qs = get_dimension_questions(dim)
            dim_answers = {}
            for q in qs:
                if q.get("type") == "multiselect":
                    if score_level == "high":
                        dim_answers[q["id"]] = [o["label"] for o in q["options"] if o["score"] > 0]
                    else:
                        dim_answers[q["id"]] = []
                else:
                    idx = -1 if score_level == "high" else 0
                    dim_answers[q["id"]] = q["options"][idx]["label"]
            answers[dim] = dim_answers
        return answers

    def test_v2_scoring_returns_five_dimensions(self):
        answers = self._make_full_answers("high")
        dims = score_from_responses(answers, "technology")
        assert len(dims) == 5

    def test_v2_high_scores_above_v2_low_scores(self):
        high = score_from_responses(self._make_full_answers("high"), "technology")
        low = score_from_responses(self._make_full_answers("low"), "technology")
        high_composite = sum(d.score * d.weight for d in high)
        low_composite = sum(d.score * d.weight for d in low)
        assert high_composite > low_composite

    def test_v2_signals_match_question_count(self):
        answers = self._make_full_answers("high")
        dims = score_from_responses(answers, "technology")
        for dim in dims:
            expected = len(get_dimension_questions(dim.name))
            assert len(dim.signals) == expected, f"{dim.name}: expected {expected} signals, got {len(dim.signals)}"

    def test_run_assessment_with_responses(self):
        inp = _make_input()
        answers = self._make_full_answers("high")
        result = run_assessment(inp, answers)
        assert result.composite_score > 50
        assert result.tier >= 3

    def test_run_assessment_without_responses_fallback(self):
        """Without responses, should fall back to V1 profile-only scoring."""
        inp = _make_input()
        result = run_assessment(inp)
        assert result.composite_score > 0
        assert len(result.dimensions) == 5
