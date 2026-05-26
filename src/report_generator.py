from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

import pandas as pd


DEFAULT_MODEL = "gpt-5-mini"
DEFAULT_DEEPSEEK_MODEL = "deepseek-chat"
DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"

CORE_METRIC_COLUMNS = [
    "year",
    "revenue",
    "gross_profit",
    "operating_income",
    "net_income",
    "operating_cash_flow",
    "free_cash_flow",
    "gross_margin",
    "operating_margin",
    "net_margin",
    "return_on_assets",
    "return_on_equity",
    "asset_turnover",
    "equity_multiplier",
    "dupont_roe",
    "debt_to_assets",
    "debt_to_equity",
    "debt_to_ebit",
    "interest_coverage",
    "current_ratio",
    "quick_ratio",
    "cash_ratio",
    "working_capital",
    "working_capital_to_revenue",
    "ocf_margin",
    "ocf_to_net_income",
    "fcf_margin",
    "capex_to_revenue",
    "accrual_ratio",
    "days_sales_outstanding",
    "days_inventory_outstanding",
    "days_payable_outstanding",
    "cash_conversion_cycle",
    "revenue_growth",
    "net_income_growth",
    "free_cash_flow_growth",
]


def load_local_env(path: str | Path = ".env.local") -> None:
    """Load local env values without printing secrets or requiring python-dotenv."""

    env_path = Path(path)
    if not env_path.exists():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _format_number(value: Any) -> str:
    if pd.isna(value):
        return "N/A"
    return f"{float(value):,.0f}"


def _format_ratio(value: Any) -> str:
    if pd.isna(value):
        return "N/A"
    return f"{float(value):.2f}x"


def _format_pct(value: Any) -> str:
    if pd.isna(value):
        return "N/A"
    return f"{float(value):.1%}"


def _json_safe(value: Any) -> Any:
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def _safe_records(df: pd.DataFrame, columns: list[str] | None = None, tail: int | None = None) -> list[dict[str, Any]]:
    if df.empty:
        return []
    working = df.copy()
    if columns is not None:
        available = [column for column in columns if column in working.columns]
        working = working[available]
    if tail:
        working = working.tail(tail)
    records = working.to_dict(orient="records")
    return [{key: _json_safe(value) for key, value in record.items()} for record in records]


def build_analysis_payload(
    company_name: str,
    metrics: pd.DataFrame,
    risk_flags: list[dict[str, Any]],
    industry: str = "",
    analysis_style: str = "CFO diagnostic",
    scorecard: pd.DataFrame | None = None,
    diagnostics: pd.DataFrame | None = None,
) -> dict[str, Any]:
    ordered = metrics.sort_values("year").reset_index(drop=True)
    latest = ordered.iloc[-1] if not ordered.empty else pd.Series(dtype="object")
    years = [int(year) for year in ordered["year"].dropna().tolist()] if "year" in ordered.columns else []

    latest_snapshot = {
        key: _json_safe(latest.get(key))
        for key in CORE_METRIC_COLUMNS
        if key in ordered.columns
    }

    return {
        "company_name": company_name,
        "industry_context": industry or "Not provided",
        "analysis_style": analysis_style,
        "available_years": years,
        "latest_snapshot": latest_snapshot,
        "financial_metrics_last_5_years": _safe_records(ordered, CORE_METRIC_COLUMNS, tail=5),
        "risk_flags": risk_flags,
        "professional_scorecard": _safe_records(scorecard if scorecard is not None else pd.DataFrame()),
        "diagnostic_findings": _safe_records(diagnostics if diagnostics is not None else pd.DataFrame()),
        "analysis_framework": {
            "profitability": "Assess margin structure, ROA, ROE, operating leverage, and whether profit growth is sustainable.",
            "growth_quality": "Compare revenue growth, net income growth, and cash flow growth; flag divergence.",
            "liquidity": "Assess current ratio, quick ratio, cash ratio, working capital, and near-term pressure.",
            "solvency": "Assess leverage, debt-to-equity, debt-to-assets, interest coverage, and refinancing risk.",
            "cash_flow_quality": "Compare operating cash flow with net income and free cash flow; review accrual pressure.",
            "working_capital": "Review receivables, inventory, payables, and cash conversion cycle.",
            "dupont": "Decompose ROE into net margin, asset turnover, and equity multiplier.",
            "review_controls": "Separate data-backed conclusions from assumptions; request footnotes, peer data, or market context when missing.",
        },
        "guardrails": [
            "Use only the uploaded statements and Python-calculated metrics in this JSON.",
            "Do not invent market prices, news, peer averages, management commentary, or footnote details.",
            "Every important conclusion should reference a metric, year, risk flag, or diagnostic finding.",
            "If data is insufficient for a conclusion, say exactly what data is missing.",
            "This is an educational analysis draft, not investment, audit, accounting, legal, or tax advice.",
        ],
    }


