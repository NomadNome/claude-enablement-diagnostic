"""Industry-specific weight configurations loaded from YAML."""

from __future__ import annotations

from pathlib import Path

import yaml

_CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"

_industries: dict | None = None
_benchmarks: dict | None = None

DEFAULT_WEIGHTS = {
    "skills": 25,
    "infrastructure": 20,
    "governance": 20,
    "use_case": 20,
    "change": 15,
}


def _load_industries() -> dict:
    global _industries
    if _industries is None:
        with open(_CONFIG_DIR / "industries.yaml") as f:
            _industries = yaml.safe_load(f)
    return _industries


def _load_benchmarks() -> dict:
    global _benchmarks
    if _benchmarks is None:
        with open(_CONFIG_DIR / "benchmarks.yaml") as f:
            _benchmarks = yaml.safe_load(f)
    return _benchmarks


def get_industry_weights(industry: str) -> dict[str, float]:
    """Return dimension weights (summing to 100) adjusted for industry."""
    industries = _load_industries()
    if industry in industries:
        return dict(industries[industry]["weights"])
    return dict(DEFAULT_WEIGHTS)


def get_regulatory_burden(industry: str) -> int:
    """Return regulatory burden score (1-4) for an industry."""
    industries = _load_industries()
    if industry in industries:
        return industries[industry].get("regulatory_burden", 1)
    return 1


def get_industry_benchmarks(industry: str, size: str) -> dict[str, float] | None:
    """Return benchmark scores for a given industry and org size."""
    benchmarks = _load_benchmarks()
    industry_data = benchmarks.get(industry, {})
    return industry_data.get(size)


def get_industry_label(industry: str) -> str:
    """Return human-readable label for an industry key."""
    industries = _load_industries()
    if industry in industries:
        return industries[industry].get("label", industry.replace("_", " ").title())
    return industry.replace("_", " ").title()
