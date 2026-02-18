"""Claude Enablement Diagnostic — Streamlit Application."""

import base64
import json
import urllib.parse

import streamlit as st

from src.charts import DIMENSION_LABELS, TIER_COLORS, create_radar_chart
from src.roadmap import generate_roadmap
from src.schemas import OrganizationInput
from src.scoring import run_assessment
from src.weights import get_industry_benchmarks, get_industry_label

st.set_page_config(
    page_title="Claude Enablement Diagnostic",
    page_icon="🔍",
    layout="wide",
)

# ── State init ────────────────────────────────────────────────────────────

if "step" not in st.session_state:
    st.session_state.step = 1
if "result" not in st.session_state:
    st.session_state.result = None
if "roadmap" not in st.session_state:
    st.session_state.roadmap = None

# ── URL param restore ─────────────────────────────────────────────────────

params = st.query_params
if "data" in params and st.session_state.step == 1:
    try:
        decoded = json.loads(base64.urlsafe_b64decode(params["data"]).decode())
        for key, val in decoded.items():
            if key not in st.session_state:
                st.session_state[f"_restore_{key}"] = val
    except Exception:
        pass

# ── Sidebar ───────────────────────────────────────────────────────────────

with st.sidebar:
    st.title("Claude Enablement Diagnostic")
    st.caption("AI Readiness Assessment powered by Claude")
    st.divider()

    steps = ["1. Organization Input", "2. Assessment Results", "3. Roadmap & Export"]
    for i, label in enumerate(steps, 1):
        if i == st.session_state.step:
            st.markdown(f"**→ {label}**")
        elif i < st.session_state.step:
            st.markdown(f"✓ {label}")
        else:
            st.markdown(f"  {label}")

    st.divider()
    st.caption("Built by [Chris Jenkins](https://github.com/NomadNome)")
    st.caption("[Source Code](https://github.com/NomadNome/claude-enablement-diagnostic)")


# ── Step 1: Input ─────────────────────────────────────────────────────────