def build_llm_messages(
    company_name: str,
    metrics: pd.DataFrame,
    risk_flags: list[dict[str, Any]],
    extra_instruction: str | None = None,
    industry: str = "",
    analysis_style: str = "CFO diagnostic",
    output_language: str = "Chinese",
    scorecard: pd.DataFrame | None = None,
    diagnostics: pd.DataFrame | None = None,
) -> tuple[str, str]:
    payload = build_analysis_payload(
        company_name=company_name,
        metrics=metrics,
        risk_flags=risk_flags,
        industry=industry,
        analysis_style=analysis_style,
        scorecard=scorecard,
        diagnostics=diagnostics,
    )

    system_message = (
        "You are a cautious senior financial statement analyst. "
        "You must ground every conclusion in the JSON evidence supplied by the user. "
        "Do not invent facts, market data, company news, peer averages, or management commentary. "
        f"Write in {output_language}. "
        "Use a professional but readable tone. Include metric references such as year, ratio, amount, or risk flag. "
        "When evidence is weak, explicitly mark it as a review item."
    )
    if extra_instruction:
        system_message += f" Additional user instruction: {extra_instruction.strip()}"

    user_message = (
        "Generate a structured professional financial statement analysis report from this JSON.\n"
        "Required sections:\n"
        "1. Executive conclusion with 3-5 most important findings\n"
        "2. Profitability and margin quality\n"
        "3. Growth quality and sustainability\n"
        "4. Liquidity and solvency\n"
        "5. Cash-flow quality and accrual risk\n"
        "6. Working-capital efficiency\n"
        "7. DuPont ROE interpretation\n"
        "8. Risk warnings with evidence\n"
        "9. Human review checklist and missing data\n"
        "10. Disclaimer\n\n"
        f"{json.dumps(payload, ensure_ascii=False, indent=2)}"
    )
    return system_message, user_message


def build_qa_messages(
    company_name: str,
    metrics: pd.DataFrame,
    risk_flags: list[dict[str, Any]],
    question: str,
    extra_instruction: str | None = None,
    industry: str = "",
    analysis_style: str = "CFO diagnostic",
    output_language: str = "Chinese",
    scorecard: pd.DataFrame | None = None,
    diagnostics: pd.DataFrame | None = None,
) -> tuple[str, str]:
    payload = build_analysis_payload(
        company_name=company_name,
        metrics=metrics,
        risk_flags=risk_flags,
        industry=industry,
        analysis_style=analysis_style,
        scorecard=scorecard,
        diagnostics=diagnostics,
    )
    system_message = (
        "You are an evidence-grounded financial statement Q&A assistant. "
        f"Answer in {output_language}. "
        "Use only the supplied JSON metrics, scorecard, diagnostics, and risk flags. "
        "If the answer needs external information, say what is missing instead of guessing."
    )
    if extra_instruction:
        system_message += f" Additional user instruction: {extra_instruction.strip()}"
    user_message = (
        f"Company: {company_name}\n"
        f"Question: {question.strip()}\n\n"
        "Answer the question with concise professional reasoning, cite the supporting metrics, "
        "and end with a short human-review note.\n\n"
        f"{json.dumps(payload, ensure_ascii=False, indent=2)}"
    )
    return system_message, user_message


