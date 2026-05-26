# AI Financial Statement Analysis Research Notes

This note summarizes product and professional-analysis patterns used to upgrade FinReport Analyst.

## Product References

### Daloopa

Design lesson: financial AI must make numbers traceable. Daloopa emphasizes audit-ready financial data, source-linked datapoints, broad historical coverage, and API/MCP access for custom AI agents.

Project translation:
- Keep deterministic Python metrics as the source of truth.
- Send the AI an explicit evidence payload rather than raw, ambiguous spreadsheet content.
- Show an evidence trail inside the UI so users can verify which metrics support the AI memo.

Sources:
- https://www.daloopa.com/
- https://www.daloopa.com/products/api
- https://openai.com/business/apps/daloopa/

### Fiscal.ai

Design lesson: a finance AI product benefits from standardized endpoints and broad ratio coverage. Fiscal.ai exposes financial statement APIs and a ratio reference.

Project translation:
- Standardize uploaded statements into internal fields first.
- Expand ratios beyond simple display: DuPont, activity, liquidity, solvency, cash flow quality, and working capital.

Sources:
- https://docs.fiscal.ai/
- https://docs.fiscal.ai/docs/reference/ratios

### AlphaSense / research platforms

Design lesson: professional research tools organize AI around filings, transcripts, themes, and evidence-backed summaries rather than free-form chat alone.

Project translation:
- Create an AI Analyst Studio with memo generation and question-answering.
- Keep generated answers tied to uploaded statements and calculated evidence.

Source:
- https://www.alphasense.com/

### Open WebUI, LibreChat, TypingMind

Design lesson: successful AI frontends make provider configuration explicit. Common patterns include user-provided API keys, provider presets, OpenAI-compatible endpoints, custom base URLs, model names, optional headers, and test-connection controls.

Project translation:
- Add provider presets for OpenAI, DeepSeek, OpenRouter, DashScope, and a fully custom OpenAI-compatible endpoint.
- Add optional extra headers and request-body JSON.
- Store visitor API keys only in Streamlit session memory.
- Add a test connection button before generation.

Sources:
- https://docs.openwebui.com/getting-started/quick-start/starting-with-openai
- https://docs.openwebui.com/getting-started/quick-start/connect-a-provider/starting-with-openai-compatible
- https://www.librechat.ai/docs/quick_start/custom_endpoints
- https://docs.typingmind.com/

## Professional Analysis Framework

### CFA-style ratio framework

CFA Institute's financial analysis framework emphasizes processing data, interpreting metrics, communicating conclusions, and reviewing periodically. It groups analysis around activity, liquidity, solvency, profitability, DuPont, industry-specific ratios, and forecasting limitations.

Project translation:
- Add diagnostic findings across profitability, growth quality, cash quality, liquidity, solvency, working capital, DuPont, and risk governance.
- Make the AI report follow these sections.

Source:
- https://www.cfainstitute.org/insights/professional-learning/refresher-readings/2026/financial-analysis-techniques

### ACCA ratio categories

ACCA presents ratios under profitability, liquidity, activity/efficiency, and gearing. It also emphasizes interpreting relationships rather than listing numbers.

Project translation:
- Add evidence rows that explain why each metric matters.
- Use diagnostic action items, not just charts.

Source:
- https://www.accaglobal.com/gb/en/student/exam-support-resources/fundamentals-exams-study-resources/f2/technical-articles/ratio-analysis.html

### OpenAI API key safety

OpenAI recommends not exposing API keys in client-side browsers or mobile apps and routing requests through a backend. It also recommends environment variables for server-side keys.

Project translation:
- The built-in key remains server-side in `.env.local`.
- Visitor keys are typed into Streamlit, used only for the current session, and not written to disk.
- The UI explains this clearly.

Source:
- https://help.openai.com/en/articles/5112595-best-practices-for-api-key-safety

## Concrete Product Decisions for This Project

1. AI is not allowed to invent numbers. It receives a JSON payload containing standardized financial metrics, scorecard, risk flags, and diagnostic findings.
2. The AI workflow has two modes: full memo generation and question-answering over uploaded statements.
3. The website supports provider presets and custom OpenAI-compatible APIs.
4. The UI separates deterministic analysis from AI narrative generation.
5. The app falls back to local professional analysis when an API call fails, so classroom demos remain reliable.
6. The project keeps a visible evidence trail for the latest period.
