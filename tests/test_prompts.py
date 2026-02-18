"""Unit tests for prompt building."""

import json

from src.prompts import build_prompt
from src.schemas import OrganizationInput
from src.scoring import run_assessment


def _make_result():
    inp = OrganizationInput(
        name="Test Corp",
        industry="financial_services",
        size="5K-10K",
        ai_maturity="experimenting",
        primary_goal="cost_reduction",
        engineering_team_size=500,
        data_team_size=30,
        cloud_providers=["aws", "azure"],
        ai_tools=["Bedrock", "SageMaker"],
        annual_budget="1M-5M",
        governance_framework="documented",
        change_management="structured",
    )
    return run_assessment(inp)


class TestBuildPrompt:
    def test_returns_system_and_user(self):
        system, user = build_prompt(_make_result())
        assert isinstance(system, str)
        assert isinstance(user, str)
        assert len(system) > 50
        assert len(user) > 100

    def test_system_includes_industry(self):
        system, _ = build_prompt(_make_result())
        assert "Financial Services" in system

    def test_system_includes_knowledge_base_instructions(self):
        system, _ = build_prompt(_make_result())
        assert "CITE" in system
        assert "Knowledge Base" in system

    def test_user_includes_scores(self):
        result = _make_result()
        _, user = build_prompt(result)
        assert f"{result.composite_score}/100" in user
        assert result.tier_label in user

    def test_user_includes_lowest_dimensions(self):
        result = _make_result()
        _, user = build_prompt(result)
        sorted_dims = sorted(result.dimensions, key=lambda d: d.score)
        lowest_name = sorted_dims[0].name.replace("_", " ").title()
        assert lowest_name in user

    def test_user_includes_org_details(self):
        _, user = build_prompt(_make_result())
        assert "Financial Services" in user
        assert "5K-10K" in user
        assert "Experimenting" in user

    def test_schema_present(self):
        _, user = build_prompt(_make_result())
        assert "schema" in user.lower()
        assert "executive_summary" in user

    def test_knowledge_base_in_prompt(self):
        _, user = build_prompt(_make_result())
        assert "Training Resources" in user
        assert "http" in user
        assert "Regulatory Context" in user

    def test_signal_breakdown_in_prompt(self):
        _, user = build_prompt(_make_result())
        assert "Signal-Level Breakdown" in user
        assert "/4" in user

    def test_training_resources_schema(self):
        _, user = build_prompt(_make_result())
        assert "training_resources" in user

    def test_regulatory_considerations_schema(self):
        _, user = build_prompt(_make_result())
        assert "regulatory_considerations" in user

    def test_cost_guidance_schema(self):
        _, user = build_prompt(_make_result())
        assert "cost_guidance" in user