def call_openai_compatible_chat(
    api_key: str,
    base_url: str,
    model: str,
    system_message: str,
    user_message: str,
    extra_headers: dict[str, str] | None = None,
    extra_body: dict[str, Any] | None = None,
    max_tokens: int = 2200,
) -> str:
    if not api_key:
        raise RuntimeError("API key is required for this provider mode.")
    if not model:
        raise RuntimeError("Model name is required for this provider mode.")

    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError("The openai package is not installed. Run: pip install -r requirements.txt") from exc

    kwargs: dict[str, Any] = {"api_key": api_key, "timeout": 75.0}
    if base_url:
        kwargs["base_url"] = base_url.rstrip("/")
    if extra_headers:
        kwargs["default_headers"] = {str(key): str(value) for key, value in extra_headers.items()}

    client = OpenAI(**kwargs)
    request_kwargs: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_message},
            {"role": "user", "content": user_message},
        ],
        "temperature": 0.2,
        "max_tokens": max_tokens,
    }
    if extra_body:
        request_kwargs["extra_body"] = extra_body

    response = client.chat.completions.create(**request_kwargs)
    content = response.choices[0].message.content
    if not content:
        raise RuntimeError("The API returned an empty response.")
    return content.strip()


def parse_json_object(value: str, label: str) -> dict[str, Any]:
    if not value.strip():
        return {}
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"{label} must be a valid JSON object: {exc}") from exc
    if not isinstance(parsed, dict):
        raise RuntimeError(f"{label} must be a JSON object, for example {{\"key\": \"value\"}}.")
    return parsed


def test_openai_compatible_api(
    api_key: str,
    base_url: str,
    model: str,
    extra_headers_json: str = "",
    extra_body_json: str = "",
) -> str:
    system_message = "You are a connection test. Reply with OK only."
    user_message = "Reply with OK only."
    extra_headers = parse_json_object(extra_headers_json, "Extra headers JSON")
    extra_body = parse_json_object(extra_body_json, "Extra request body JSON")
    return call_openai_compatible_chat(
        api_key,
        base_url,
        model,
        system_message,
        user_message,
        extra_headers=extra_headers,
        extra_body=extra_body,
        max_tokens=40,
    )


def generate_rule_based_report(company_name: str, metrics: pd.DataFrame, risk_flags: list[dict[str, Any]]) -> str:
    latest = metrics.sort_values("year").iloc[-1]
    previous = metrics.sort_values("year").iloc[-2] if len(metrics) >= 2 else None

    trend_sentence = ""
    if previous is not None:
        trend_sentence = (
            f"Revenue growth was {_format_pct(latest.get('revenue_growth'))}, "
            f"while net income growth was {_format_pct(latest.get('net_income_growth'))}."
        )

    high_count = sum(1 for flag in risk_flags if flag.get("severity") == "High")
    medium_count = sum(1 for flag in risk_flags if flag.get("severity") == "Medium")

    risk_lines = "\n".join(
        f"- **{flag['severity']} | {flag['category']} | {flag['indicator']}**: "
        f"{flag['evidence']} {flag['recommendation']}"
        for flag in risk_flags
    ) or "- No risk flag was generated."

    report = f"""# {company_name} Financial Statement Analysis Report

## 1. Executive Summary
The latest fiscal year in the dataset is **{int(latest['year'])}**. Revenue was **{_format_number(latest.get('revenue'))}**, net income was **{_format_number(latest.get('net_income'))}**, and operating cash flow was **{_format_number(latest.get('operating_cash_flow'))}**. {trend_sentence}

The rule engine identified **{high_count} high-severity** and **{medium_count} medium-severity** risk signals. The report should be treated as an analytical draft for human review, not as investment advice.

## 2. Profitability
- Gross margin: **{_format_pct(latest.get('gross_margin'))}**
- Operating margin: **{_format_pct(latest.get('operating_margin'))}**
- Net margin: **{_format_pct(latest.get('net_margin'))}**
- Return on assets: **{_format_pct(latest.get('return_on_assets'))}**
- Return on equity: **{_format_pct(latest.get('return_on_equity'))}**

## 3. Liquidity and Solvency
- Current ratio: **{_format_ratio(latest.get('current_ratio'))}**
- Quick ratio: **{_format_ratio(latest.get('quick_ratio'))}**
- Debt-to-assets: **{_format_pct(latest.get('debt_to_assets'))}**
- Debt-to-equity: **{_format_ratio(latest.get('debt_to_equity'))}**

## 4. Cash Flow Quality
- Operating cash flow margin: **{_format_pct(latest.get('ocf_margin'))}**
- Operating cash flow / net income: **{_format_pct(latest.get('ocf_to_net_income'))}**
- Free cash flow: **{_format_number(latest.get('free_cash_flow'))}**

## 5. Risk Flags
{risk_lines}

## 6. Human Review Checklist
- Compare the ratio thresholds with the company's industry average.
- Review notes to financial statements for debt maturity, receivable quality, and one-off gains or losses.
- Confirm whether accounting policies changed during the analysis period.
- Use this output as a decision-support draft and retain final judgment with a human reviewer.

## 7. Disclaimer
This report is generated for educational and analytical assistance only. It does not constitute investment, accounting, audit, legal, or tax advice.
"""
    return report.strip()


