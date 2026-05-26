from __future__ import annotations

import numpy as np
import pandas as pd


def _safe_divide(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    denominator = denominator.replace({0: np.nan})
    return numerator / denominator


def _average_balance(series: pd.Series) -> pd.Series:
    previous = series.shift(1)
    return ((series + previous) / 2).fillna(series)


def calculate_metrics(financials: pd.DataFrame) -> pd.DataFrame:
    """Calculate financial ratios and trend metrics from clean statement data."""

    df = financials.copy().sort_values("year").reset_index(drop=True)
    metrics = df.copy()

    average_assets = _average_balance(metrics["total_assets"])
    average_equity = _average_balance(metrics["shareholders_equity"])

    metrics["gross_margin"] = _safe_divide(metrics["gross_profit"], metrics["revenue"])
    metrics["operating_margin"] = _safe_divide(metrics["operating_income"], metrics["revenue"])
    metrics["net_margin"] = _safe_divide(metrics["net_income"], metrics["revenue"])
    metrics["return_on_assets"] = _safe_divide(metrics["net_income"], average_assets)
    metrics["return_on_equity"] = _safe_divide(metrics["net_income"], average_equity)
    metrics["asset_turnover"] = _safe_divide(metrics["revenue"], average_assets)
    metrics["equity_multiplier"] = _safe_divide(average_assets, average_equity)
    metrics["dupont_roe"] = metrics["net_margin"] * metrics["asset_turnover"] * metrics["equity_multiplier"]

    metrics["debt_to_assets"] = _safe_divide(metrics["total_liabilities"], metrics["total_assets"])
    metrics["debt_to_equity"] = _safe_divide(metrics["total_liabilities"], metrics["shareholders_equity"])
    metrics["equity_ratio"] = _safe_divide(metrics["shareholders_equity"], metrics["total_assets"])
    metrics["debt_to_ebit"] = _safe_divide(metrics["total_debt"], metrics["operating_income"])
    metrics["interest_coverage"] = _safe_divide(metrics["operating_income"], metrics["interest_expense"].abs())

    metrics["current_ratio"] = _safe_divide(metrics["current_assets"], metrics["current_liabilities"])
    metrics["quick_ratio"] = _safe_divide(
        metrics["current_assets"] - metrics["inventory"], metrics["current_liabilities"]
    )
    metrics["cash_ratio"] = _safe_divide(metrics["cash_and_equivalents"], metrics["current_liabilities"])
    metrics["working_capital"] = metrics["current_assets"] - metrics["current_liabilities"]
    metrics["working_capital_to_revenue"] = _safe_divide(metrics["working_capital"], metrics["revenue"])

    metrics["ocf_margin"] = _safe_divide(metrics["operating_cash_flow"], metrics["revenue"])
    metrics["ocf_to_net_income"] = _safe_divide(metrics["operating_cash_flow"], metrics["net_income"])
    metrics["free_cash_flow"] = metrics["operating_cash_flow"] + metrics["capital_expenditure"]
    metrics["fcf_margin"] = _safe_divide(metrics["free_cash_flow"], metrics["revenue"])
    metrics["capex_to_revenue"] = _safe_divide(metrics["capital_expenditure"].abs(), metrics["revenue"])
    metrics["accrual_ratio"] = _safe_divide(metrics["net_income"] - metrics["operating_cash_flow"], average_assets)

    if "accounts_receivable" in metrics.columns:
        metrics["receivables_turnover"] = _safe_divide(metrics["revenue"], _average_balance(metrics["accounts_receivable"]))
        metrics["days_sales_outstanding"] = _safe_divide(pd.Series(365, index=metrics.index), metrics["receivables_turnover"])
    if {"inventory", "cost_of_revenue"} <= set(metrics.columns):
        metrics["inventory_turnover"] = _safe_divide(metrics["cost_of_revenue"], _average_balance(metrics["inventory"]))
        metrics["days_inventory_outstanding"] = _safe_divide(pd.Series(365, index=metrics.index), metrics["inventory_turnover"])
    if {"accounts_payable", "cost_of_revenue"} <= set(metrics.columns):
        metrics["payables_turnover"] = _safe_divide(metrics["cost_of_revenue"], _average_balance(metrics["accounts_payable"]))
        metrics["days_payable_outstanding"] = _safe_divide(pd.Series(365, index=metrics.index), metrics["payables_turnover"])
    if {"days_sales_outstanding", "days_inventory_outstanding", "days_payable_outstanding"} <= set(metrics.columns):
        metrics["cash_conversion_cycle"] = (
            metrics["days_sales_outstanding"] + metrics["days_inventory_outstanding"] - metrics["days_payable_outstanding"]
        )

    for column in [
        "revenue",
        "gross_profit",
        "operating_income",
        "net_income",
        "total_assets",
        "total_liabilities",
        "shareholders_equity",
        "operating_cash_flow",
        "free_cash_flow",
    ]:
        metrics[f"{column}_growth"] = metrics[column].pct_change()

    return metrics.replace([np.inf, -np.inf], np.nan)


def latest_row(metrics: pd.DataFrame) -> pd.Series:
    if metrics.empty:
        raise ValueError("Metrics table is empty.")
    return metrics.sort_values("year").iloc[-1]
