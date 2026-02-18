"""Assessment scoring engine — 5-dimension evaluation with industry calibration."""

from __future__ import annotations

from typing import Any

from .questions import get_dimension_questions, score_dimension_responses
from .schemas import AssessmentResult, DimensionScore, OrganizationInput
from .weights import get_industry_weights, get_regulatory_burden

# ── Signal scoring helpers (V1 profile-only fallback) ────────────────────

_MATURITY_MAP = {"exploring": 1, "experimenting": 2, "scaling": 3, "optimizing": 4}
_CHANGE_MAP = {"none": 0, "ad_hoc": 1, "structured": 3, "mature": 4}
_GOVERNANCE_MAP = {"none": 0, "informal": 1, "documented": 3, "enforced": 4}
_GOAL_MAP = {
    "innovation": 1,
    "customer_experience": 2,
    "operational_efficiency": 3,
    "revenue_growth": 4,
    "cost_reduction": 4,
}
_SIZE_COMPLEXITY = {"500-1K": 1, "1K-5K": 2, "5K-10K": 3, "10K+": 4}
_SIZE_INERTIA = {"500-1K": 4, "1K-5K": 3, "5K-10K": 2, "10K+": 1}
_BUDGET_MAP = {"<100K": 1, "100K-500K": 2, "500K-1M": 3, "1M-5M": 4, "5M+": 4}


def _data_team_ratio_score(data_size: int, eng_size: int) -> int:
    ratio = data_size / eng_size if eng_size > 0 else 0
    if ratio < 0.05:
        return 1
    if ratio < 0.15:
        return 2
    if ratio < 0.25:
        return 3
    return 4


def _tool_count_score(tools: list[str]) -> int:
    n = len(tools)
    if n == 0:
        return 1
    if n == 1:
        return 2
    if n <= 3:
        return 3
    return 4


def _cloud_score(providers: list[str]) -> int:
    if providers == ["on_prem"]:
        return 1
    has_cloud = any(p in ("aws", "azure", "gcp") for p in providers)
    cloud_count = sum(1 for p in providers if p in ("aws", "azure", "gcp"))
    if not has_cloud:
        return 1
    if cloud_count == 1 and "on_prem" not in providers:
        return 3  # single cloud-native
    if cloud_count == 1:
        return 2  # single cloud + on-prem
    return 3  # multi-cloud


def _data_team_infra_score(data_size: int) -> int:
    if data_size == 0:
        return 0
    if data_size <= 5:
        return 2
    if data_size <= 20:
        return 3
    return 4


def _tool_count_infra(tools: list[str]) -> int:
    n = len(tools)
    if n == 0:
        return 0
    if n == 1:
        return 2
    if n <= 3:
        return 3
    return 4


def _normalize(signal_values: list[int], max_per_signal: int = 4) -> float:
    """Normalize a list of signal scores (0-4 each) to 0-100."""
    if not signal_values:
        return 0.0
    total = sum(signal_values)
    max_total = max_per_signal * len(signal_values)
    return round((total / max_total) * 100, 1) if max_total > 0 else 0.0


# ── V1 Dimension calculators (profile-only fallback) ─────────────────────

def _score_skills(inp: OrganizationInput) -> DimensionScore:
    signals = {
        "data_team_ratio": _data_team_ratio_score(inp.data_team_size, inp.engineering_team_size),
        "ai_maturity": _MATURITY_MAP[inp.ai_maturity],
        "change_management": _CHANGE_MAP[inp.change_management],
        "ml_tooling_count": _tool_count_score(inp.ai_tools),
    }
    return DimensionScore(
        name="skills",
        score=_normalize(list(signals.values())),
        weight=0,  # set later by industry weights
        signals=signals,
    )


def _score_infrastructure(inp: OrganizationInput) -> DimensionScore:
    signals = {
        "cloud_provider": _cloud_score(inp.cloud_providers),
        "ai_ml_tooling": _tool_count_infra(inp.ai_tools),
        "data_team_size": _data_team_infra_score(inp.data_team_size),
    }
    return DimensionScore(
        name="infrastructure",
        score=_normalize(list(signals.values())),
        weight=0,
        signals=signals,
    )


def _score_governance(inp: OrganizationInput) -> DimensionScore:
    signals = {
        "governance_framework": _GOVERNANCE_MAP[inp.governance_framework],
        "regulatory_burden": get_regulatory_burden(inp.industry),
        "org_size_complexity": _SIZE_COMPLEXITY[inp.size],
    }
    return DimensionScore(
        name="governance",
        score=_normalize(list(signals.values())),
        weight=0,
        signals=signals,
    )


def _score_use_case(inp: OrganizationInput) -> DimensionScore:
    budget_score = _BUDGET_MAP.get(inp.annual_budget, 1) if inp.annual_budget else 1
    signals = {
        "goal_specificity": _GOAL_MAP[inp.primary_goal],
        "ai_maturity": _MATURITY_MAP[inp.ai_maturity],
        "budget_allocation": budget_score,
    }
    return DimensionScore(
        name="use_case",
        score=_normalize(list(signals.values())),
        weight=0,
        signals=signals,
    )


def _score_change(inp: OrganizationInput) -> DimensionScore:
    signals = {
        "change_management": _CHANGE_MAP[inp.change_management],
        "org_size_inertia": _SIZE_INERTIA[inp.size],
        "ai_maturity_momentum": _MATURITY_MAP[inp.ai_maturity],
    }
    return DimensionScore(
        name="change",
        score=_normalize(list(signals.values())),
        weight=0,
        signals=signals,
    )