def generate_local_ai_fallback_report(
    company_name: str,
    metrics: pd.DataFrame,
    risk_flags: list[dict[str, Any]],
    failure_reason: str | None = None,
) -> str:
    ordered = metrics.sort_values("year").reset_index(drop=True)
    latest = ordered.iloc[-1]
    first = ordered.iloc[0]
    high_flags = [flag for flag in risk_flags if flag.get("severity") == "High"]
    medium_flags = [flag for flag in risk_flags if flag.get("severity") == "Medium"]

    revenue_cagr = None
    if len(ordered) > 1 and first.get("revenue", 0):
        periods = int(latest["year"] - first["year"]) or len(ordered) - 1
        if periods > 0:
            revenue_cagr = (latest["revenue"] / first["revenue"]) ** (1 / periods) - 1

    risk_summary = "\n".join(
        f"- **{flag['severity']} | {flag['category']} | {flag['indicator']}**："
        f"{flag['evidence']} 建议：{flag['recommendation']}"
        for flag in risk_flags
    ) or "- 暂未触发高、中等级别风险规则。"

    status_note = ""
    if failure_reason:
        short_reason = str(failure_reason).strip().replace("\n", " ")[:240]
        status_note = (
            "\n> 生成说明：外部 API 调用未成功，本报告使用本地专业分析器兜底生成；"
            f"失败原因：{short_reason}。所有结论仍然只基于 Python 计算得到的财务指标和风险规则。\n"
        )

    report = f"""# {company_name} 财务报表智能分析报告
{status_note}
## 1. 核心结论
本报告覆盖 **{int(first['year'])}-{int(latest['year'])}** 年财务数据。最新年度 **{int(latest['year'])}** 的收入为 **{_format_number(latest.get('revenue'))}**，净利润为 **{_format_number(latest.get('net_income'))}**，经营现金流为 **{_format_number(latest.get('operating_cash_flow'))}**。

从趋势看，最新年度收入同比增速为 **{_format_pct(latest.get('revenue_growth'))}**，净利润同比增速为 **{_format_pct(latest.get('net_income_growth'))}**。样本期收入复合增速约为 **{_format_pct(revenue_cagr)}**。风险规则共识别出 **{len(high_flags)} 个高风险信号** 和 **{len(medium_flags)} 个中等风险信号**。

## 2. 盈利能力分析
最新年度毛利率为 **{_format_pct(latest.get('gross_margin'))}**，营业利润率为 **{_format_pct(latest.get('operating_margin'))}**，净利率为 **{_format_pct(latest.get('net_margin'))}**。ROA 为 **{_format_pct(latest.get('return_on_assets'))}**，ROE 为 **{_format_pct(latest.get('return_on_equity'))}**。

如果净利率或 ROE 出现下滑，应进一步拆分成本率、期间费用率和非经常性损益，判断利润变化来自主营业务压力还是一次性项目。

## 3. 流动性与偿债能力
最新年度流动比率为 **{_format_ratio(latest.get('current_ratio'))}**，速动比率为 **{_format_ratio(latest.get('quick_ratio'))}**。资产负债率为 **{_format_pct(latest.get('debt_to_assets'))}**，产权比率为 **{_format_ratio(latest.get('debt_to_equity'))}**。

这些指标用于判断短期偿债压力和资本结构稳健性。若流动比率低于 1 或资产负债率持续上升，说明公司可能更依赖外部融资或营运资金周转。

## 4. 现金流质量
最新年度经营现金流率为 **{_format_pct(latest.get('ocf_margin'))}**，经营现金流/净利润为 **{_format_pct(latest.get('ocf_to_net_income'))}**，自由现金流为 **{_format_number(latest.get('free_cash_flow'))}**。

经营现金流是检验利润质量的重要指标。若净利润为正但经营现金流偏弱，需重点检查应收账款、存货、收入确认和营运资本变化。

## 5. 营运资本效率
现金转换周期约为 **{_format_number(latest.get('cash_conversion_cycle'))} 天**，应收账款周转天数为 **{_format_number(latest.get('days_sales_outstanding'))} 天**，存货周转天数为 **{_format_number(latest.get('days_inventory_outstanding'))} 天**。如果现金转换周期拉长，应优先复核应收账款账龄、存货跌价和供应商付款条件。

## 6. 杜邦分析
ROE 可以拆分为净利率、资产周转率和权益乘数。最新年度净利率为 **{_format_pct(latest.get('net_margin'))}**，资产周转率为 **{_format_ratio(latest.get('asset_turnover'))}**，权益乘数为 **{_format_ratio(latest.get('equity_multiplier'))}**。这有助于判断 ROE 来自经营效率、盈利能力还是财务杠杆。

## 7. 风险预警
{risk_summary}

## 8. 人工复核建议
- 将上述比率与同行业公司或行业均值比较，避免只看绝对阈值。
- 复核财报附注中的债务期限、应收账款账龄、存货跌价和一次性损益。
- 对风险信号进行人工判断，确认是否由临时因素、会计政策变化或业务周期造成。
- 本系统输出应作为分析初稿，不应替代专业审计、投资或法律判断。

## 9. 免责声明
本报告仅用于课程项目展示和财务分析辅助，不构成投资建议、审计意见、会计意见、法律意见或税务意见。
"""
    return report.strip()