def render_input_form():
    st.header("Organization Profile")
    st.write("Complete the assessment form to evaluate your organization's AI readiness.")

    # Quick Assessment button
    if st.button("Quick Assessment (Pre-fill defaults)"):
        st.session_state["_qf"] = True
        st.rerun()

    qf = st.session_state.get("_qf", False)

    col1, col2 = st.columns(2)

    with col1:
        name = st.text_input("Organization Name", value="Acme Corp" if qf else "", help="Your organization's name")

        industry = st.selectbox(
            "Industry",
            options=["technology", "financial_services", "government"],
            format_func=lambda x: get_industry_label(x),
            index=0,
            help="Industry determines scoring weight adjustments",
        )

        size = st.selectbox(
            "Organization Size (employees)",
            options=["500-1K", "1K-5K", "5K-10K", "10K+"],
            index=1 if qf else 0,
            help="Total employee count",
        )

        maturity = st.selectbox(
            "Current AI Maturity",
            options=["exploring", "experimenting", "scaling", "optimizing"],
            format_func=str.title,
            index=1 if qf else 0,
            help="Where your organization currently stands in AI adoption",
        )

        goal = st.selectbox(
            "Primary AI Goal",
            options=["cost_reduction", "revenue_growth", "operational_efficiency", "customer_experience", "innovation"],
            format_func=lambda x: x.replace("_", " ").title(),
            index=2 if qf else 0,
            help="The primary objective driving AI adoption",
        )

    with col2:
        eng_size = st.number_input("Engineering Team Size", min_value=1, max_value=10000, value=200 if qf else 50, help="Number of software engineers")

        data_size = st.number_input("Data Team Size", min_value=0, max_value=10000, value=20 if qf else 0, help="Number of data engineers, scientists, analysts")

        cloud = st.multiselect(
            "Cloud Providers",
            options=["aws", "azure", "gcp", "on_prem", "hybrid"],
            default=["aws"] if qf else [],
            format_func=lambda x: x.upper() if x not in ("on_prem", "hybrid") else x.replace("_", "-").title(),
            help="Current cloud infrastructure",
        )

        ai_tools = st.multiselect(
            "Current AI/ML Tooling",
            options=["SageMaker", "Bedrock", "Azure OpenAI", "Vertex AI", "Databricks", "Custom", "None"],
            default=["Bedrock"] if qf else [],
            help="Existing AI/ML tools in use",
        )
        if "None" in ai_tools:
            ai_tools = []

        budget = st.selectbox(
            "Annual AI/ML Budget",
            options=[None, "<100K", "100K-500K", "500K-1M", "1M-5M", "5M+"],
            format_func=lambda x: "Not specified" if x is None else f"${x}",
            index=3 if qf else 0,
            help="Annual budget allocated to AI/ML initiatives",
        )

    col3, col4 = st.columns(2)
    with col3:
        governance = st.selectbox(
            "Governance Framework",
            options=["none", "informal", "documented", "enforced"],
            format_func=str.title,
            index=2 if qf else 0,
            help="Level of AI governance and policy documentation",
        )
    with col4:
        change = st.selectbox(
            "Change Management Capability",
            options=["none", "ad_hoc", "structured", "mature"],
            format_func=lambda x: x.replace("_", " ").title(),
            index=2 if qf else 0,
            help="Organizational change management maturity",
        )

    st.divider()

    # Validation
    can_submit = name and cloud
    if st.button("Run Diagnostic", type="primary", disabled=not can_submit):
        inp = OrganizationInput(
            name=name,
            industry=industry,
            size=size,
            ai_maturity=maturity,
            primary_goal=goal,
            engineering_team_size=eng_size,
            data_team_size=data_size,
            cloud_providers=cloud,
            ai_tools=ai_tools,
            annual_budget=budget,
            governance_framework=governance,
            change_management=change,
        )
        st.session_state.result = run_assessment(inp)
        st.session_state.step = 2
        st.rerun()

    if not can_submit:
        st.info("Fill in Organization Name and select at least one Cloud Provider to continue.")


# ── Step 2: Results ───────────────────────────────────────────────────────

def render_results():
    result = st.session_state.result
    if result is None:
        st.session_state.step = 1
        st.rerun()
        return

    st.header("Assessment Results")

    # Overall score badge
    tier_color = TIER_COLORS.get(result.tier, "#6B7280")
    col_score, col_tier = st.columns([1, 2])
    with col_score:
        st.metric("Overall Score", f"{result.composite_score}/100")
    with col_tier:
        st.markdown(
            f'<div style="background:{tier_color}22; border:2px solid {tier_color}; '
            f'border-radius:8px; padding:16px; text-align:center;">'
            f'<span style="color:{tier_color}; font-size:24px; font-weight:bold;">'
            f'Tier {result.tier}: {result.tier_label}</span></div>',
            unsafe_allow_html=True,
        )

    st.divider()

    # Radar chart
    benchmark = get_industry_benchmarks(result.input.industry, result.input.size)
    fig = create_radar_chart(result.dimensions, tier=result.tier, benchmark=benchmark)
    st.plotly_chart(fig, use_container_width=True)

    # Dimension breakdown
    st.subheader("Dimension Breakdown")
    cols = st.columns(len(result.dimensions))
    for col, dim in zip(cols, result.dimensions):
        label = DIMENSION_LABELS.get(dim.name, dim.name)
        with col:
            st.metric(label, f"{dim.score}/100", help=f"Weight: {dim.weight*100:.0f}%")

    st.divider()

    col_back, col_fwd = st.columns(2)
    with col_back:
        if st.button("← Back to Input"):
            st.session_state.step = 1
            st.rerun()
    with col_fwd:
        if st.button("Generate Roadmap →", type="primary"):
            st.session_state.step = 3
            st.rerun()


# ── Step 3: Roadmap & Export ──────────────────────────────────────────────

