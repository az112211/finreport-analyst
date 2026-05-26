from __future__ import annotations

from pathlib import Path
from typing import BinaryIO

import pandas as pd


REQUIRED_COLUMNS = {
    "year",
    "revenue",
    "net_income",
    "total_assets",
    "total_liabilities",
    "current_assets",
    "current_liabilities",
    "operating_cash_flow",
}

NUMERIC_COLUMNS = {
    "revenue",
    "cost_of_revenue",
    "gross_profit",
    "selling_expense",
    "administrative_expense",
    "research_expense",
    "finance_expense",
    "operating_income",
    "interest_expense",
    "income_tax_expense",
    "net_income",
    "total_assets",
    "total_liabilities",
    "shareholders_equity",
    "current_assets",
    "current_liabilities",
    "inventory",
    "accounts_receivable",
    "accounts_payable",
    "cash_and_equivalents",
    "short_term_debt",
    "long_term_debt",
    "total_debt",
    "operating_cash_flow",
    "investing_cash_flow",
    "financing_cash_flow",
    "capital_expenditure",
}

COLUMN_ALIASES = {
    "date": "year",
    "fiscal_year": "year",
    "fiscal year": "year",
    "年份": "year",
    "年度": "year",
    "报告期": "year",
    "statement": "statement",
    "sheet": "statement",
    "报表": "statement",
    "报表类型": "statement",
    "item": "item",
    "line_item": "item",
    "line item": "item",
    "account": "item",
    "account_name": "item",
    "科目": "item",
    "项目": "item",
    "value": "value",
    "amount": "value",
    "金额": "value",
    "数值": "value",
    "sales": "revenue",
    "total_revenue": "revenue",
    "营业收入": "revenue",
    "收入": "revenue",
    "cogs": "cost_of_revenue",
    "cost_of_goods_sold": "cost_of_revenue",
    "营业成本": "cost_of_revenue",
    "gross_profit_loss": "gross_profit",
    "毛利": "gross_profit",
    "销售费用": "selling_expense",
    "管理费用": "administrative_expense",
    "研发费用": "research_expense",
    "财务费用": "finance_expense",
    "operating_profit": "operating_income",
    "ebit": "operating_income",
    "营业利润": "operating_income",
    "interest": "interest_expense",
    "利息费用": "interest_expense",
    "所得税费用": "income_tax_expense",
    "profit": "net_income",
    "net_profit": "net_income",
    "net_income_loss": "net_income",
    "净利润": "net_income",
    "归母净利润": "net_income",
    "assets": "total_assets",
    "资产总计": "total_assets",
    "总资产": "total_assets",
    "liabilities": "total_liabilities",
    "负债合计": "total_liabilities",
    "总负债": "total_liabilities",
    "equity": "shareholders_equity",
    "stockholders_equity": "shareholders_equity",
    "所有者权益合计": "shareholders_equity",
    "股东权益合计": "shareholders_equity",
    "current_asset": "current_assets",
    "流动资产合计": "current_assets",
    "current_liability": "current_liabilities",
    "流动负债合计": "current_liabilities",
    "inventories": "inventory",
    "存货": "inventory",
    "应收账款": "accounts_receivable",
    "应付账款": "accounts_payable",
    "cash": "cash_and_equivalents",
    "cash_and_cash_equivalents": "cash_and_equivalents",
    "货币资金": "cash_and_equivalents",
    "现金及现金等价物": "cash_and_equivalents",
    "短期借款": "short_term_debt",
    "一年内到期的非流动负债": "short_term_debt",
    "长期借款": "long_term_debt",
    "长期债务": "long_term_debt",
    "total_borrowings": "total_debt",
    "有息负债": "total_debt",
    "cfo": "operating_cash_flow",
    "cash_flow_from_operations": "operating_cash_flow",
    "operating_cashflow": "operating_cash_flow",
    "经营活动产生的现金流量净额": "operating_cash_flow",
    "经营现金流量净额": "operating_cash_flow",
    "投资活动产生的现金流量净额": "investing_cash_flow",
    "筹资活动产生的现金流量净额": "financing_cash_flow",
    "capex": "capital_expenditure",
    "购建固定资产无形资产和其他长期资产支付的现金": "capital_expenditure",
    "资本开支": "capital_expenditure",
}