def generate_local_answer(
    company_name: str,
    metrics: pd.DataFrame,
    risk_flags: list[dict[str, Any]],
    question: str,
) -> str:
    ordered = metrics.sort_values("year").reset_index(drop=True)
    latest = ordered.iloc[-1]
    risk_lines = "\n".join(
        f"- {flag['severity']} | {flag['category']} | {flag['indicator']}：{flag['evidence']}"
        for flag in risk_flags[:5]
    ) or "- 暂未触发主要风险规则。"

    return f"""## 本地财报助手回答
你的问题：**{question.strip()}**

基于 {company_name} 最新年度 **{int(latest['year'])}** 的 Python 指标计算：

- 收入：**{_format_number(latest.get('revenue'))}**，同比增速 **{_format_pct(latest.get('revenue_growth'))}**
- 净利润：**{_format_number(latest.get('net_income'))}**，净利率 **{_format_pct(latest.get('net_margin'))}**
- ROE：**{_format_pct(latest.get('return_on_equity'))}**，资产周转率 **{_format_ratio(latest.get('asset_turnover'))}**，权益乘数 **{_format_ratio(latest.get('equity_multiplier'))}**
- 流动比率：**{_format_ratio(latest.get('current_ratio'))}**，速动比率 **{_format_ratio(latest.get('quick_ratio'))}**
- 资产负债率：**{_format_pct(latest.get('debt_to_assets'))}**，产权比率 **{_format_ratio(latest.get('debt_to_equity'))}**
- 经营现金流/净利润：**{_format_pct(latest.get('ocf_to_net_income'))}**，自由现金流 **{_format_number(latest.get('free_cash_flow'))}**

主要风险信号：
{risk_lines}

结论应结合行业均值、财报附注和管理层解释进一步复核；当前回答只基于已上传财务报表和系统计算指标。
"""