# ── V2: Response-based scoring ───────────────────────────────────────────

# Map question signal names to human-readable labels
_SIGNAL_LABELS = {
    # Skills
    "dedicated_ml_team": "Dedicated ML/AI Team",
    "ai_certifications": "AI/ML Certifications",
    "llm_production_experience": "LLM Production Experience",
    "data_literacy_programs": "Data Literacy Programs",
    "internal_ai_training": "Internal AI Training",
    "hiring_pipeline": "AI Hiring Pipeline",
    "skills_gap_assessment": "Skills Gap Assessment",
    # Infrastructure
    "cloud_maturity": "Cloud Maturity",
    "data_platform": "Data Platform",
    "data_catalog": "Data Catalog",
    "ml_ci_cd": "ML CI/CD",
    "api_maturity": "API Maturity",
    "compute_scalability": "Compute Scalability",
    "security_posture": "Security Posture",
    # Governance
    "governance_framework": "Governance Framework",
    "ethics_review_board": "Ethics Review Board",
    "model_monitoring": "Model Monitoring",
    "compliance_frameworks": "Compliance Frameworks",
    "data_privacy_controls": "Data Privacy Controls",
    "ai_risk_assessment": "AI Risk Assessment",
    "audit_trail": "Audit Trail",
    # Use Case
    "ai_use_cases_in_production": "AI Use Cases in Production",
    "poc_to_production_time": "PoC to Production Time",
    "documented_roi": "Documented ROI",
    "use_case_prioritization": "Use Case Prioritization",
    "budget_allocation": "Budget Allocation",
    "strategic_alignment": "Strategic Alignment",
    # Change
    "executive_sponsorship": "Executive Sponsorship",
    "ai_center_of_excellence": "AI Center of Excellence",
    "adoption_metrics": "Adoption Metrics",
    "communication_strategy": "Communication Strategy",
    "cross_functional_collaboration": "Cross-Functional Collaboration",
    "innovation_culture": "Innovation Culture",
    "change_track_record": "Change Track Record",
    # V1 fallback signals
    "data_team_ratio": "Data Team Ratio",
    "ai_maturity": "AI Maturity Level",
    "change_management": "Change Management",
    "ml_tooling_count": "ML Tooling Count",
    "cloud_provider": "Cloud Provider",
    "ai_ml_tooling": "AI/ML Tooling",
    "data_team_size": "Data Team Size",
    "regulatory_burden": "Regulatory Burden",
    "org_size_complexity": "Org Size Complexity",
    "goal_specificity": "Goal Specificity",
    "org_size_inertia": "Org Size Inertia",
    "ai_maturity_momentum": "AI Maturity Momentum",
}


def score_from_responses(
    dimension_answers: dict[str, dict[str, Any]],
    industry: str,
) -> list[DimensionScore]:
    """Score from V2 questionnaire responses.

    Args:
        dimension_answers: {dimension_name: {question_id: answer_value}}
        industry: industry key for weight lookup

    Returns:
        list of DimensionScore objects with weights applied
    """
    from .questions import DIMENSIONS_ORDER

    weights = get_industry_weights(industry)
    dimensions = []

    for dim_name in DIMENSIONS_ORDER:
        answers = dimension_answers.get(dim_name, {})
        signal_scores, normalized_score = score_dimension_responses(dim_name, answers)
        signal_labels = {
            sig: _SIGNAL_LABELS.get(sig, sig.replace("_", " ").title())
            for sig in signal_scores
        }

        dim = DimensionScore(
            name=dim_name,
            score=normalized_score,
            weight=weights.get(dim_name, 20) / 100.0,
            signals=signal_scores,
            signal_labels=signal_labels,
        )
        dimensions.append(dim)

    return dimensions


# ── Public API ────────────────────────────────────────────────────────────

def calculate_dimension_scores(inp: OrganizationInput) -> list[DimensionScore]:
    """Calculate scores for all 5 dimensions, applying industry weights (V1 profile-only)."""
    weights = get_industry_weights(inp.industry)
    dimensions = [
        _score_skills(inp),
        _score_infrastructure(inp),
        _score_governance(inp),
        _score_use_case(inp),
        _score_change(inp),
    ]
    for dim in dimensions:
        dim.weight = weights[dim.name] / 100.0
        dim.signal_labels = {
            sig: _SIGNAL_LABELS.get(sig, sig.replace("_", " ").title())
            for sig in dim.signals
        }
    return dimensions


def calculate_composite_score(dimensions: list[DimensionScore]) -> tuple[float, int, str]:
    """Return (composite_score, tier, tier_label)."""
    composite = round(sum(d.score * d.weight for d in dimensions), 1)
    if composite <= 25:
        return composite, 1, "Foundation Building"
    if composite <= 50:
        return composite, 2, "Structured Exploration"
    if composite <= 75:
        return composite, 3, "Accelerated Scaling"
    return composite, 4, "Optimization & Innovation"


def run_assessment(
    inp: OrganizationInput,
    dimension_answers: dict[str, dict[str, Any]] | None = None,
) -> AssessmentResult:
    """Full assessment pipeline.

    If dimension_answers provided, uses V2 response-based scoring.
    Otherwise falls back to V1 profile-only scoring (Quick Assessment).
    """
    if dimension_answers:
        dimensions = score_from_responses(dimension_answers, inp.industry)
    else:
        dimensions = calculate_dimension_scores(inp)

    composite, tier, label = calculate_composite_score(dimensions)
    return AssessmentResult(
        input=inp,
        dimensions=dimensions,
        composite_score=composite,
        tier=tier,
        tier_label=label,
    )
