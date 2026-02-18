"""Unit tests for chart generation."""

from src.charts import DIMENSION_LABELS, create_radar_chart
from src.schemas import OrganizationInput
from src.scoring import run_assessment


def _make_result():
    inp = OrganizationInput(
        name="Chart Test Corp",
        industry="technology",
        size="1K-5K",
        ai_maturity="scaling",
        primary_goal="revenue_growth",
        engineering_team_size=300,
        data_team_size=40,
        cloud_providers=["aws", "gcp"],
        ai_tools=["Bedrock", "Vertex AI"],
        annual_budget="1M-5M",
        governance_framework="documented",
        change_management="structured",
    )
    return run_assessment(inp)


class TestRadarChart:
    def test_creates_figure(self):
        result = _make_result()
        fig = create_radar_chart(result.dimensions, tier=result.tier)
        assert fig is not None
        assert len(fig.data) == 1  # org scores trace

    def test_with_benchmark(self):
        result = _make_result()
        benchmark = {"skills": 60, "infrastructure": 65, "governance": 45, "use_case": 55, "change": 50}
        fig = create_radar_chart(result.dimensions, tier=result.tier, benchmark=benchmark)
        assert len(fig.data) == 2  # org + benchmark traces

    def test_all_dimensions_present(self):
        result = _make_result()
        fig = create_radar_chart(result.dimensions, tier=result.tier)
        theta_values = fig.data[0].theta
        for dim in result.dimensions:
            label = DIMENSION_LABELS.get(dim.name, dim.name)
            assert label in theta_values

    def test_scores_match(self):
        result = _make_result()
        fig = create_radar_chart(result.dimensions, tier=result.tier)
        r_values = list(fig.data[0].r)
        expected = [d.score for d in result.dimensions]
        # First N values should match (last one closes the polygon)
        for i, score in enumerate(expected):
            assert r_values[i] == score
