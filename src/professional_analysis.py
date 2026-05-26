from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd


@dataclass
class ScoreItem:
    category: str
    score: int
    assessment: str
    evidence: str


def _pct(value: Any) -> str:
    if pd.isna(value):
        return "N/A"
    return f"{float(value):.1%}"


def _ratio(value: Any) -> str:
    if pd.isna(value):
        return "N/A"
    return f"{float(value):.2f}x"


def _amount(value: Any) -> str:
    if pd.isna(value):
        return "N/A"
    return f"{float(value):,.0f}"


def _safe_float(value: Any, default: float = 0.0) -> float:
    if value is None or pd.isna(value):
        return default
    return float(value)


def _score_from_threshold(value: float | None, thresholds: list[tuple[float, int]], default: int = 50) -> int:
    if value is None or pd.isna(value):
        return default
    for threshold, score in thresholds:
        if value >= threshold:
            return score
    return 25


def build_professional_scorecard(metrics: pd.DataFrame, risk_flags: list[dict[str, Any]]) -> pd.DataFrame:
    latest = metrics.sort_values("year").iloc[-1]

    profitability = int(
        (
            _score_from_threshold(latest.get("net_margin"), [(0.15, 90), (0.10, 78), (0.05, 62), (0.00, 45)])
            + _score_from_threshold(latest.get("return_on_equity"), [(0.20, 90), (0.15, 78), (0.08, 62), (0.00, 45)])
        )
        / 2
    )
    liquidity = int(
        (
            _score_from_threshold(latest.get("current_ratio"), [(2.0, 90), (1.5, 78), (1.0, 55), (0.8, 35)])
            + _score_from_threshold(latest.get("quick_ratio"), [(1.3, 90), (1.0, 75), (0.7, 55), (0.5, 35)])
        )
        / 2
    )
    solvency = 100 - int(min(max(_safe_float(latest.get("debt_to_assets"), 0), 0), 1.2) * 75)
    growth = int(
        (
            _score_from_threshold(latest.get("revenue_growth"), [(0.15, 90), (0.08, 78), (0.00, 60), (-0.05, 42)])
            + _score_from_threshold(latest.get("net_income_growth"), [(0.15, 90), (0.08, 78), (0.00, 60), (-0.05, 42)])
        )
        / 2
    )
    cash_quality = _score_from_threshold(latest.get("ocf_to_net_income"), [(1.2, 90), (1.0, 78), (0.8, 62), (0.0, 35)])
    if latest.get("operating_cash_flow", 0) < 0:
        cash_quality = min(cash_quality, 35)

    high_risks = sum(1 for flag in risk_flags if flag.get("severity") == "High")
    medium_risks = sum(1 for flag in risk_flags if flag.get("severity") == "Medium")
    risk_penalty = high_risks * 10 + medium_risks * 4

    rows = [
        ScoreItem(
            "Profitability",
            profitability,
            "Strong" if profitability >= 75 else "Watch" if profitability >= 55 else "Weak",
            f"Net margin {_pct(latest.get('net_margin'))}; ROE {_pct(latest.get('return_on_equity'))}.",
        ),
        ScoreItem(
            "Liquidity",
            liquidity,
            "Comfortable" if liquidity >= 75 else "Tight" if liquidity >= 55 else "Stressed",
            f"Current ratio {_ratio(latest.get('current_ratio'))}; quick ratio {_ratio(latest.get('quick_ratio'))}.",
        ),
        ScoreItem(
            "Solvency",
            max(0, solvency),
            "Conservative" if solvency >= 75 else "Leveraged" if solvency >= 55 else "High leverage",
            f"Debt-to-assets {_pct(latest.get('debt_to_assets'))}; debt-to-equity {_ratio(latest.get('debt_to_equity'))}.",
        ),
        ScoreItem(
            "Growth",
            growth,
            "Expanding" if growth >= 75 else "Stable" if growth >= 55 else "Pressure",
            f"Revenue growth {_pct(latest.get('revenue_growth'))}; net income growth {_pct(latest.get('net_income_growth'))}.",
        ),
        ScoreItem(
            "Cash Quality",
            cash_quality,
            "High quality" if cash_quality >= 75 else "Mixed" if cash_quality >= 55 else "Weak conversion",
            f"OCF/net income {_pct(latest.get('ocf_to_net_income'))}; FCF {_amount(latest.get('free_cash_flow'))}.",
        ),
    ]

    score_df = pd.DataFrame([item.__dict__ for item in rows])
    score_df["weighted_score"] = score_df["score"]
    overall = int(max(0, min(100, score_df["weighted_score"].mean() - risk_penalty)))
    score_df.loc[len(score_df)] = {
        "category": "Overall",
        "score": overall,
        "assessment": "Healthy" if overall >= 75 else "Needs review" if overall >= 55 else "High attention",
        "evidence": f"Risk penalty: {risk_penalty} points from {high_risks} high and {medium_risks} medium flags.",
        "weighted_score": overall,
    }
    return score_df.drop(columns=["weighted_score"])


