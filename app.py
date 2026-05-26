from __future__ import annotations

from html import escape
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from src.charts import (
    make_dupont_chart,
    make_financial_pulse_chart,
    make_income_cashflow_chart,
    make_margin_chart,
    make_mobile_financial_trend_chart,
    make_ratio_heatmap,
    make_scorecard_chart,
    make_solvency_chart,
    make_working_capital_chart,
)
from src.data_loader import DataValidationError, load_financial_data
from src.template_exports import build_sample_downloads
from src.professional_analysis import (
    build_common_size_table,
    build_diagnostic_findings,
    build_evidence_table,
    build_key_insights,
    build_professional_scorecard,
)
from src.ratio_engine import calculate_metrics, latest_row
from src.report_generator import (
    DEFAULT_DEEPSEEK_MODEL,
    DEEPSEEK_BASE_URL,
    build_analysis_payload,
    generate_configured_answer,
    generate_configured_report,
    generate_rule_based_report,
    load_local_env,
    test_openai_compatible_api,
)
from src.risk_detector import detect_risks


PROJECT_ROOT = Path(__file__).resolve().parent
import os
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SAMPLE_FILE = os.path.join(BASE_DIR, "data", "sample_financials.csv")
load_local_env(PROJECT_ROOT / ".env.local")

API_PROFILES = {
    "Built-in DeepSeek key": {
        "base_url": DEEPSEEK_BASE_URL,
        "model": os.getenv("DEEPSEEK_MODEL", DEFAULT_DEEPSEEK_MODEL),
        "caption": "Default server-side DeepSeek analysis mode. The key is stored in server secrets and is not shown in the page.",
    },
    "Local professional analyst": {
        "base_url": "",
        "model": "local-professional-analyst",
        "caption": "Offline deterministic analysis. No external API is called.",
    },
    "Built-in OpenAI key": {
        "base_url": "",
        "model": os.getenv("OPENAI_MODEL", "gpt-5-mini"),
        "caption": "Uses a server-side OPENAI_API_KEY from protected server secrets or environment variables.",
    },
    "DeepSeek visitor key": {
        "base_url": DEEPSEEK_BASE_URL,
        "model": "deepseek-chat",
        "caption": "Visitor-provided DeepSeek API key. The key stays in Streamlit session memory only.",
    },
    "OpenAI visitor key": {
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "caption": "Visitor-provided OpenAI-compatible key. The key stays in Streamlit session memory only.",
    },
    "OpenRouter visitor key": {
        "base_url": "https://openrouter.ai/api/v1",
        "model": "openai/gpt-4o-mini",
        "caption": "OpenRouter often benefits from optional HTTP-Referer and X-Title headers.",
    },
    "DashScope compatible key": {
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
        "caption": "Alibaba Cloud DashScope OpenAI-compatible mode.",
    },
    "Custom OpenAI-compatible API": {
        "base_url": "",
        "model": "",
        "caption": "Use any provider that supports the OpenAI Chat Completions-compatible interface.",
    },
}

VISITOR_KEY_MODES = {
    "DeepSeek visitor key",
    "OpenAI visitor key",
    "OpenRouter visitor key",
    "DashScope compatible key",
    "Custom OpenAI-compatible API",
}

WORKSPACES = [
    "Overview",
    "AI Analyst",
    "Financial Dashboard",
    "Risk & Evidence",
    "Reports",
    "API & Template",
]


def fmt_amount(value: float | int | None) -> str:
    if pd.isna(value):
        return "N/A"
    return f"{float(value):,.0f}"


def fmt_ratio(value: float | int | None) -> str:
    if pd.isna(value):
        return "N/A"
    return f"{float(value):.2f}x"


def fmt_pct(value: float | int | None) -> str:
    if pd.isna(value):
        return "N/A"
    return f"{float(value):.1%}"


def delta_pct(value: float | int | None) -> str | None:
    if pd.isna(value):
        return None
    return f"{float(value):.1%}"


def severity_color(severity: str) -> str:
    return {"High": "#b42318", "Medium": "#b54708", "Low": "#027a48"}.get(severity, "#344054")


@st.cache_data(show_spinner=False)
def load_sample_data() -> pd.DataFrame:
    return load_financial_data(SAMPLE_FILE)


@st.cache_data(show_spinner=False)
def load_sample_downloads() -> tuple[bytes, bytes]:
    return build_sample_downloads(SAMPLE_FILE)