def generate_ai_report(
    company_name: str,
    metrics: pd.DataFrame,
    risk_flags: list[dict[str, Any]],
    model: str | None = None,
    max_attempts: int = 3,
    extra_instruction: str = "",
    industry: str = "",
    analysis_style: str = "CFO diagnostic",
    output_language: str = "Chinese",
    scorecard: pd.DataFrame | None = None,
    diagnostics: pd.DataFrame | None = None,
) -> str:
    load_local_env()
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY was not found. Please configure .env.local or use another provider mode.")

    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError("The openai package is not installed. Run: pip install -r requirements.txt") from exc

    selected_model = model or os.getenv("OPENAI_MODEL", DEFAULT_MODEL)
    instructions, prompt = build_llm_messages(
        company_name,
        metrics,
        risk_flags,
        extra_instruction=extra_instruction,
        industry=industry,
        analysis_style=analysis_style,
        output_language=output_language,
        scorecard=scorecard,
        diagnostics=diagnostics,
    )

    client = OpenAI(timeout=75.0)
    last_error: Exception | None = None
    attempts = max(1, max_attempts)
    for attempt in range(attempts):
        try:
            response = client.responses.create(
                model=selected_model,
                instructions=instructions,
                input=prompt,
                max_output_tokens=2200,
            )
            return response.output_text.strip()
        except Exception as exc:
            last_error = exc
            if attempt == attempts - 1:
                break
            time.sleep(1.5 * (attempt + 1))

    raise RuntimeError(f"OpenAI report generation failed after retries: {last_error}")


def generate_ai_answer(
    company_name: str,
    metrics: pd.DataFrame,
    risk_flags: list[dict[str, Any]],
    question: str,
    model: str | None = None,
    extra_instruction: str = "",
    industry: str = "",
    analysis_style: str = "CFO diagnostic",
    output_language: str = "Chinese",
    scorecard: pd.DataFrame | None = None,
    diagnostics: pd.DataFrame | None = None,
) -> str:
    load_local_env()
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY was not found. Please configure .env.local or use another provider mode.")

    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError("The openai package is not installed. Run: pip install -r requirements.txt") from exc

    selected_model = model or os.getenv("OPENAI_MODEL", DEFAULT_MODEL)
    instructions, prompt = build_qa_messages(
        company_name,
        metrics,
        risk_flags,
        question,
        extra_instruction=extra_instruction,
        industry=industry,
        analysis_style=analysis_style,
        output_language=output_language,
        scorecard=scorecard,
        diagnostics=diagnostics,
    )
    client = OpenAI(timeout=75.0)
    response = client.responses.create(
        model=selected_model,
        instructions=instructions,
        input=prompt,
        max_output_tokens=1200,
    )
    return response.output_text.strip()


def generate_ai_report_with_fallback(
    company_name: str,
    metrics: pd.DataFrame,
    risk_flags: list[dict[str, Any]],
    model: str | None = None,
    **kwargs: Any,
) -> tuple[str, str | None]:
    try:
        return generate_ai_report(company_name, metrics, risk_flags, model=model, max_attempts=1, **kwargs), None
    except Exception as exc:
        warning = (
            "Built-in OpenAI generation failed, so a local professional analyst report was generated instead. "
            f"API error: {exc}"
        )
        return generate_local_ai_fallback_report(company_name, metrics, risk_flags, str(exc)), warning


def generate_ai_answer_with_fallback(
    company_name: str,
    metrics: pd.DataFrame,
    risk_flags: list[dict[str, Any]],
    question: str,
    model: str | None = None,
    **kwargs: Any,
) -> tuple[str, str | None]:
    try:
        return generate_ai_answer(company_name, metrics, risk_flags, question, model=model, **kwargs), None
    except Exception as exc:
        warning = (
            "Built-in OpenAI Q&A failed, so a local evidence-based answer was generated instead. "
            f"API error: {exc}"
        )
        return generate_local_answer(company_name, metrics, risk_flags, question), warning


