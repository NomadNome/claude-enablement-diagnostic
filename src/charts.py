"""Plotly radar chart generation for assessment visualization."""

from __future__ import annotations

import plotly.graph_objects as go

from .schemas import DimensionScore

DIMENSION_LABELS = {
    "skills": "Skills Readiness",
    "infrastructure": "Infrastructure Maturity",
    "governance": "Governance & Compliance",
    "use_case": "Use Case Pipeline",
    "change": "Change Readiness",
}

TIER_COLORS = {
    1: "#EF4444",  # red — Foundation Building
    2: "#F59E0B",  # amber — Structured Exploration
    3: "#10B981",  # green — Accelerated Scaling
    4: "#3B82F6",  # blue — Optimization & Innovation
}


def create_radar_chart(
    dimensions: list[DimensionScore],
    tier: int = 2,
    benchmark: dict[str, float] | None = None,
) -> go.Figure:
    """Generate Plotly radar chart with optional industry benchmark overlay."""
    labels = [DIMENSION_LABELS.get(d.name, d.name) for d in dimensions]
    scores = [d.score for d in dimensions]

    # Close the polygon
    labels_closed = labels + [labels[0]]
    scores_closed = scores + [scores[0]]

    color = TIER_COLORS.get(tier, "#6B7280")

    fig = go.Figure()

    # Organization scores
    fig.add_trace(go.Scatterpolar(
        r=scores_closed,
        theta=labels_closed,
        fill="toself",
        name="Your Organization",
        fillcolor=f"rgba({int(color[1:3], 16)}, {int(color[3:5], 16)}, {int(color[5:7], 16)}, 0.2)",
        line=dict(color=color, width=2),
        hovertemplate="%{theta}: %{r:.0f}/100<extra></extra>",
    ))

    # Industry benchmark overlay
    if benchmark:
        bench_scores = [benchmark.get(d.name, 0) for d in dimensions]
        bench_scores_closed = bench_scores + [bench_scores[0]]
        fig.add_trace(go.Scatterpolar(
            r=bench_scores_closed,
            theta=labels_closed,
            fill=None,
            name="Industry Benchmark",
            line=dict(color="#9CA3AF", width=2, dash="dash"),
            hovertemplate="%{theta}: %{r:.0f}/100 (benchmark)<extra></extra>",
        ))

    fig.update_layout(
        polar=dict(
            radialaxis=dict(visible=True, range=[0, 100], tickfont=dict(size=10)),
            angularaxis=dict(tickfont=dict(size=12)),
        ),
        showlegend=True,
        legend=dict(x=0.5, y=-0.15, xanchor="center", orientation="h"),
        margin=dict(l=60, r=60, t=40, b=60),
        height=500,
    )

    return fig


def export_chart_png(fig: go.Figure, path: str) -> str:
    """Export chart to PNG, return file path."""
    fig.write_image(path, width=800, height=600, scale=2)
    return path