def get_app_password() -> str:
    try:
        secret_password = st.secrets.get("APP_PASSWORD", "")
    except Exception:
        secret_password = ""
    return secret_password or os.getenv("APP_PASSWORD", "")


def require_password() -> None:
    app_password = get_app_password()
    if not app_password or st.session_state.get("authenticated"):
        return
    st.title("FinReport Analyst")
    st.caption("This public demo is password protected to prevent unintended API usage.")
    entered = st.text_input("Access password", type="password")
    if st.button("Enter"):
        if entered == app_password:
            st.session_state.authenticated = True
            st.rerun()
        st.error("Incorrect password.")
    st.stop()


def render_quick_ai_memo(
    company_name: str,
    metrics: pd.DataFrame,
    risk_flags: list[dict],
    api_mode: str,
    model_name: str,
    custom_api_key: str,
    custom_base_url: str,
    custom_extra_headers_json: str,
    custom_extra_body_json: str,
    industry: str,
    analysis_style: str,
    output_language: str,
    scorecard: pd.DataFrame,
    diagnostics: pd.DataFrame,
) -> None:
    if st.button("Generate DeepSeek AI brief", type="primary", width="stretch"):
        with st.spinner("Generating an evidence-grounded AI brief..."):
            brief, warning = generate_configured_report(
                company_name=company_name,
                metrics=metrics,
                risk_flags=risk_flags,
                api_mode=api_mode,
                model=model_name.strip(),
                api_key=custom_api_key,
                base_url=custom_base_url,
                extra_instruction=(
                    "Write a concise executive brief first. Focus on the top 5 findings, "
                    "profit quality, cash conversion, leverage pressure, and next human review actions."
                ),
                extra_headers_json=custom_extra_headers_json,
                extra_body_json=custom_extra_body_json,
                industry=industry,
                analysis_style=analysis_style,
                output_language=output_language,
                scorecard=scorecard,
                diagnostics=diagnostics,
            )
            st.session_state.quick_ai_brief = brief
            st.session_state.quick_ai_warning = warning

    if st.session_state.get("quick_ai_warning"):
        st.warning(st.session_state.quick_ai_warning)
    if st.session_state.get("quick_ai_brief"):
        st.markdown(st.session_state.quick_ai_brief)


st.set_page_config(page_title="FinReport Analyst", page_icon="FA", layout="wide", initial_sidebar_state="collapsed")
require_password()

