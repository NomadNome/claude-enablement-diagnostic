"""PDF report generation using WeasyPrint."""

from __future__ import annotations

import base64
import io
import tempfile
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, select_autoescape

from .charts import DIMENSION_LABELS, create_radar_chart, export_chart_png
from .schemas import AssessmentResult, Roadmap
from .weights import get_industry_benchmarks, get_industry_label

_TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "templates" / "report.html"


def _chart_to_base64(result: AssessmentResult) -> str:
    """Render radar chart to base64 PNG string."""
    benchmark = get_industry_benchmarks(result.input.industry, result.input.size)
    fig = create_radar_chart(result.dimensions, tier=result.tier, benchmark=benchmark)

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            tmp_path = tmp.name
        export_chart_png(fig, tmp_path)
        return base64.b64encode(Path(tmp_path).read_bytes()).decode()
    finally:
        if tmp_path and Path(tmp_path).exists():
            Path(tmp_path).unlink()


def generate_report_pdf(result: AssessmentResult, roadmap: Roadmap) -> bytes:
    """Generate branded PDF report, return bytes."""
    from weasyprint import HTML

    template_str = _TEMPLATE_PATH.read_text()
    env = Environment(autoescape=select_autoescape(["html"]))
    template = env.from_string(template_str)

    chart_b64 = _chart_to_base64(result)

    dims_with_labels = [
        {
            "name": d.name,
            "label": DIMENSION_LABELS.get(d.name, d.name),
            "score": d.score,
            "signals": dict(d.signals),
            "signal_labels": dict(d.signal_labels) if d.signal_labels else {},
        }
        for d in result.dimensions
    ]

    # Format roadmap phase names for display
    roadmap_phases = {}
    for key, items in roadmap.roadmap.items():
        display_name = key.replace("_", " ").title()
        roadmap_phases[display_name] = [item.model_dump() for item in items]

    # V2: training resources with URLs
    training_resources = [tr.model_dump() for tr in roadmap.training_resources] if roadmap.training_resources else []

    html_str = template.render(
        org_name=result.input.name,
        industry_label=get_industry_label(result.input.industry),
        composite_score=result.composite_score,
        tier=result.tier,
        tier_label=result.tier_label,
        date=datetime.now().strftime("%B %d, %Y"),
        executive_summary=roadmap.executive_summary,
        chart_b64=chart_b64,
        dimensions=dims_with_labels,
        priority_actions=[a.model_dump() for a in roadmap.priority_actions],
        roadmap_phases=roadmap_phases,
        training_paths=roadmap.training_paths,
        risk_factors=[r.model_dump() for r in roadmap.risk_factors],
        industry_benchmark=roadmap.industry_benchmark,
        # V2 additions
        training_resources=training_resources,
        regulatory_considerations=roadmap.regulatory_considerations,
        cost_guidance=roadmap.cost_guidance,
    )

    pdf_bytes = HTML(string=html_str).write_pdf()
    return pdf_bytes
