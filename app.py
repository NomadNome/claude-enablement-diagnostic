"""Claude Enablement Diagnostic — Streamlit Application (V2)."""

import base64
import html as html_lib
import json
import logging
import urllib.parse

import streamlit as st

from src.charts import DIMENSION_LABELS, TIER_COLORS, create_radar_chart
from src.knowledge_base import get_implementation_pattern
from src.questions import (
    DIMENSION_DISPLAY,
    DIMENSIONS_ORDER,
    get_dimension_questions,
    load_questions,
    score_response,
)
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
if "dimension_answers" not in st.session_state:
    st.session_state.dimension_answers = None

# ── URL param restore ─────────────────────────────────────────────────────

params = st.query_params
if "data" in params and st.session_state.step == 1:
    try:
        decoded = json.loads(base64.urlsafe_b64decode(params["data"]).decode())
        # Validate against OrganizationInput schema — reject unknown keys
        allowed_keys = set(OrganizationInput.model_fields.keys())
        safe = {k: v for k, v in decoded.items() if k in allowed_keys}
        for key, val in safe.items():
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
    st.header("AI Readiness Assessment")
    st.write("Complete the organization profile and detailed assessment to evaluate AI readiness across 5 dimensions.")

    # Mode toggle
    col_mode1, col_mode2 = st.columns(2)
    with col_mode1:
        if st.button("Quick Assessment (Pre-fill defaults)", use_container_width=True):
            st.session_state["_qf"] = True
            st.rerun()
    with col_mode2:
        full_mode = st.toggle("Full Assessment (34 questions)", value=True)

    qf = st.session_state.get("_qf", False)

    st.divider()

    # ── Organization Profile (compact) ──
    st.subheader("Organization Profile")
    col1, col2, col3 = st.columns(3)

    with col1:
        name = st.text_input("Organization Name", value="Acme Corp" if qf else "", help="Your organization's name")
        industry = st.selectbox(
            "Industry",
            options=["technology", "financial_services", "government"],
            format_func=lambda x: get_industry_label(x),
            index=0,
        )

    with col2:
        size = st.selectbox(
            "Organization Size (employees)",
            options=["500-1K", "1K-5K", "5K-10K", "10K+"],
            index=1 if qf else 0,
        )
        maturity = st.selectbox(
            "Current AI Maturity",
            options=["exploring", "experimenting", "scaling", "optimizing"],
            format_func=str.title,
            index=1 if qf else 0,
        )

    with col3:
        goal = st.selectbox(
            "Primary AI Goal",
            options=["cost_reduction", "revenue_growth", "operational_efficiency", "customer_experience", "innovation"],
            format_func=lambda x: x.replace("_", " ").title(),
            index=2 if qf else 0,
        )
        eng_size = st.number_input("Engineering Team Size", min_value=1, max_value=10000, value=200 if qf else 50)

    col4, col5, col6 = st.columns(3)
    with col4:
        data_size = st.number_input("Data Team Size", min_value=0, max_value=10000, value=20 if qf else 0)
    with col5:
        cloud = st.multiselect(
            "Cloud Providers",
            options=["aws", "azure", "gcp", "on_prem", "hybrid"],
            default=["aws"] if qf else [],
            format_func=lambda x: x.upper() if x not in ("on_prem", "hybrid") else x.replace("_", "-").title(),
        )
    with col6:
        ai_tools = st.multiselect(
            "Current AI/ML Tooling",
            options=["SageMaker", "Bedrock", "Azure OpenAI", "Vertex AI", "Databricks", "Custom", "None"],
            default=["Bedrock"] if qf else [],
        )
        if "None" in ai_tools:
            ai_tools = []

    col7, col8, col9 = st.columns(3)
    with col7:
        budget = st.selectbox(
            "Annual AI/ML Budget",
            options=[None, "<100K", "100K-500K", "500K-1M", "1M-5M", "5M+"],
            format_func=lambda x: "Not specified" if x is None else f"${x}",
            index=3 if qf else 0,
        )
    with col8:
        governance = st.selectbox(
            "Governance Framework",
            options=["none", "informal", "documented", "enforced"],
            format_func=str.title,
            index=2 if qf else 0,
        )
    with col9:
        change = st.selectbox(
            "Change Management",
            options=["none", "ad_hoc", "structured", "mature"],
            format_func=lambda x: x.replace("_", " ").title(),
            index=2 if qf else 0,
        )

    # ── Detailed Assessment Questions ──
    dimension_answers = {}

    if full_mode and not qf:
        st.divider()
        st.subheader("Detailed Assessment")

        # Progress tracking
        all_questions = load_questions()
        total_questions = sum(len(qs) for qs in all_questions.values())
        completed = 0

        for dim_idx, dim_name in enumerate(DIMENSIONS_ORDER):
            dim_label = DIMENSION_DISPLAY[dim_name]
            questions = get_dimension_questions(dim_name)

            with st.expander(f"{dim_label} ({len(questions)} questions)", expanded=(dim_idx == 0)):
                dim_answers = {}
                for q in questions:
                    qid = q["id"]

                    if q.get("type") == "multiselect":
                        opts = [opt["label"] for opt in q["options"]]
                        selected = st.multiselect(
                            q["text"],
                            options=opts,
                            key=qid,
                        )
                        if selected:
                            dim_answers[qid] = selected
                            completed += 1
                    else:
                        opts = [opt["label"] for opt in q["options"]]
                        selected = st.selectbox(
                            q["text"],
                            options=["-- Select --"] + opts,
                            key=qid,
                        )
                        if selected != "-- Select --":
                            dim_answers[qid] = selected
                            completed += 1

                dimension_answers[dim_name] = dim_answers

        # Progress bar
        progress = completed / total_questions if total_questions > 0 else 0
        st.progress(progress, text=f"{completed}/{total_questions} questions answered")

    st.divider()

    # Validation
    can_submit = name and cloud
    if st.button("Run Diagnostic", type="primary", disabled=not can_submit, use_container_width=True):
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

        # Use full responses if available, otherwise profile-only
        has_responses = any(len(v) > 0 for v in dimension_answers.values()) if dimension_answers else False
        answers = dimension_answers if has_responses else None

        st.session_state.result = run_assessment(inp, answers)
        st.session_state.dimension_answers = answers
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
            f'Tier {result.tier}: {html_lib.escape(result.tier_label)}</span></div>',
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

    # Signal-level breakdown (expandable per dimension)
    st.divider()
    st.subheader("Signal-Level Detail")

    for dim in result.dimensions:
        dim_label = DIMENSION_LABELS.get(dim.name, dim.name)
        with st.expander(f"{dim_label}: {dim.score}/100"):
            for signal_name, signal_score in dim.signals.items():
                label = dim.signal_labels.get(signal_name, signal_name.replace("_", " ").title())
                # Color code: red for 0-1, amber for 2, green for 3-4
                if signal_score <= 1:
                    color = "#EF4444"
                elif signal_score == 2:
                    color = "#F59E0B"
                else:
                    color = "#10B981"

                pct = (signal_score / 4) * 100
                st.markdown(
                    f'<div style="margin:4px 0;">'
                    f'<span style="display:inline-block;width:220px;">{html_lib.escape(label)}</span>'
                    f'<div style="display:inline-block;width:200px;background:#e5e7eb;'
                    f'border-radius:4px;height:16px;vertical-align:middle;">'
                    f'<div style="width:{pct}%;background:{color};height:100%;'
                    f'border-radius:4px;"></div></div>'
                    f' <strong>{signal_score}/4</strong>'
                    f'{"  ⚠️" if signal_score <= 1 else ""}'
                    f'</div>',
                    unsafe_allow_html=True,
                )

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
                logging.exception("Roadmap generation failed")
                st.error("Failed to generate roadmap. Please check your API key and try again.")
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
                f'<strong>#{i}: {html_lib.escape(action.action)}</strong><br>'
                f'Timeline: {html_lib.escape(action.timeline)} | Owner: {html_lib.escape(action.owner)} | '
                f'Addresses: {html_lib.escape(action.dimension_addressed)}</div>',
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

    # Training Resources (V2 — with real links)
    if roadmap.training_resources:
        st.subheader("Recommended Training Resources")
        for tr in roadmap.training_resources:
            st.markdown(
                f"- **[{tr.title}]({tr.url})** ({tr.provider}) — "
                f"For: {tr.role} | {tr.rationale}"
            )
        st.divider()

    # Training Paths
    st.subheader("Recommended Training Paths")
    tabs = st.tabs([role.replace("_", " ").title() for role in roadmap.training_paths.keys()])
    for tab, (role, items) in zip(tabs, roadmap.training_paths.items()):
        with tab:
            for item in items:
                st.markdown(f"- {item}")

    st.divider()

    # Regulatory Considerations (V2)
    if roadmap.regulatory_considerations:
        st.subheader("Regulatory Considerations")
        for reg in roadmap.regulatory_considerations:
            st.markdown(f"- {reg}")
        st.divider()

    # Cost Guidance (V2)
    if roadmap.cost_guidance:
        st.subheader("Cost Guidance")
        # Also show pattern context
        pattern = get_implementation_pattern(result.tier)
        if pattern:
            cost = pattern.get("cost_model", {})
            st.info(f"**Tier {result.tier} ({pattern.get('name', '')})** — Typical range: {cost.get('range', 'N/A')}")
        st.write(roadmap.cost_guidance)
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
                    logging.exception("PDF generation failed")
                    st.error("PDF generation failed. Please ensure WeasyPrint is installed.")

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