st.markdown(
    """
    <style>
    .block-container {padding-top: 3.2rem; padding-bottom: 2rem; max-width: 1320px;}
    [data-testid="stMetric"] {
        background: #ffffff;
        border: 1px solid #e6e8ec;
        border-radius: 8px;
        padding: 12px 14px;
        box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04);
    }
    .app-head {
        display: flex;
        align-items: flex-end;
        justify-content: space-between;
        gap: 24px;
        padding: 0 0 15px 0;
        margin-bottom: 16px;
        border-bottom: 1px solid #e5e7eb;
    }
    .app-product {font-size: 0.88rem; line-height: 1.35; color: #475467; font-weight: 650;}
    .company-title {font-size: 1.82rem; line-height: 1.15; color: #101828; font-weight: 760; margin-top: 4px;}
    .head-meta {font-size: 0.86rem; line-height: 1.7; color: #667085; text-align: right; max-width: 50%;}
    .assessment-panel {
        min-height: 286px;
        border: 1px solid #eaecf0;
        border-left: 4px solid var(--signal-accent);
        border-radius: 8px;
        padding: 17px 19px 15px 18px;
        background: #ffffff;
    }
    .assessment-label {font-size: 0.78rem; line-height: 1.35; color: #667085; font-weight: 650;}
    .assessment-score {font-size: 2.6rem; line-height: 1.05; font-weight: 720; color: #101828; margin: 9px 0 13px 0;}
    .assessment-score span {font-size: 1rem; font-weight: 500; color: #667085;}
    .assessment-status {
        display: inline-block;
        margin-left: 10px;
        padding: 4px 9px;
        border-radius: 6px;
        color: var(--signal-accent);
        background: var(--signal-background);
        font-size: 0.82rem;
        font-weight: 650;
        vertical-align: middle;
    }
    .signal-name {font-size: 1rem; font-weight: 680; color: #1d2939; margin-bottom: 7px;}
    .signal-evidence {font-size: 0.86rem; line-height: 1.48; color: #475467; margin-bottom: 10px;}
    .signal-action {font-size: 0.84rem; line-height: 1.45; color: #344054; border-top: 1px solid #f2f4f7; padding-top: 10px;}
    .kpi-rail {
        display: grid;
        grid-template-columns: repeat(6, minmax(0, 1fr));
        border-top: 1px solid #e5e7eb;
        border-bottom: 1px solid #e5e7eb;
        margin: 15px 0 15px 0;
        padding: 12px 0;
    }
    .kpi-item {padding: 0 17px; min-height: 58px;}
    .kpi-item + .kpi-item {border-left: 1px solid #eaecf0;}
    .kpi-label {color: #667085; font-size: 0.77rem; font-weight: 560;}
    .kpi-value {color: #101828; font-size: 1.28rem; line-height: 1.45; font-weight: 690;}
    .kpi-change {font-size: 0.76rem; color: #027a48;}
    .kpi-change.caution {color: #b54708;}
    .small-note {color: #667085; font-size: 0.9rem;}
    .section-title {font-size: 1.32rem; font-weight: 740; margin: 8px 0 6px 0;}
    .risk-card {border:1px solid #e5e7eb;border-radius:8px;padding:12px 14px;margin-bottom:10px;background:#fff;}
    .st-key-pulse_mobile {display: none;}
    @media (max-width: 800px) {
        .app-head {display: block;}
        .head-meta {margin-top: 9px; max-width: 100%; text-align: left;}
        .company-title {font-size: 1.5rem;}
        .assessment-panel {min-height: 0;}
        .st-key-pulse_desktop {display: none;}
        .st-key-pulse_mobile {display: block;}
        .kpi-rail {grid-template-columns: repeat(2, minmax(0, 1fr)); row-gap: 12px;}
        .kpi-item:nth-child(odd) {border-left: 0;}
        .kpi-item:nth-child(n+3) {border-top: 1px solid #eaecf0; padding-top: 10px;}
    }
    </style>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Control Center")
    st.caption("Inputs and advanced settings are intentionally kept here to keep the main workspace clean.")

    with st.expander("Financial statement input", expanded=True):
        company_name = st.text_input("Company name", value="Demo Manufacturing Co.")
        industry = st.text_input("Industry / sector", value="Manufacturing")
        uploaded_file = st.file_uploader("Upload standard financial statements", type=["csv", "xlsx", "xls"])
        st.caption("Supports wide metric tables, long format year/item/value tables, and multi-sheet Excel statements.")
        sample_csv, sample_xlsx = load_sample_downloads()
        st.download_button(
            "Download CSV template (Excel-compatible)",
            data=sample_csv,
            file_name="sample_standard_financials.csv",
            mime="text/csv;charset=utf-8",
        )
        st.download_button(
            "Download Excel template (.xlsx)",
            data=sample_xlsx,
            file_name="sample_standard_financials.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        st.caption("For Microsoft Excel, the .xlsx download is recommended. The CSV export includes UTF-8 encoding support.")

    with st.expander("AI provider", expanded=True):
        api_mode = st.selectbox("AI provider / generation mode", list(API_PROFILES.keys()), index=0)
        selected_profile = API_PROFILES[api_mode]

        custom_api_key = ""
        custom_base_url = selected_profile["base_url"]
        custom_extra_headers_json = ""
        custom_extra_body_json = ""

        if api_mode in {"Built-in DeepSeek key", "Built-in OpenAI key"}:
            model_name = st.text_input("Model", value=selected_profile["model"], key=f"model_{api_mode}")
            st.caption(selected_profile["caption"])
        elif api_mode == "Local professional analyst":
            model_name = selected_profile["model"]
            st.caption(selected_profile["caption"])
        else:
            model_name = st.text_input("Model", value=selected_profile["model"], key=f"model_{api_mode}")
            custom_base_url = st.text_input(
                "API base URL",
                value=selected_profile["base_url"],
                key=f"base_url_{api_mode}",
                help="Examples: https://api.deepseek.com/v1, https://api.openai.com/v1, https://openrouter.ai/api/v1.",
            )
            custom_api_key = st.text_input("Visitor API key", type="password")
            st.caption(selected_profile["caption"])
            custom_extra_headers_json = st.text_area(
                "Extra headers JSON",
                value="",
                placeholder='{"HTTP-Referer": "https://example.com", "X-Title": "FinReport Analyst"}',
                height=80,
            )
            custom_extra_body_json = st.text_area(
                "Extra request body JSON",
                value="",
                placeholder='{"top_p": 0.9}',
                height=80,
            )

    with st.expander("AI style", expanded=False):
        analysis_style = st.selectbox(
            "Analysis style",
            ["CFO diagnostic", "Equity research", "Credit risk", "Audit review"],
            index=0,
        )
        output_language = st.selectbox("Output language", ["Chinese", "English"], index=0)
        extra_instruction = st.text_area(
            "Optional instruction",
            value=(
                "Focus on profitability quality, cash flow conversion, leverage, working-capital efficiency, "
                "and audit review points. Cite evidence for every major conclusion."
            ),
            height=100,
        )

try:
    if uploaded_file is not None:
        financials = load_financial_data(uploaded_file, filename=uploaded_file.name)
        source_label = uploaded_file.name
    else:
        financials = load_sample_data()
        source_label = "data/sample_standard_financials.csv"
except DataValidationError as exc:
    st.error(str(exc))
    st.stop()

metrics = calculate_metrics(financials)
risk_flags = detect_risks(metrics)
scorecard = build_professional_scorecard(metrics, risk_flags)
diagnostics = build_diagnostic_findings(metrics, risk_flags)
evidence_table = build_evidence_table(metrics)
insights = build_key_insights(metrics, risk_flags)
latest = latest_row(metrics)
overall_score = int(scorecard.loc[scorecard["category"] == "Overall", "score"].iloc[0])
high_risk_count = sum(1 for flag in risk_flags if flag.get("severity") == "High")
medium_risk_count = sum(1 for flag in risk_flags if flag.get("severity") == "Medium")
review_flag_count = high_risk_count + medium_risk_count
default_report = generate_rule_based_report(company_name, metrics, risk_flags)

priority_flags = [flag for flag in risk_flags if flag.get("severity") in {"High", "Medium"}]
primary_flag = priority_flags[0] if priority_flags else risk_flags[0]
overall_assessment = str(scorecard.loc[scorecard["category"] == "Overall", "assessment"].iloc[0])
if high_risk_count or overall_score < 55:
    signal_accent, signal_background = "#b42318", "#fef3f2"
elif medium_risk_count or overall_score < 75:
    signal_accent, signal_background = "#b54708", "#fffaeb"
else:
    signal_accent, signal_background = "#027a48", "#ecfdf3"

revenue_delta = latest.get("revenue_growth")
income_delta = latest.get("net_income_growth")
revenue_change = f"{float(revenue_delta):+.1%} YoY" if pd.notna(revenue_delta) else "No comparison"
income_change = f"{float(income_delta):+.1%} YoY" if pd.notna(income_delta) else "No comparison"

safe_company = escape(str(company_name))
safe_industry = escape(str(industry))
safe_source = escape(str(source_label))
safe_api_mode = escape(str(api_mode))
safe_assessment = escape(overall_assessment)
safe_category = escape(str(primary_flag["category"]))
safe_indicator = escape(str(primary_flag["indicator"]))
safe_evidence = escape(str(primary_flag["evidence"]))
safe_recommendation = escape(str(primary_flag["recommendation"]))

st.markdown(
    f"""
    <div class="app-head">
        <div>
            <div class="app-product">FinReport Analyst</div>
            <div class="company-title">{safe_company}</div>
        </div>
        <div class="head-meta">
            FY {int(latest["year"])} &nbsp;|&nbsp; {safe_industry} &nbsp;|&nbsp; {safe_source}<br>
            AI provider: {safe_api_mode}
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

signal_cols = st.columns([0.66, 1.34], vertical_alignment="top")
with signal_cols[0]:
    st.markdown(
        f"""
        <div class="assessment-panel" style="--signal-accent:{signal_accent};--signal-background:{signal_background};">
            <div class="assessment-label">LATEST ASSESSMENT &nbsp;|&nbsp; {review_flag_count} REVIEW FLAGS</div>
            <div class="assessment-score">{overall_score}<span> / 100</span><span class="assessment-status">{safe_assessment}</span></div>
            <div class="signal-name">{safe_category} - {safe_indicator}</div>
            <div class="signal-evidence">{safe_evidence}</div>
            <div class="signal-action"><strong>Review action:</strong> {safe_recommendation}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with signal_cols[1]:
    with st.container(key="pulse_desktop"):
        st.plotly_chart(
            make_financial_pulse_chart(metrics, overall_score, review_flag_count),
            width="stretch",
            config={"displayModeBar": False},
        )
    with st.container(key="pulse_mobile"):
        st.plotly_chart(
            make_mobile_financial_trend_chart(metrics),
            width="stretch",
            config={"displayModeBar": False},
        )

st.markdown(
    f"""
    <div class="kpi-rail">
        <div class="kpi-item"><div class="kpi-label">Revenue</div><div class="kpi-value">{fmt_amount(latest.get("revenue"))}</div><div class="kpi-change">{revenue_change}</div></div>
        <div class="kpi-item"><div class="kpi-label">Net income</div><div class="kpi-value">{fmt_amount(latest.get("net_income"))}</div><div class="kpi-change">{income_change}</div></div>
        <div class="kpi-item"><div class="kpi-label">ROE</div><div class="kpi-value">{fmt_pct(latest.get("return_on_equity"))}</div></div>
        <div class="kpi-item"><div class="kpi-label">Cash quality</div><div class="kpi-value">{fmt_pct(latest.get("ocf_to_net_income"))}</div><div class="kpi-change caution">Needs review</div></div>
        <div class="kpi-item"><div class="kpi-label">Current ratio</div><div class="kpi-value">{fmt_ratio(latest.get("current_ratio"))}</div></div>
        <div class="kpi-item"><div class="kpi-label">Debt / assets</div><div class="kpi-value">{fmt_pct(latest.get("debt_to_assets"))}</div></div>
    </div>
    """,
    unsafe_allow_html=True,
)

workspace = st.radio("Workspace", WORKSPACES, horizontal=True, label_visibility="collapsed")
st.divider()

if workspace == "Overview":
    overview_cols = st.columns([1.2, 0.8], vertical_alignment="top")
    with overview_cols[0]:
        st.markdown('<div class="section-title">Analyst Highlights</div>', unsafe_allow_html=True)
        for insight in insights[:4]:
            st.markdown(f"- {insight}")
    with overview_cols[1]:
        st.markdown('<div class="section-title">AI Brief</div>', unsafe_allow_html=True)
        st.caption("Create an evidence-grounded brief using the configured DeepSeek analyst.")
        render_quick_ai_memo(
            company_name,
            metrics,
            risk_flags,
            "Built-in DeepSeek key",
            os.getenv("DEEPSEEK_MODEL", DEFAULT_DEEPSEEK_MODEL),
            "",
            DEEPSEEK_BASE_URL,
            "",
            "",
            industry,
            analysis_style,
            output_language,
            scorecard,
            diagnostics,
        )
    with st.expander("Health score breakdown and supporting evidence", expanded=False):
        score_cols = st.columns([1, 1])
        with score_cols[0]:
            st.plotly_chart(make_scorecard_chart(scorecard), width="stretch")
        with score_cols[1]:
            st.dataframe(scorecard, width="stretch", hide_index=True)

elif workspace == "AI Analyst":
    st.markdown('<div class="section-title">AI Analyst Studio</div>', unsafe_allow_html=True)
    st.caption(
        "The model receives only normalized statements, Python-calculated metrics, scorecard, diagnostics, and risk flags."
    )

    ai_cols = st.columns(4)
    ai_cols[0].metric("Provider", api_mode)
    ai_cols[1].metric("Model", model_name if len(model_name) <= 18 else f"{model_name[:15]}...")
    ai_cols[2].metric("Style", analysis_style)
    ai_cols[3].metric("Evidence Rows", len(evidence_table))

    with st.expander("Grounding payload sent to the AI model", expanded=False):
        st.json(
            build_analysis_payload(
                company_name=company_name,
                metrics=metrics,
                risk_flags=risk_flags,
                industry=industry,
                analysis_style=analysis_style,
                scorecard=scorecard,
                diagnostics=diagnostics,
            )
        )

    memo_cols = st.columns([1, 1, 2])
    if memo_cols[0].button("Generate AI memo", type="primary", width="stretch"):
        with st.spinner("Generating evidence-grounded AI memo..."):
            memo_text, memo_warning = generate_configured_report(
                company_name=company_name,
                metrics=metrics,
                risk_flags=risk_flags,
                api_mode=api_mode,
                model=model_name.strip(),
                api_key=custom_api_key,
                base_url=custom_base_url,
                extra_instruction=extra_instruction,
                extra_headers_json=custom_extra_headers_json,
                extra_body_json=custom_extra_body_json,
                industry=industry,
                analysis_style=analysis_style,
                output_language=output_language,
                scorecard=scorecard,
                diagnostics=diagnostics,
            )
            st.session_state.ai_memo_text = memo_text
            st.session_state.ai_memo_warning = memo_warning

    if memo_cols[1].button("Use local analyst memo", width="stretch"):
        memo_text, memo_warning = generate_configured_report(
            company_name=company_name,
            metrics=metrics,
            risk_flags=risk_flags,
            api_mode="Local professional analyst",
            model="local-professional-analyst",
        )
        st.session_state.ai_memo_text = memo_text
        st.session_state.ai_memo_warning = memo_warning

    if st.session_state.get("ai_memo_warning"):
        st.warning(st.session_state.ai_memo_warning)
    if st.session_state.get("ai_memo_text"):
        st.markdown(st.session_state.ai_memo_text)
        st.download_button(
            "Download AI memo",
            data=st.session_state.ai_memo_text.encode("utf-8"),
            file_name=f"{company_name.replace(' ', '_')}_ai_memo.md",
            mime="text/markdown",
        )

    st.markdown("#### Ask the AI Analyst")
    default_question = "这家公司的利润质量和现金流风险如何？请引用具体指标回答。"
    analyst_question = st.text_area("Question about the uploaded statements", value=default_question, height=90)
    if st.button("Ask selected AI provider", width="stretch"):
        with st.spinner("Answering with selected AI provider..."):
            answer_text, answer_warning = generate_configured_answer(
                company_name=company_name,
                metrics=metrics,
                risk_flags=risk_flags,
                question=analyst_question,
                api_mode=api_mode,
                model=model_name.strip(),
                api_key=custom_api_key,
                base_url=custom_base_url,
                extra_instruction=extra_instruction,
                extra_headers_json=custom_extra_headers_json,
                extra_body_json=custom_extra_body_json,
                industry=industry,
                analysis_style=analysis_style,
                output_language=output_language,
                scorecard=scorecard,
                diagnostics=diagnostics,
            )
            st.session_state.ai_answer_text = answer_text
            st.session_state.ai_answer_warning = answer_warning

    if st.session_state.get("ai_answer_warning"):
        st.warning(st.session_state.ai_answer_warning)
    if st.session_state.get("ai_answer_text"):
        st.markdown(st.session_state.ai_answer_text)

elif workspace == "Financial Dashboard":
    st.markdown('<div class="section-title">Financial Dashboard</div>', unsafe_allow_html=True)
    chart_cols = st.columns(2)
    with chart_cols[0]:
        st.plotly_chart(make_income_cashflow_chart(metrics), width="stretch")
    with chart_cols[1]:
        st.plotly_chart(make_margin_chart(metrics), width="stretch")

    chart_cols_2 = st.columns(2)
    with chart_cols_2[0]:
        st.plotly_chart(make_solvency_chart(metrics), width="stretch")
    with chart_cols_2[1]:
        st.plotly_chart(make_ratio_heatmap(metrics), width="stretch")

    chart_cols_3 = st.columns(2)
    with chart_cols_3[0]:
        st.plotly_chart(make_dupont_chart(metrics), width="stretch")
    with chart_cols_3[1]:
        st.plotly_chart(make_working_capital_chart(metrics), width="stretch")

    with st.expander("Statement and ratio tables", expanded=False):
        st.subheader("Common-size Income Statement")
        st.dataframe(build_common_size_table(financials), width="stretch", hide_index=True)
        st.subheader("Cleaned Financial Statement Fields")
        st.dataframe(financials, width="stretch", hide_index=True)
        st.subheader("Calculated Professional Metrics")
        st.dataframe(metrics, width="stretch", hide_index=True)

elif workspace == "Risk & Evidence":
    st.markdown('<div class="section-title">Risk & Evidence</div>', unsafe_allow_html=True)
    st.subheader("Evidence Trail for AI and Human Review")
    st.dataframe(evidence_table, width="stretch", hide_index=True)

    st.subheader("Professional Diagnostic Findings")
    st.dataframe(diagnostics, width="stretch", hide_index=True)

    st.subheader("Explainable Risk Review")
    if risk_flags:
        for flag in risk_flags:
            color = severity_color(str(flag["severity"]))
            st.markdown(
                f"""
                <div class="risk-card" style="border-left:5px solid {color};">
                    <div style="font-weight:700;color:{color};">{flag['severity']} | {flag['category']} | {flag['indicator']} | {flag['year']}</div>
                    <div style="color:#344054;margin-top:4px;">{flag['evidence']}</div>
                    <div style="color:#667085;margin-top:4px;">{flag['recommendation']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
    else:
        st.info("No risk flag was generated.")

elif workspace == "Reports":
    st.markdown('<div class="section-title">Report Generator</div>', unsafe_allow_html=True)
    if "report_text" not in st.session_state or st.session_state.get("report_company") != company_name:
        st.session_state.report_text = default_report
        st.session_state.report_company = company_name
        st.session_state.report_mode = "Rule-based professional"
        st.session_state.report_warning = None

    action_cols = st.columns([1, 1, 2])
    if action_cols[0].button("Generate rule report", width="stretch"):
        st.session_state.report_text = default_report
        st.session_state.report_mode = "Rule-based professional"
        st.session_state.report_warning = None

    if action_cols[1].button("Generate AI report", type="primary", width="stretch"):
        with st.spinner("Generating report with selected AI provider..."):
            report_text, warning = generate_configured_report(
                company_name=company_name,
                metrics=metrics,
                risk_flags=risk_flags,
                api_mode=api_mode,
                model=model_name.strip(),
                api_key=custom_api_key,
                base_url=custom_base_url,
                extra_instruction=extra_instruction,
                extra_headers_json=custom_extra_headers_json,
                extra_body_json=custom_extra_body_json,
                industry=industry,
                analysis_style=analysis_style,
                output_language=output_language,
                scorecard=scorecard,
                diagnostics=diagnostics,
            )
            st.session_state.report_text = report_text
            st.session_state.report_mode = api_mode
            st.session_state.report_warning = warning

    st.caption(f"Current report mode: {st.session_state.get('report_mode', 'Rule-based professional')}")
    if st.session_state.get("report_warning"):
        st.warning(st.session_state.report_warning)
    st.markdown(st.session_state.report_text)
    st.download_button(
        "Download report as Markdown",
        data=st.session_state.report_text.encode("utf-8"),
        file_name=f"{company_name.replace(' ', '_')}_financial_analysis.md",
        mime="text/markdown",
    )

else:
    st.markdown('<div class="section-title">API & Template</div>', unsafe_allow_html=True)
    st.markdown(
        """
        **Built-in DeepSeek key** is now the default server-side AI provider. Visitor-key modes remain available in the sidebar.

        Supported visitor modes:
        - DeepSeek: `https://api.deepseek.com/v1`
        - OpenAI: `https://api.openai.com/v1`
        - OpenRouter: `https://openrouter.ai/api/v1`
        - DashScope compatible mode: `https://dashscope.aliyuncs.com/compatible-mode/v1`

        Visitor keys stay in Streamlit session memory only. The app sends only the financial analysis payload, not local secrets.
        """
    )

    if api_mode in VISITOR_KEY_MODES:
        if st.button("Test visitor API connection"):
            if not custom_api_key:
                st.error("Please enter a visitor API key first.")
            else:
                with st.spinner("Testing visitor API..."):
                    try:
                        result = test_openai_compatible_api(
                            custom_api_key,
                            custom_base_url,
                            model_name.strip(),
                            extra_headers_json=custom_extra_headers_json,
                            extra_body_json=custom_extra_body_json,
                        )
                        st.success(f"API test succeeded: {result[:80]}")
                    except Exception as exc:
                        st.error(f"API test failed: {exc}")
    else:
        st.info("Select a visitor-key provider in the sidebar to test a user-provided API.")

    st.subheader("Supported Standard Statement Format")
    st.markdown(
        """
        Recommended CSV/Excel long format:

        `statement, item, year, value`

        The system maps common English and Chinese line items such as `营业收入`, `净利润`, `资产总计`, `负债合计`,
        `流动资产合计`, `流动负债合计`, and `经营活动产生的现金流量净额` into standardized analysis fields.
        """
    )
    st.dataframe(pd.read_csv(SAMPLE_FILE).head(30), width="stretch", hide_index=True)
