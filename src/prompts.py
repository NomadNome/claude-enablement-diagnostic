"""Claude prompt templates for roadmap generation."""

from __future__ import annotations

from .schemas import AssessmentResult, Roadmap

SYSTEM_PROMPT = """\
You are an enterprise AI enablement strategist with 10+ years of experience \
helping Fortune 500 organizations adopt cloud and AI technologies. You have \
deep expertise in {industry} and have guided organizations from {current_maturity} \
to production-scale AI adoption.

Generate a structured enablement roadmap based on the following assessment results. \
Be specific, actionable, and prioritized. Reference industry-specific regulations \
and best practices where relevant.

You MUST respond with valid JSON matching the schema provided. No markdown, no \
code fences, no explanation — only the JSON object."""


def _format_industry(industry: str) -> str:
    return industry.replace("_", " ").title()


def build_prompt(result: AssessmentResult) -> tuple[str, str]:
    """Build (system_prompt, user_prompt) from assessment results."""
    inp = result.input
    dims = {d.name: d for d in result.dimensions}

    sorted_dims = sorted(result.dimensions, key=lambda d: d.score)
    lowest = sorted_dims[0]
    second_lowest = sorted_dims[1]

    system = SYSTEM_PROMPT.format(
        industry=_format_industry(inp.industry),
        current_maturity=inp.ai_maturity,
    )

    schema = Roadmap.model_json_schema()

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

## Lowest-Scoring Dimensions (Priority)
1. {lowest.name.replace('_', ' ').title()}: {lowest.score}/100
2. {second_lowest.name.replace('_', ' ').title()}: {second_lowest.score}/100

Generate:
1. Executive Summary (3-4 sentences)
2. Top 3 Priority Actions (specific, with timeline and owner)
3. 90-Day Enablement Roadmap (Phase 1: Quick Wins, Phase 2: Foundation, Phase 3: Scale)
4. Recommended Training Path (role-based: executives, engineers, data_team)
5. Risk Factors (top 3 risks based on assessment gaps)
6. Benchmark: How this organization compares to industry peers at similar maturity

Output as structured JSON matching this schema:
{schema}"""

    return system, user