def render_roadmap():
    result = st.session_state.result
    if result is None:
        st.session_state.step = 1
        st.rerun()
        return

    st.header("Enablement Roadmap")

    # Generate roadmap if not cached
    if st.session_state.roadmap is None:
        with st.spinner("Generating your personalized roadmap with Claude..."):
            try:
                st.session_state.roadmap = generate_roadmap(result)
            except Exception as e:
                st.error(f"Failed to generate roadmap: {e}")
                if st.button("← Back to Results"):
                    st.session_state.step = 2
                    st.rerun()
                return

    roadmap = st.session_state.roadmap

    # Executive Summary
    st.subheader("Executive Summary")
    st.write(roadmap.executive_summary)

    st.divider()

    # Priority Actions
    st.subheader("Top Priority Actions")
    for i, action in enumerate(roadmap.priority_actions, 1):
        with st.container():
            st.markdown(
                f'<div style="background:#fffbeb; border:1px solid #fcd34d; '
                f'border-radius:8px; padding:12px 16px; margin:8px 0;">'
                f'<strong>#{i}: {action.action}</strong><br>'
                f'Timeline: {action.timeline} | Owner: {action.owner} | '
                f'Addresses: {action.dimension_addressed}</div>',
                unsafe_allow_html=True,
            )

    st.divider()

    # 90-Day Roadmap
    st.subheader("90-Day Enablement Roadmap")
    for phase_name, items in roadmap.roadmap.items():
        display_name = phase_name.replace("_", " ").title()
        with st.expander(display_name, expanded=True):
            for item in items:
                st.markdown(f"**{item.action}**  \nTimeline: {item.timeline} | Impact: {item.impact}")

    st.divider()

    # Training Paths
    st.subheader("Recommended Training Paths")
    tabs = st.tabs([role.replace("_", " ").title() for role in roadmap.training_paths.keys()])
    for tab, (role, items) in zip(tabs, roadmap.training_paths.items()):
        with tab:
            for item in items:
                st.markdown(f"- {item}")

    st.divider()

    # Risk Factors
    st.subheader("Risk Factors")
    risk_colors = {"high": "🔴", "medium": "🟡", "low": "🟢"}
    for risk in roadmap.risk_factors:
        icon = risk_colors.get(risk.likelihood, "⚪")
        st.markdown(f"{icon} **{risk.risk}** ({risk.likelihood.upper()})  \nMitigation: {risk.mitigation}")

    st.divider()

    # Industry Benchmark
    st.subheader("Industry Benchmark")
    st.write(roadmap.industry_benchmark)

    st.divider()

    # Export buttons
    col_pdf, col_share, col_back = st.columns(3)

    with col_pdf:
        if st.button("Download PDF Report", type="primary"):
            with st.spinner("Generating PDF..."):
                try:
                    from src.pdf_export import generate_report_pdf
                    pdf_bytes = generate_report_pdf(result, roadmap)
                    st.download_button(
                        label="Save PDF",
                        data=pdf_bytes,
                        file_name=f"{result.input.name.replace(' ', '_')}_AI_Readiness_Report.pdf",
                        mime="application/pdf",
                    )
                except Exception as e:
                    st.error(f"PDF generation failed: {e}")

    with col_share:
        # Generate shareable URL
        input_data = result.input.model_dump()
        input_data.pop("name", None)  # Don't share org name
        encoded = base64.urlsafe_b64encode(json.dumps(input_data).encode()).decode()
        share_url = f"?data={encoded}"
        st.code(share_url, language=None)
        st.caption("Share this URL to let others run the same assessment")

    with col_back:
        if st.button("← Back to Results"):
            st.session_state.step = 2
            st.session_state.roadmap = None
            st.rerun()


# ── Router ────────────────────────────────────────────────────────────────

if st.session_state.step == 1:
    render_input_form()
elif st.session_state.step == 2:
    render_results()
elif st.session_state.step == 3:
    render_roadmap()
