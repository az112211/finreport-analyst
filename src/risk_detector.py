from __future__ import annotations

from dataclasses import asdict, dataclass

import pandas as pd


@dataclass
class RiskFlag:
    severity: str
    category: str
    year: int
    indicator: str
    evidence: str
    recommendation: str


def _pct(value: float | None) -> str:
    if pd.isna(value):
        return "N/A"
    return f"{value:.1%}"


def _num(value: float | None) -> str:
    if pd.isna(value):
        return "N/A"
    return f"{value:,.2f}"


def _add(flags: list[RiskFlag], severity: str, category: str, row: pd.Series, indicator: str, evidence: str, recommendation: str) -> None:
    flags.append(
        RiskFlag(
            severity=severity,
            category=category,
            year=int(row["year"]),
            indicator=indicator,
            evidence=evidence,
            recommendation=recommendation,
        )
    )


def detect_risks(metrics: pd.DataFrame) -> list[dict[str, str | int]]:
    """Detect explainable financial risk signals from calculated metrics."""

    if metrics.empty:
        return []

    flags: list[RiskFlag] = []
    ordered = metrics.sort_values("year").reset_index(drop=True)
    latest = ordered.iloc[-1]

    current_ratio = latest.get("current_ratio")
    if pd.notna(current_ratio) and current_ratio < 1.0:
        _add(flags, "High", "Liquidity", latest, "Current ratio", f"Current ratio is {_num(current_ratio)}, below 1.0.", "Review short-term debt pressure and working-capital needs.")
    elif pd.notna(current_ratio) and current_ratio < 1.5:
        _add(flags, "Medium", "Liquidity", latest, "Current ratio", f"Current ratio is {_num(current_ratio)}, below the 1.5 comfort threshold.", "Monitor receivables, inventory turnover, and short-term obligations.")

    quick_ratio = latest.get("quick_ratio")
    if pd.notna(quick_ratio) and quick_ratio < 1.0:
        _add(flags, "Medium", "Liquidity", latest, "Quick ratio", f"Quick ratio is {_num(quick_ratio)}, suggesting inventory-dependent liquidity.", "Check whether inventory can be converted into cash quickly.")

    debt_to_assets = latest.get("debt_to_assets")
    if pd.notna(debt_to_assets) and debt_to_assets >= 0.80:
        _add(flags, "High", "Solvency", latest, "Debt-to-assets", f"Debt-to-assets is {_pct(debt_to_assets)}.", "Assess refinancing risk, interest burden, and covenant pressure.")
    elif pd.notna(debt_to_assets) and debt_to_assets >= 0.65:
        _add(flags, "Medium", "Solvency", latest, "Debt-to-assets", f"Debt-to-assets is {_pct(debt_to_assets)}.", "Monitor leverage trend and compare with industry peers.")

    debt_to_equity = latest.get("debt_to_equity")
    if pd.notna(debt_to_equity) and debt_to_equity >= 2.0:
        _add(flags, "High", "Solvency", latest, "Debt-to-equity", f"Debt-to-equity is {_num(debt_to_equity)}x.", "Evaluate whether profitability depends heavily on leverage.")
    elif pd.notna(debt_to_equity) and debt_to_equity >= 1.2:
        _add(flags, "Medium", "Solvency", latest, "Debt-to-equity", f"Debt-to-equity is {_num(debt_to_equity)}x.", "Track borrowing growth and repayment capacity.")

    if latest.get("net_income", 0) > 0 and latest.get("operating_cash_flow", 0) < 0:
        _add(flags, "High", "Cash Flow Quality", latest, "Net income vs. operating cash flow", "Net income is positive while operating cash flow is negative.", "Investigate revenue recognition, receivable growth, and working-capital changes.")

    ocf_to_net_income = latest.get("ocf_to_net_income")
    if pd.notna(ocf_to_net_income) and latest.get("net_income", 0) > 0 and ocf_to_net_income < 0.8:
        _add(flags, "Medium", "Cash Flow Quality", latest, "OCF / net income", f"Operating cash flow covers only {_pct(ocf_to_net_income)} of net income.", "Check whether accounting earnings are translating into cash.")

    revenue_growth = latest.get("revenue_growth")
    if pd.notna(revenue_growth) and revenue_growth <= -0.15:
        _add(flags, "High", "Growth", latest, "Revenue growth", f"Revenue declined by {_pct(abs(revenue_growth))} year over year.", "Review demand, pricing, and customer concentration changes.")
    elif pd.notna(revenue_growth) and revenue_growth < 0:
        _add(flags, "Medium", "Growth", latest, "Revenue growth", f"Revenue growth is {_pct(revenue_growth)}.", "Identify whether the decline is temporary or structural.")

    net_margin = latest.get("net_margin")
    if pd.notna(net_margin) and net_margin < 0.05:
        _add(flags, "Medium", "Profitability", latest, "Net margin", f"Net margin is {_pct(net_margin)}.", "Review cost structure and pricing power.")

    if len(ordered) >= 2:
        previous = ordered.iloc[-2]
        margin_change = latest.get("net_margin") - previous.get("net_margin")
        if pd.notna(margin_change) and margin_change <= -0.03:
            _add(flags, "Medium", "Profitability", latest, "Net margin trend", f"Net margin fell by {_pct(abs(margin_change))} from the previous year.", "Analyze whether cost increases or non-operating items caused margin pressure.")

        liabilities_growth = latest.get("total_liabilities_growth")
        if pd.notna(liabilities_growth) and pd.notna(revenue_growth) and liabilities_growth > revenue_growth + 0.15:
            _add(flags, "Medium", "Balance Sheet", latest, "Liabilities growth", f"Liabilities grew {_pct(liabilities_growth)} while revenue grew {_pct(revenue_growth)}.", "Check whether debt-funded expansion is producing sufficient revenue growth.")

    if len(ordered) >= 3:
        last_three = ordered.tail(3)
        if last_three["net_margin"].is_monotonic_decreasing:
            _add(flags, "Medium", "Profitability", latest, "Three-year margin trend", "Net margin has declined for three consecutive years.", "Investigate sustained cost pressure or weakening competitive position.")

    if not flags:
        _add(flags, "Low", "Overall", latest, "No major rule trigger", "No high- or medium-severity rule was triggered by the latest financial data.", "Continue comparing ratios with industry peers and reviewing notes to financial statements.")

    severity_rank = {"High": 0, "Medium": 1, "Low": 2}
    flags.sort(key=lambda item: (severity_rank.get(item.severity, 9), item.category, item.indicator))
    return [asdict(flag) for flag in flags]