def build_key_insights(metrics: pd.DataFrame, risk_flags: list[dict[str, Any]]) -> list[str]:
    ordered = metrics.sort_values("year").reset_index(drop=True)
    latest = ordered.iloc[-1]
    insights: list[str] = []

    insights.append(
        f"Latest-year revenue is {_amount(latest.get('revenue'))}, with year-over-year growth of {_pct(latest.get('revenue_growth'))}."
    )
    insights.append(
        f"Profitability is represented by net margin {_pct(latest.get('net_margin'))}, ROA {_pct(latest.get('return_on_assets'))}, and ROE {_pct(latest.get('return_on_equity'))}."
    )
    insights.append(
        f"Cash-flow quality: operating cash flow is {_amount(latest.get('operating_cash_flow'))}, FCF is {_amount(latest.get('free_cash_flow'))}, and OCF/net income is {_pct(latest.get('ocf_to_net_income'))}."
    )
    insights.append(
        f"Capital structure: debt-to-assets is {_pct(latest.get('debt_to_assets'))}, while current ratio is {_ratio(latest.get('current_ratio'))}."
    )

    if "cash_conversion_cycle" in ordered.columns and pd.notna(latest.get("cash_conversion_cycle")):
        insights.append(
            f"Working-capital efficiency: cash conversion cycle is approximately {float(latest.get('cash_conversion_cycle')):.1f} days."
        )

    high_flags = [flag for flag in risk_flags if flag.get("severity") == "High"]
    if high_flags:
        insights.append(f"High-priority review area: {high_flags[0]['category']} - {high_flags[0]['evidence']}")
    else:
        insights.append("No high-severity rule was triggered, but peer comparison and footnote review are still required.")

    return insights


def build_common_size_table(financials: pd.DataFrame) -> pd.DataFrame:
    columns = ["year", "revenue", "cost_of_revenue", "gross_profit", "operating_income", "net_income"]
    available = [column for column in columns if column in financials.columns]
    table = financials[available].copy()
    for column in available:
        if column != "year":
            table[f"{column}_pct_revenue"] = table[column] / table["revenue"]
    return table


