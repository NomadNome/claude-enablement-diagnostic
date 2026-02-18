"""Claude prompt templates for roadmap generation — V2 with knowledge base injection."""

from __future__ import annotations

from .knowledge_base import get_resources_for_prompt
from .schemas import AssessmentResult, Roadmap

SYSTEM_PROMPT = """\
You are an enterprise AI enablement strategist with 10+ years of experience \
helping Fortune 500 organizations adopt cloud and AI technologies. You have \
deep expertise in {industry} and have guided organizations from {current_maturity} \
to production-scale AI adoption.

You have access to a curated Knowledge Base of training resources, regulations, \
and implementation patterns. When making recommendations:
1. CITE specific training resources from the Knowledge Base, including their URLs
2. Reference applicable regulations by name when discussing governance and compliance
3. Include cost guidance based on the implementation pattern for the organization's tier
4. Be specific and actionable — every recommendation should have a concrete next step

Generate a structured enablement roadmap based on the following assessment results. \
Be specific, actionable, and prioritized. Reference industry-specific regulations \
and best practices where relevant.

You MUST respond with valid JSON matching the schema provided. No markdown, no \
code fences, no explanation — only the JSON object."""


def _format_industry(industry: str) -> str:
    return industry.replace("_", " ").title()


def _format_signal_breakdown(dimensions: list) -> str:
    """Format signal-level breakdown showing which specific areas scored low."""
    lines = []
    for dim in dimensions:
        dim_label = dim.name.replace("_", " ").title()
        lines.append(f"\n### {dim_label} (Score: {dim.score}/100)")
        for signal_name, signal_score in dim.signals.items():
            label = dim.signal_labels.get(signal_name, signal_name.replace("_", " ").title())
            bar = "█" * signal_score + "░" * (4 - signal_score)
            flag = " ← WEAK" if signal_score <= 1 else ""
            lines.append(f"  {bar} {signal_score}/4 — {label}{flag}")
    return "\n".join(lines)


def build_prompt(result: AssessmentResult) -> tuple[str, str]:
    """Build (system_prompt, user_prompt) from assessment results."""
    inp = result.input
    dims = {d.name: d for d in result.dimensions}

    sorted_dims = sorted(result.dimensions, key=lambda d: d.score)
    lowest = sorted_dims[0]
    second_lowest = sorted_dims[1]
    weak_dimensions = [d.name for d in sorted_dims[:3]]

    system = SYSTEM_PROMPT.format(
        industry=_format_industry(inp.industry),
        current_maturity=inp.ai_maturity,
    )

    schema = Roadmap.model_json_schema()

    # Inject knowledge base context
    kb_context = get_resources_for_prompt(
        industry=inp.industry,
        tier=result.tier,
        weak_dimensions=weak_dimensions,
    )

    # Signal-level breakdown
    signal_breakdown = _format_signal_breakdown(result.dimensions)

    user = f"""\
## Organization Profile
- Industry: {_format_industry(inp.industry)}
- Size: {inp.size} employees
- Current AI Maturity: {inp.ai_maturity.title()}
- Primary Goal: {inp.primary_goal.replace('_', ' ').title()}
- Engineering Team: {inp.engineering_team_size} | Data Team: {inp.data_team_size}
- Cloud: {', '.join(p.upper() if p != 'on_prem' else 'On-Prem' for p in inp.cloud_providers)}
- AI Tooling: {', '.join(inp.ai_tools) if inp.ai_tools else 'None'}
- Budget: {inp.annual_budget or 'Not specified'}
- Governance: {inp.governance_framework.title()} | Change Management: {inp.change_management.replace('_', ' ').title()}

## Assessment Results
- Overall Score: {result.composite_score}/100 — Tier: {result.tier_label}
- Skills Readiness: {dims['skills'].score}/100
- Infrastructure Maturity: {dims['infrastructure'].score}/100
- Governance & Compliance: {dims['governance'].score}/100
- Use Case Pipeline: {dims['use_case'].score}/100
- Change Readiness: {dims['change'].score}/100

## Signal-Level Breakdown
{signal_breakdown}

## Lowest-Scoring Dimensions (Priority)
1. {lowest.name.replace('_', ' ').title()}: {lowest.score}/100
2. {second_lowest.name.replace('_', ' ').title()}: {second_lowest.score}/100

## Knowledge Base
{kb_context}

## Instructions
Generate:
1. Executive Summary (3-4 sentences)
2. Top 3 Priority Actions (specific, with timeline and owner)
3. 90-Day Enablement Roadmap (Phase 1: Quick Wins, Phase 2: Foundation, Phase 3: Scale)
4. Recommended Training Path (role-based: executives, engineers, data_team)
5. Risk Factors (top 3 risks based on assessment gaps)
6. Benchmark: How this organization compares to industry peers at similar maturity
7. Training Resources: 5-8 specific resources from the Knowledge Base above, with URLs, matched to role and rationale
8. Regulatory Considerations: 3-5 specific regulations from the Knowledge Base that apply, with actionable compliance steps
9. Cost Guidance: 2-3 sentences on expected investment range based on the implementation pattern

Output as structured JSON matching this schema:
{schema}"""

    return system, user
