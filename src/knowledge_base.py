"""Knowledge base loader — training resources, regulations, implementation patterns."""

from __future__ import annotations

from pathlib import Path

import yaml

_CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"

_training: dict | None = None
_regulations: dict | None = None
_patterns: dict | None = None


def _load_training() -> list[dict]:
    global _training
    if _training is None:
        with open(_CONFIG_DIR / "training_resources.yaml") as f:
            data = yaml.safe_load(f)
        _training = data.get("resources", [])
    return _training


def _load_regulations() -> dict:
    global _regulations
    if _regulations is None:
        with open(_CONFIG_DIR / "regulations.yaml") as f:
            _regulations = yaml.safe_load(f)
    return _regulations


def _load_patterns() -> dict:
    global _patterns
    if _patterns is None:
        with open(_CONFIG_DIR / "patterns.yaml") as f:
            data = yaml.safe_load(f)
        _patterns = data.get("tiers", {})
    return _patterns


def get_training_resources(
    dimension: str | None = None,
    role: str | None = None,
    tier: int | None = None,
) -> list[dict]:
    """Return training resources, optionally filtered."""
    resources = _load_training()
    results = resources

    if dimension:
        results = [r for r in results if dimension in r.get("dimensions", [])]
    if role:
        results = [r for r in results if role in r.get("roles", [])]
    if tier:
        results = [r for r in results if tier in r.get("tier_relevance", [])]

    return results


def get_regulations(industry: str) -> list[dict]:
    """Return applicable regulations for an industry (industry-specific + cross-industry)."""
    regs = _load_regulations()
    industry_regs = regs.get(industry, [])
    cross_regs = regs.get("cross_industry", [])
    return industry_regs + cross_regs


def get_implementation_pattern(tier: int) -> dict:
    """Return the implementation pattern for a given tier."""
    patterns = _load_patterns()
    return patterns.get(tier, patterns.get(str(tier), {}))


def get_resources_for_prompt(
    industry: str,
    tier: int,
    weak_dimensions: list[str],
) -> str:
    """Build a formatted knowledge base string for Claude prompt injection.

    Filters resources by tier + weak dimensions to keep prompt size manageable.
    """
    sections = []

    # Training resources — focus on weak dimensions + tier-relevant
    resources = []
    for dim in weak_dimensions:
        dim_resources = get_training_resources(dimension=dim, tier=tier)
        resources.extend(dim_resources)
    # Deduplicate by id
    seen = set()
    unique = []
    for r in resources:
        if r["id"] not in seen:
            seen.add(r["id"])
            unique.append(r)
    # Cap at 15 to keep prompt manageable
    unique = unique[:15]

    if unique:
        lines = ["## Training Resources (cite these with URLs in recommendations)"]
        for r in unique:
            lines.append(
                f"- **{r['title']}** ({r['provider']}) — {r['type']}, "
                f"{r['duration']}, {r['cost']} — {r['url']}"
            )
        sections.append("\n".join(lines))

    # Regulations
    regs = get_regulations(industry)
    if regs:
        lines = ["## Regulatory Context (reference applicable regulations)"]
        for reg in regs[:8]:
            reqs = "; ".join(reg.get("key_requirements", [])[:2])
            lines.append(
                f"- **{reg['name']}** (Impact: {reg['impact']}) — {reg['relevance'][:120]}... "
                f"Key: {reqs}"
            )
        sections.append("\n".join(lines))

    # Implementation pattern
    pattern = get_implementation_pattern(tier)
    if pattern:
        services = ", ".join(pattern.get("recommended_services", [])[:5])
        cost = pattern.get("cost_model", {})
        lines = [
            "## Implementation Pattern",
            f"- **Tier {tier}: {pattern.get('name', '')}** — {pattern.get('architecture_pattern', '')}",
            f"- Recommended services: {services}",
            f"- Cost range: {cost.get('range', 'N/A')}",
        ]
        sections.append("\n".join(lines))

    return "\n\n".join(sections)