def build_diagnostic_findings(metrics: pd.DataFrame, risk_flags: list[dict[str, Any]]) -> pd.DataFrame:
    ordered = metrics.sort_values("year").reset_index(drop=True)
    latest = ordered.iloc[-1]
    previous = ordered.iloc[-2] if len(ordered) >= 2 else None
    findings: list[dict[str, str]] = []

    def add(area: str, finding: str, evidence: str, analyst_action: str) -> None:
        findings.append(
            {
                "area": area,
                "finding": finding,
                "evidence": evidence,
                "analyst_action": analyst_action,
            }
        )

    add(
        "Profitability",
        "Margin and return profile",
        f"Net margin {_pct(latest.get('net_margin'))}, ROA {_pct(latest.get('return_on_assets'))}, ROE {_pct(latest.get('return_on_equity'))}.",
        "Separate gross margin, operating expenses, finance costs, and one-off items before judging profit quality.",
    )

    if previous is not None:
        add(
            "Growth Quality",
            "Revenue and earnings growth alignment",
            f"Revenue growth {_pct(latest.get('revenue_growth'))}; net income growth {_pct(latest.get('net_income_growth'))}.",
            "If earnings grow faster than revenue, check margin expansion sources; if slower, check cost pressure.",
        )

    add(
        "Cash Quality",
        "Accounting profit to cash conversion",
        f"OCF/net income {_pct(latest.get('ocf_to_net_income'))}; FCF {_amount(latest.get('free_cash_flow'))}; accrual ratio {_pct(latest.get('accrual_ratio'))}.",
        "Review receivables, inventory, payables, capex, and revenue recognition when cash conversion is weak.",
    )

    add(
        "Liquidity",
        "Short-term financial flexibility",
        f"Current ratio {_ratio(latest.get('current_ratio'))}; quick ratio {_ratio(latest.get('quick_ratio'))}; working capital {_amount(latest.get('working_capital'))}.",
        "Stress-test whether current assets are liquid enough to cover current liabilities.",
    )

    add(
        "Solvency",
        "Leverage and debt service capacity",
        f"Debt-to-assets {_pct(latest.get('debt_to_assets'))}; debt-to-equity {_ratio(latest.get('debt_to_equity'))}; interest coverage {_ratio(latest.get('interest_coverage'))}.",
        "Review debt maturity, interest rate exposure, covenants, and refinancing assumptions.",
    )

    if "cash_conversion_cycle" in latest.index and pd.notna(latest.get("cash_conversion_cycle")):
        add(
            "Working Capital",
            "Cash conversion cycle",
            f"DSO {_amount(latest.get('days_sales_outstanding'))} days; DIO {_amount(latest.get('days_inventory_outstanding'))} days; DPO {_amount(latest.get('days_payable_outstanding'))} days; CCC {_amount(latest.get('cash_conversion_cycle'))} days.",
            "Longer cash cycles require receivable aging, inventory obsolescence, and supplier-term review.",
        )

    add(
        "DuPont",
        "ROE driver decomposition",
        f"ROE {_pct(latest.get('return_on_equity'))}; net margin {_pct(latest.get('net_margin'))}; asset turnover {_ratio(latest.get('asset_turnover'))}; equity multiplier {_ratio(latest.get('equity_multiplier'))}.",
        "Identify whether ROE is driven by operating quality, asset efficiency, or leverage.",
    )

    high_flags = [flag for flag in risk_flags if flag.get("severity") == "High"]
    medium_flags = [flag for flag in risk_flags if flag.get("severity") == "Medium"]
    add(
        "Risk Governance",
        "Rule-triggered review workload",
        f"{len(high_flags)} high-severity and {len(medium_flags)} medium-severity risk flags were generated.",
        "Prioritize high-severity flags, then review medium flags against industry norms and footnotes.",
    )

    return pd.DataFrame(findings)


def build_evidence_table(metrics: pd.DataFrame) -> pd.DataFrame:
    latest = metrics.sort_values("year").iloc[-1]
    rows = [
        ("Revenue", "revenue", "amount"),
        ("Revenue growth", "revenue_growth", "pct"),
        ("Net margin", "net_margin", "pct"),
        ("ROE", "return_on_equity", "pct"),
        ("Current ratio", "current_ratio", "ratio"),
        ("Quick ratio", "quick_ratio", "ratio"),
        ("Debt-to-assets", "debt_to_assets", "pct"),
        ("OCF / net income", "ocf_to_net_income", "pct"),
        ("Free cash flow", "free_cash_flow", "amount"),
        ("Cash conversion cycle", "cash_conversion_cycle", "days"),
    ]
    evidence = []
    for label, column, kind in rows:
        if column not in metrics.columns:
            continue
        value = latest.get(column)
        if kind == "pct":
            formatted = _pct(value)
        elif kind == "ratio":
            formatted = _ratio(value)
        elif kind == "days":
            formatted = f"{_amount(value)} days"
        else:
            formatted = _amount(value)
        evidence.append(
            {
                "metric": label,
                "year": int(latest["year"]),
                "value": formatted,
                "why_it_matters": {
                    "Revenue": "Business scale and top-line trend base.",
                    "Revenue growth": "Core growth momentum.",
                    "Net margin": "Profit retained from each unit of revenue.",
                    "ROE": "Return generated for shareholders.",
                    "Current ratio": "Near-term liquidity cushion.",
                    "Quick ratio": "Liquidity excluding inventory reliance.",
                    "Debt-to-assets": "Balance-sheet leverage.",
                    "OCF / net income": "Cash conversion quality of accounting profit.",
                    "Free cash flow": "Cash left after capital investment.",
                    "Cash conversion cycle": "Working-capital cash lock-up period.",
                }.get(label, "Professional financial statement evidence."),
            }
        )
    return pd.DataFrame(evidence)