ITEM_ALIASES = {key: value for key, value in COLUMN_ALIASES.items() if value in NUMERIC_COLUMNS}


class DataValidationError(ValueError):
    """Raised when a financial dataset is missing columns or usable values."""


def _canonical_column_name(name: str) -> str:
    cleaned = (
        str(name)
        .strip()
        .lower()
        .replace("\n", " ")
        .replace("-", "_")
        .replace("/", "_")
        .replace(" ", "_")
    )
    while "__" in cleaned:
        cleaned = cleaned.replace("__", "_")
    return COLUMN_ALIASES.get(cleaned, cleaned)


def _clean_item_name(name: str) -> str:
    cleaned = (
        str(name)
        .strip()
        .lower()
        .replace("\n", "")
        .replace(" ", "")
        .replace("_", "")
        .replace("-", "")
        .replace("：", "")
        .replace(":", "")
        .replace("（", "(")
        .replace("）", ")")
    )
    for token in ["其中", "加：", "减：", "加:", "减:"]:
        cleaned = cleaned.replace(token, "")
    return cleaned


def canonical_item_name(name: str) -> str | None:
    raw = str(name).strip()
    if not raw or raw.lower() == "nan":
        return None
    direct = _canonical_column_name(raw)
    if direct in NUMERIC_COLUMNS:
        return direct

    cleaned = _clean_item_name(raw)
    compact_aliases = {_clean_item_name(key): value for key, value in ITEM_ALIASES.items()}
    if cleaned in compact_aliases:
        return compact_aliases[cleaned]

    for alias, canonical in compact_aliases.items():
        if alias and alias in cleaned:
            return canonical
    return None


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    normalized = df.copy()
    normalized.columns = [_canonical_column_name(col) for col in normalized.columns]
    return normalized


def _read_table(source: str | Path | BinaryIO, filename: str | None = None) -> pd.DataFrame:
    suffix = ""
    if filename:
        suffix = Path(filename).suffix.lower()
    elif isinstance(source, (str, Path)):
        suffix = Path(source).suffix.lower()

    if suffix in {".xlsx", ".xls"}:
        return _read_excel_financials(source)
    if suffix == ".csv" or not suffix:
        return pd.read_csv(source)
    raise DataValidationError(f"Unsupported file type: {suffix}. Please upload CSV or Excel.")


def _read_excel_financials(source: str | Path | BinaryIO) -> pd.DataFrame:
    excel = pd.ExcelFile(source)
    sheets = {name: pd.read_excel(excel, sheet_name=name) for name in excel.sheet_names}
    first_sheet = next(iter(sheets.values()))
    normalized_first = normalize_columns(first_sheet)

    if REQUIRED_COLUMNS <= set(normalized_first.columns) or {"year", "item", "value"} <= set(normalized_first.columns):
        return first_sheet

    standard_rows = []
    for sheet_name, sheet_df in sheets.items():
        normalized = normalize_columns(sheet_df)
        item_col = "item" if "item" in normalized.columns else normalized.columns[0]
        year_columns = [col for col in normalized.columns if _looks_like_year(col)]
        if not year_columns:
            continue
        melted = normalized[[item_col, *year_columns]].melt(
            id_vars=[item_col],
            var_name="year",
            value_name="value",
        )
        melted = melted.rename(columns={item_col: "item"})
        melted["statement"] = sheet_name
        standard_rows.append(melted)

    if not standard_rows:
        return first_sheet
    return pd.concat(standard_rows, ignore_index=True)


def _looks_like_year(value: object) -> bool:
    text = str(value).strip()
    if text.endswith(".0"):
        text = text[:-2]
    return text.isdigit() and 1990 <= int(text) <= 2100


