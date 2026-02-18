"""Pydantic models for structured input, scoring, and roadmap output."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


# ── Input ────────────────────────────────────────────────────────────────

class OrganizationInput(BaseModel):
    name: str
    industry: Literal["technology", "financial_services", "government"]
    size: Literal["500-1K", "1K-5K", "5K-10K", "10K+"]
    ai_maturity: Literal["exploring", "experimenting", "scaling", "optimizing"]
    primary_goal: Literal[
        "cost_reduction", "revenue_growth", "operational_efficiency",
        "customer_experience", "innovation"
    ]
    engineering_team_size: int = Field(ge=1, le=10000)
    data_team_size: int = Field(ge=0, le=10000, default=0)
    cloud_providers: list[Literal["aws", "azure", "gcp", "on_prem", "hybrid"]]
    ai_tools: list[str] = Field(default_factory=list)
    annual_budget: Optional[Literal[
        "<100K", "100K-500K", "500K-1M", "1M-5M", "5M+"
    ]] = None
    governance_framework: Literal["none", "informal", "documented", "enforced"]
    change_management: Literal["none", "ad_hoc", "structured", "mature"]


# ── V2: Detailed question responses ─────────────────────────────────────

class QuestionResponse(BaseModel):
    question_id: str
    value: Any
    score: int = Field(ge=0, le=4)


class DimensionResponses(BaseModel):
    dimension: str
    responses: list[QuestionResponse]


class AssessmentInput(BaseModel):
    """V2 wrapper: profile (OrganizationInput) + optional detailed responses."""
    profile: OrganizationInput
    dimension_responses: Optional[list[DimensionResponses]] = None


# ── Scoring ──────────────────────────────────────────────────────────────

class DimensionScore(BaseModel):
    name: str
    score: float = Field(ge=0, le=100)
    weight: float
    signals: dict[str, int]
    signal_labels: dict[str, str] = Field(default_factory=dict)
    recommendations: list[str] = Field(default_factory=list)


class AssessmentResult(BaseModel):
    input: OrganizationInput
    dimensions: list[DimensionScore]
    composite_score: float
    tier: int
    tier_label: str
    timestamp: datetime = Field(default_factory=datetime.now)


# ── Roadmap ──────────────────────────────────────────────────────────────

class PriorityAction(BaseModel):
    action: str
    timeline: str
    owner: str
    dimension_addressed: str


class RoadmapPhaseItem(BaseModel):
    action: str
    timeline: str
    impact: str


class RiskFactor(BaseModel):
    risk: str
    likelihood: Literal["high", "medium", "low"]
    mitigation: str


class TrainingResource(BaseModel):
    title: str
    url: str
    provider: str
    role: str
    rationale: str


class Roadmap(BaseModel):
    executive_summary: str
    priority_actions: list[PriorityAction]
    roadmap: dict[str, list[RoadmapPhaseItem]]
    training_paths: dict[str, list[str]]
    risk_factors: list[RiskFactor]
    industry_benchmark: str
    training_resources: list[TrainingResource] = Field(default_factory=list)
    regulatory_considerations: list[str] = Field(default_factory=list)
    cost_guidance: str = ""
