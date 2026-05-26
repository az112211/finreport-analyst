# Proposal: FinReport Analyst

## 1. Basic Information

**Project Title:** FinReport Analyst: An AI-Assisted Financial Statement Analysis and Report Generation System

**Group Members and Roles:** Replace with your actual team members.

- Project Manager: coordinates project schedule and final presentation
- Lead Developer: implements Python data processing, Streamlit UI, and report generation
- Domain Analyst: designs financial ratio logic and risk rules
- QA and Documentation: tests sample data and writes user guide

## 2. Background and Motivation

Finance and auditing teams frequently review financial statements to evaluate profitability, liquidity, solvency, cash-flow quality, and business risk. This work is repetitive and detail-heavy. Analysts often copy data from spreadsheets, calculate ratios manually, compare trends, and then write narrative reports.

Recent progress in large language models makes it possible to combine deterministic Python analysis with AI-assisted explanation. Python can calculate the numbers reliably, while an LLM can convert structured results into a readable report draft. This human-in-the-loop design is especially suitable for finance, where conclusions must be explainable and reviewed by professionals.

## 3. Problem Statement

Manual financial statement analysis is time-consuming and error-prone. A student analyst or junior finance professional may need to:

- clean financial statement data
- calculate multiple financial ratios
- identify liquidity, solvency, profitability, and cash-flow warning signs
- summarize results in a formal report

The process can lead to spreadsheet formula errors, inconsistent report structure, and missed risk signals.

## 4. Proposed Solution and Core Features

FinReport Analyst is a Python-based system that automates financial ratio calculation, risk detection, and report drafting.

**Feature A: Financial Data Processing**

The user uploads a CSV/Excel file or uses the provided sample file. The system validates required columns, cleans numeric fields, and prepares the data for analysis.

**Feature B: Ratio Calculation**

The system calculates profitability, liquidity, solvency, growth, and cash-flow quality metrics, including net margin, ROA, ROE, current ratio, quick ratio, debt-to-assets, debt-to-equity, revenue growth, and operating cash-flow conversion.

**Feature C: Explainable Risk Detection**

A rule engine flags financial risks such as low current ratio, high leverage, negative operating cash flow despite positive net income, declining revenue, and margin deterioration.

**Feature D: Report Generation**

The system generates a rule-based report offline. If an OpenAI API key is available, it can also generate an AI-assisted Chinese analysis report using only the calculated metrics and risk flags.

**Feature E: Streamlit Dashboard**

The user interacts with the system through a Streamlit web app that displays metric cards, charts, risk flags, cleaned data, calculated metrics, and downloadable Markdown reports.

## 5. Technical Architecture and Tech Stack

**Core Model:** OpenAI model configured through `OPENAI_MODEL`, defaulting to `gpt-5-mini`.

**Agent Framework:** Single-agent architecture. The LLM acts as a cautious financial analyst that receives structured JSON from Python.

**Tools/APIs:**

- `pandas` and `numpy` for data processing
- `plotly` for charts
- `streamlit` for UI
- OpenAI Responses API for optional AI report generation
- local rule engine for deterministic risk detection

**Frontend/UI:** Streamlit dashboard.

## 6. Workflow and Agent Logic

```mermaid
flowchart TD
    A[User uploads CSV or Excel] --> B[Data validation and cleaning]
    B --> C[Financial ratio calculation]
    C --> D[Rule-based risk detection]
    D --> E{Report mode}
    E --> F[Rule-based report]
    E --> G[OpenAI-assisted report]
    F --> H[Streamlit display and Markdown download]
    G --> H
```

The LLM is not allowed to calculate ratios independently. Python calculates all numerical metrics first. The LLM receives a JSON payload containing financial metrics and risk flags, then writes a structured explanation.

## 7. Implementation Plan and Team Division

**Phase 1: Data and Ratio Engine**

- Prepare sample financial statement data
- Build file loader and schema validation
- Implement ratio calculation functions

**Phase 2: Risk Detection and Report Logic**

- Define risk thresholds
- Generate rule-based report
- Add OpenAI-assisted report generation

**Phase 3: UI and Testing**

- Build Streamlit dashboard
- Add charts and data tables
- Test sample data and upload workflow
- Write operation guide

## 8. Expected Output and Evaluation

**Input:** A CSV/Excel file containing yearly financial statement data.

**Output:**

- financial ratio dashboard
- trend charts
- risk flags with severity and evidence
- downloadable financial analysis report

**Evaluation:**

- Ratio accuracy: compare system output with Excel formulas.
- Efficiency: compare time required for manual report writing vs. system generation.
- Explainability: each risk warning must show the supporting metric.
- Robustness: test missing columns, empty values, and several fiscal-year lengths.
- Human review: the final report includes a disclaimer and review checklist.

## 9. Ethical and Compliance Considerations

Financial AI systems must avoid hallucination and overconfidence. This project reduces hallucination risk by making Python responsible for calculations and restricting the LLM to the provided JSON data. The report includes a human-review checklist and a disclaimer that the output is not investment, audit, legal, or tax advice.

The system should not upload sensitive private financial data unless users have permission. In a real business environment, companies should apply access control, encryption, audit logs, and data-retention policies.
