"""Unit tests for roadmap parsing (no API calls)."""

import json

import pytest

from src.roadmap import parse_roadmap_response
from src.schemas import Roadmap


VALID_RESPONSE = json.dumps({
    "executive_summary": "Test Corp is in the early stages of AI adoption.",
    "priority_actions": [
        {
            "action": "Establish AI governance framework",
            "timeline": "30 days",
            "owner": "CTO",
            "dimension_addressed": "governance",
        },
        {
            "action": "Hire data engineers",
            "timeline": "60 days",
            "owner": "VP Engineering",
            "dimension_addressed": "skills",
        },
        {
            "action": "Deploy Bedrock pilot",
            "timeline": "90 days",
            "owner": "ML Lead",
            "dimension_addressed": "infrastructure",
        },
    ],
    "roadmap": {
        "phase_1_quick_wins": [
            {"action": "Set up Bedrock access", "timeline": "Week 1-2", "impact": "Enables experimentation"},
        ],
        "phase_2_foundation": [
            {"action": "Build data pipeline", "timeline": "Week 3-6", "impact": "Production-ready data flow"},
        ],
        "phase_3_scale": [
            {"action": "Scale to 3 use cases", "timeline": "Week 7-12", "impact": "Broad organizational impact"},
        ],
    },
    "training_paths": {
        "executives": ["AI strategy workshop", "ROI measurement framework"],
        "engineers": ["Bedrock fundamentals", "Prompt engineering"],
        "data_team": ["MLOps best practices", "Model evaluation"],
    },
    "risk_factors": [
        {"risk": "Data quality issues", "likelihood": "high", "mitigation": "Invest in data governance"},
        {"risk": "Talent retention", "likelihood": "medium", "mitigation": "Competitive compensation"},
        {"risk": "Vendor lock-in", "likelihood": "low", "mitigation": "Multi-cloud strategy"},
    ],
    "industry_benchmark": "Test Corp scores above average for technology companies of similar size.",
    "training_resources": [
        {
            "title": "Amazon Bedrock Getting Started",
            "url": "https://explore.skillbuilder.aws/learn/course/external/view/elearning/17508/amazon-bedrock-getting-started",
            "provider": "AWS Skill Builder",
            "role": "engineers",
            "rationale": "Foundational course for the recommended Bedrock deployment",
        },
        {
            "title": "AWS Certified AI Practitioner",
            "url": "https://aws.amazon.com/certification/certified-ai-practitioner/",
            "provider": "AWS",
            "role": "engineers",
            "rationale": "Validates baseline AI knowledge across the engineering team",
        },
    ],
    "regulatory_considerations": [
        "GDPR Article 22 requires right to explanation for automated decisions affecting EU customers",
        "SOC 2 Type II controls must extend to AI model deployment pipelines",
        "EU AI Act risk classification needed before deploying customer-facing AI systems",
    ],
    "cost_guidance": "Based on Tier 2 patterns, expect $200K-$500K/year investment covering Bedrock/SageMaker compute, structured training programs, and 2-5 dedicated AI team members.",
})


class TestParseRoadmapResponse:
    def test_valid_json(self):
        roadmap = parse_roadmap_response(VALID_RESPONSE)
        assert isinstance(roadmap, Roadmap)
        assert "early stages" in roadmap.executive_summary

    def test_strips_code_fences(self):
        wrapped = f"```json\n{VALID_RESPONSE}\n```"
        roadmap = parse_roadmap_response(wrapped)
        assert isinstance(roadmap, Roadmap)

    def test_priority_actions(self):
        roadmap = parse_roadmap_response(VALID_RESPONSE)
        assert len(roadmap.priority_actions) == 3
        assert roadmap.priority_actions[0].owner == "CTO"

    def test_roadmap_phases(self):
        roadmap = parse_roadmap_response(VALID_RESPONSE)
        assert "phase_1_quick_wins" in roadmap.roadmap
        assert len(roadmap.roadmap["phase_1_quick_wins"]) >= 1

    def test_training_paths(self):
        roadmap = parse_roadmap_response(VALID_RESPONSE)
        assert "executives" in roadmap.training_paths
        assert len(roadmap.training_paths["engineers"]) >= 1

    def test_risk_factors(self):
        roadmap = parse_roadmap_response(VALID_RESPONSE)
        assert len(roadmap.risk_factors) == 3
        assert roadmap.risk_factors[0].likelihood == "high"

    def test_invalid_json_raises(self):
        with pytest.raises(Exception):
            parse_roadmap_response("not json at all")

    def test_missing_fields_raises(self):
        with pytest.raises(Exception):
            parse_roadmap_response('{"executive_summary": "incomplete"}')

    # V2 tests
    def test_training_resources(self):
        roadmap = parse_roadmap_response(VALID_RESPONSE)
        assert len(roadmap.training_resources) == 2
        assert roadmap.training_resources[0].url.startswith("http")
        assert roadmap.training_resources[0].provider == "AWS Skill Builder"

    def test_regulatory_considerations(self):
        roadmap = parse_roadmap_response(VALID_RESPONSE)
        assert len(roadmap.regulatory_considerations) == 3
        assert "GDPR" in roadmap.regulatory_considerations[0]

    def test_cost_guidance(self):
        roadmap = parse_roadmap_response(VALID_RESPONSE)
        assert "Tier 2" in roadmap.cost_guidance
        assert "$200K" in roadmap.cost_guidance

    def test_v2_fields_optional(self):
        """V2 fields should be optional for backward compatibility."""
        minimal = json.dumps({
            "executive_summary": "Summary",
            "priority_actions": [{"action": "Act", "timeline": "30d", "owner": "CTO", "dimension_addressed": "skills"}],
            "roadmap": {"phase_1": [{"action": "Do", "timeline": "1w", "impact": "High"}]},
            "training_paths": {"executives": ["Course"]},
            "risk_factors": [{"risk": "Risk", "likelihood": "low", "mitigation": "Fix"}],
            "industry_benchmark": "Benchmark",
        })
        roadmap = parse_roadmap_response(minimal)
        assert roadmap.training_resources == []
        assert roadmap.regulatory_considerations == []
        assert roadmap.cost_guidance == ""
