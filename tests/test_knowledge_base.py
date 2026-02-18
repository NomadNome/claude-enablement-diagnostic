"""Unit tests for the knowledge base loader."""

import pytest

from src.knowledge_base import (
    get_implementation_pattern,
    get_regulations,
    get_resources_for_prompt,
    get_training_resources,
)


class TestTrainingResources:
    def test_returns_all_resources(self):
        resources = get_training_resources()
        assert len(resources) >= 25

    def test_filter_by_dimension(self):
        resources = get_training_resources(dimension="governance")
        assert len(resources) >= 3
        for r in resources:
            assert "governance" in r["dimensions"]

    def test_filter_by_role(self):
        resources = get_training_resources(role="executives")
        assert len(resources) >= 3
        for r in resources:
            assert "executives" in r["roles"]

    def test_filter_by_tier(self):
        resources = get_training_resources(tier=1)
        assert len(resources) >= 3
        for r in resources:
            assert 1 in r["tier_relevance"]

    def test_combined_filters(self):
        resources = get_training_resources(dimension="skills", role="engineers", tier=2)
        for r in resources:
            assert "skills" in r["dimensions"]
            assert "engineers" in r["roles"]
            assert 2 in r["tier_relevance"]

    def test_resource_has_url(self):
        resources = get_training_resources()
        for r in resources:
            assert r.get("url"), f"Resource {r['id']} missing URL"
            assert r["url"].startswith("http")


class TestRegulations:
    def test_financial_services_regulations(self):
        regs = get_regulations("financial_services")
        assert len(regs) >= 5  # industry-specific + cross-industry
        names = [r["name"] for r in regs]
        assert any("SOX" in n for n in names)

    def test_government_regulations(self):
        regs = get_regulations("government")
        names = [r["name"] for r in regs]
        assert any("FedRAMP" in n for n in names)
        assert any("NIST" in n for n in names)

    def test_technology_regulations(self):
        regs = get_regulations("technology")
        names = [r["name"] for r in regs]
        assert any("GDPR" in n for n in names)

    def test_cross_industry_included(self):
        regs = get_regulations("technology")
        # Should include cross_industry regs
        ids = [r["id"] for r in regs]
        assert any("cross" in rid for rid in ids)

    def test_unknown_industry(self):
        regs = get_regulations("unknown_industry")
        # Should still get cross-industry regs
        assert len(regs) >= 2


class TestImplementationPatterns:
    def test_all_tiers_exist(self):
        for tier in (1, 2, 3, 4):
            pattern = get_implementation_pattern(tier)
            assert pattern, f"Tier {tier} pattern missing"
            assert "name" in pattern
            assert "cost_model" in pattern
            assert "recommended_services" in pattern

    def test_tier_1_foundation(self):
        p = get_implementation_pattern(1)
        assert "Foundation" in p["name"]
        assert "$50K" in p["cost_model"]["range"]

    def test_tier_4_optimization(self):
        p = get_implementation_pattern(4)
        assert "Optimization" in p["name"]
        assert "$2M" in p["cost_model"]["range"]


class TestResourcesForPrompt:
    def test_returns_nonempty_string(self):
        result = get_resources_for_prompt("technology", 2, ["skills", "infrastructure"])
        assert len(result) > 100
        assert "Training Resources" in result
        assert "http" in result

    def test_includes_regulations(self):
        result = get_resources_for_prompt("financial_services", 2, ["governance"])
        assert "Regulatory Context" in result

    def test_includes_implementation_pattern(self):
        result = get_resources_for_prompt("technology", 1, ["skills"])
        assert "Implementation Pattern" in result
