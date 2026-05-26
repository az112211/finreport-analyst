from __future__ import annotations

from io import BytesIO
from pathlib import Path
import sys

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data_loader import load_financial_data
from src.professional_analysis import build_diagnostic_findings, build_professional_scorecard
from src.ratio_engine import calculate_metrics
from src.report_generator import generate_configured_answer, generate_configured_report, generate_rule_based_report
from src.risk_detector import detect_risks
from src.template_exports import build_sample_downloads


def main() -> None:
    financials = load_financial_data(ROOT / "data" / "sample_standard_financials.csv")
    metrics = calculate_metrics(financials)
    risks = detect_risks(metrics)
    scorecard = build_professional_scorecard(metrics, risks)
    diagnostics = build_diagnostic_findings(metrics, risks)
    report = generate_rule_based_report("Demo Manufacturing Co.", metrics, risks)
    local_report, warning = generate_configured_report(
        "Demo Manufacturing Co.",
        metrics,
        risks,
        "Local professional analyst",
        "local-professional-analyst",
    )
    custom_fallback_report, custom_warning = generate_configured_report(
        "Demo Manufacturing Co.",
        metrics,
        risks,
        "Custom OpenAI-compatible API",
        "deepseek-chat",
        api_key="",
        base_url="https://api.deepseek.com/v1",
        extra_headers_json='{"X-Test": "FinReport"}',
        extra_body_json='{"top_p": 0.9}',
        scorecard=scorecard,
        diagnostics=diagnostics,
    )
    local_answer, answer_warning = generate_configured_answer(
        "Demo Manufacturing Co.",
        metrics,
        risks,
        "How is the company's cash-flow quality?",
        "Local professional analyst",
        "local-professional-analyst",
        scorecard=scorecard,
        diagnostics=diagnostics,
    )
    csv_template, excel_template = build_sample_downloads(ROOT / "data" / "sample_standard_financials.csv")
    excel_sheet = load_workbook(BytesIO(excel_template), read_only=True, data_only=True)["Financial Statements"]

    assert len(financials) == 5
    assert "current_ratio" in metrics.columns
    assert "debt_to_assets" in metrics.columns
    assert "cash_conversion_cycle" in metrics.columns
    assert risks
    assert not scorecard.empty
    assert not diagnostics.empty
    assert "Financial Statement Analysis Report" in report
    assert len(local_report) > 500
    assert warning is None
    assert len(custom_fallback_report) > 500
    assert custom_warning and "API key" in custom_warning
    assert len(local_answer) > 300
    assert answer_warning is None
    assert csv_template.startswith(b"\xef\xbb\xbf")
    assert "营业收入" in csv_template.decode("utf-8-sig")
    assert excel_sheet["B2"].value == "营业收入"
    print("Smoke test passed: standard statements, professional metrics, risks, and report generation all work.")


if __name__ == "__main__":
    main()