def generate_configured_report(
    company_name: str,
    metrics: pd.DataFrame,
    risk_flags: list[dict[str, Any]],
    api_mode: str,
    model: str,
    api_key: str = "",
    base_url: str = "",
    extra_instruction: str = "",
    extra_headers_json: str = "",
    extra_body_json: str = "",
    industry: str = "",
    analysis_style: str = "CFO diagnostic",
    output_language: str = "Chinese",
    scorecard: pd.DataFrame | None = None,
    diagnostics: pd.DataFrame | None = None,
) -> tuple[str, str | None]:
    if api_mode == "Local professional analyst":
        return generate_local_ai_fallback_report(company_name, metrics, risk_flags), None

    shared_kwargs = {
        "extra_instruction": extra_instruction,
        "industry": industry,
        "analysis_style": analysis_style,
        "output_language": output_language,
        "scorecard": scorecard,
        "diagnostics": diagnostics,
    }

    if api_mode == "Built-in OpenAI key":
        return generate_ai_report_with_fallback(company_name, metrics, risk_flags, model=model, **shared_kwargs)

    if api_mode == "Built-in DeepSeek key":
        load_local_env()
        system_message, user_message = build_llm_messages(company_name, metrics, risk_flags, **shared_kwargs)
        try:
            return call_openai_compatible_chat(
                os.getenv("DEEPSEEK_API_KEY", ""),
                DEEPSEEK_BASE_URL,
                model or os.getenv("DEEPSEEK_MODEL", DEFAULT_DEEPSEEK_MODEL),
                system_message,
                user_message,
            ), None
        except Exception as exc:
            warning = (
                "Built-in DeepSeek generation failed, so the app generated a local professional analyst report instead. "
                f"API error: {exc}"
            )
            return generate_local_ai_fallback_report(company_name, metrics, risk_flags, str(exc)), warning

    system_message, user_message = build_llm_messages(company_name, metrics, risk_flags, **shared_kwargs)
    try:
        extra_headers = parse_json_object(extra_headers_json, "Extra headers JSON")
        extra_body = parse_json_object(extra_body_json, "Extra request body JSON")
        return call_openai_compatible_chat(
            api_key,
            base_url,
            model,
            system_message,
            user_message,
            extra_headers=extra_headers,
            extra_body=extra_body,
        ), None
    except Exception as exc:
        warning = (
            "The selected API call failed, so the app generated a local professional analyst report instead. "
            f"API error: {exc}"
        )
        return generate_local_ai_fallback_report(company_name, metrics, risk_flags, str(exc)), warning


def generate_configured_answer(
    company_name: str,
    metrics: pd.DataFrame,
    risk_flags: list[dict[str, Any]],
    question: str,
    api_mode: str,
    model: str,
    api_key: str = "",
    base_url: str = "",
    extra_instruction: str = "",
    extra_headers_json: str = "",
    extra_body_json: str = "",
    industry: str = "",
    analysis_style: str = "CFO diagnostic",
    output_language: str = "Chinese",
    scorecard: pd.DataFrame | None = None,
    diagnostics: pd.DataFrame | None = None,
) -> tuple[str, str | None]:
    if not question.strip():
        raise RuntimeError("Please enter a question for the AI analyst.")

    if api_mode == "Local professional analyst":
        return generate_local_answer(company_name, metrics, risk_flags, question), None

    shared_kwargs = {
        "extra_instruction": extra_instruction,
        "industry": industry,
        "analysis_style": analysis_style,
        "output_language": output_language,
        "scorecard": scorecard,
        "diagnostics": diagnostics,
    }

    if api_mode == "Built-in OpenAI key":
        return generate_ai_answer_with_fallback(company_name, metrics, risk_flags, question, model=model, **shared_kwargs)

    if api_mode == "Built-in DeepSeek key":
        load_local_env()
        system_message, user_message = build_qa_messages(company_name, metrics, risk_flags, question, **shared_kwargs)
        try:
            return call_openai_compatible_chat(
                os.getenv("DEEPSEEK_API_KEY", ""),
                DEEPSEEK_BASE_URL,
                model or os.getenv("DEEPSEEK_MODEL", DEFAULT_DEEPSEEK_MODEL),
                system_message,
                user_message,
                max_tokens=1400,
            ), None
        except Exception as exc:
            warning = (
                "Built-in DeepSeek Q&A failed, so the app generated a local evidence-based answer instead. "
                f"API error: {exc}"
            )
            return generate_local_answer(company_name, metrics, risk_flags, question), warning

    system_message, user_message = build_qa_messages(company_name, metrics, risk_flags, question, **shared_kwargs)
    try:
        extra_headers = parse_json_object(extra_headers_json, "Extra headers JSON")
        extra_body = parse_json_object(extra_body_json, "Extra request body JSON")
        return call_openai_compatible_chat(
            api_key,
            base_url,
            model,
            system_message,
            user_message,
            extra_headers=extra_headers,
            extra_body=extra_body,
            max_tokens=1400,
        ), None
    except Exception as exc:
        warning = (
            "The selected API Q&A call failed, so the app generated a local evidence-based answer instead. "
            f"API error: {exc}"
        )
        return generate_local_answer(company_name, metrics, risk_flags, question), warning