def _normalize_standard_long(df: pd.DataFrame) -> pd.DataFrame:
    normalized = normalize_columns(df)
    if not {"year", "item", "value"} <= set(normalized.columns):
        return normalized

    long_df = normalized[["year", "item", "value"]].copy()
    long_df["year"] = pd.to_numeric(long_df["year"], errors="coerce")
    long_df["canonical_item"] = long_df["item"].map(canonical_item_name)
    long_df["value"] = pd.to_numeric(long_df["value"], errors="coerce")
    long_df = long_df.dropna(subset=["year", "canonical_item", "value"])

    if long_df.empty:
        raise DataValidationError("No recognizable financial statement line items were found.")

    wide = (
        long_df.pivot_table(index="year", columns="canonical_item", values="value", aggfunc="first")
        .reset_index()
        .rename_axis(None, axis=1)
    )
    return wide


def load_financial_data(source: str | Path | BinaryIO, filename: str | None = None) -> pd.DataFrame:
    """Load CSV/Excel data in either metric-wide or standard statement format."""

    raw = _read_table(source, filename)
    normalized = _normalize_standard_long(raw)
    return validate_financial_data(normalized)


def validate_financial_data(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        raise DataValidationError("The uploaded file is empty.")

    cleaned = normalize_columns(df)

    if "year" not in cleaned.columns:
        raise DataValidationError("Missing required column: year.")

    cleaned["year"] = pd.to_numeric(cleaned["year"], errors="coerce")
    cleaned = cleaned.dropna(subset=["year"]).copy()
    cleaned["year"] = cleaned["year"].astype(int)

    for column in NUMERIC_COLUMNS & set(cleaned.columns):
        cleaned[column] = pd.to_numeric(cleaned[column], errors="coerce")

    if "gross_profit" not in cleaned.columns and {"revenue", "cost_of_revenue"} <= set(cleaned.columns):
        cleaned["gross_profit"] = cleaned["revenue"] - cleaned["cost_of_revenue"]

    if "operating_income" not in cleaned.columns and {"revenue", "cost_of_revenue"} <= set(cleaned.columns):
        expenses = [
            cleaned.get("selling_expense", 0),
            cleaned.get("administrative_expense", 0),
            cleaned.get("research_expense", 0),
            cleaned.get("finance_expense", 0),
        ]
        cleaned["operating_income"] = cleaned["revenue"] - cleaned["cost_of_revenue"] - sum(expenses)

    if "shareholders_equity" not in cleaned.columns and {"total_assets", "total_liabilities"} <= set(cleaned.columns):
        cleaned["shareholders_equity"] = cleaned["total_assets"] - cleaned["total_liabilities"]

    if "total_debt" not in cleaned.columns:
        short_debt = cleaned["short_term_debt"] if "short_term_debt" in cleaned.columns else 0
        long_debt = cleaned["long_term_debt"] if "long_term_debt" in cleaned.columns else 0
        cleaned["total_debt"] = short_debt + long_debt

    optional_defaults = {
        "inventory": 0.0,
        "accounts_receivable": pd.NA,
        "accounts_payable": pd.NA,
        "cash_and_equivalents": 0.0,
        "capital_expenditure": 0.0,
        "gross_profit": pd.NA,
        "operating_income": pd.NA,
        "interest_expense": pd.NA,
        "income_tax_expense": pd.NA,
        "investing_cash_flow": pd.NA,
        "financing_cash_flow": pd.NA,
        "total_debt": pd.NA,
    }
    for column, default in optional_defaults.items():
        if column not in cleaned.columns:
            cleaned[column] = default

    missing = sorted(REQUIRED_COLUMNS - set(cleaned.columns))
    missing_or_empty = [column for column in REQUIRED_COLUMNS if column in cleaned.columns and cleaned[column].isna().all()]
    if missing or missing_or_empty:
        expected = ", ".join(sorted(REQUIRED_COLUMNS))
        details = sorted(set(missing + missing_or_empty))
        raise DataValidationError(
            f"Missing or empty required financial fields: {', '.join(details)}. "
            f"Minimum required fields after mapping: {expected}."
        )

    cleaned = cleaned.sort_values("year").reset_index(drop=True)
    if cleaned.empty:
        raise DataValidationError("No valid fiscal-year rows were found.")

    return cleaned

