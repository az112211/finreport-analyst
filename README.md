# FinReport Analyst

FinReport Analyst 是一个 Python 课程项目，用于上传标准财务报表、计算专业财务指标、生成图表和风险预警，并通过内置 DeepSeek API 生成 AI 财报分析。

## 最新设计

- 默认首页改为简洁的分析入口，只展示公司、数据源、核心指标和 AI 快速摘要入口。
- 上传文件、API 设置、模型设置和高级指令放在左侧折叠式 Control Center 中。
- 功能不再全部挤在一个页面里，而是通过工作区切换访问：
  - `Overview`
  - `AI Analyst`
  - `Financial Dashboard`
  - `Risk & Evidence`
  - `Reports`
  - `API & Template`
- 已内置服务器端 DeepSeek API，默认模型为 `deepseek-chat`。
- API key 在本地保存在 `.env.local`、云端保存在 Streamlit Secrets，不会写入 `app.py`，也不会在网页上显示。

## 核心功能

- CSV / Excel 财务报表上传
- 标准长表格式支持：`statement, item, year, value`
- 中文和英文财报科目自动映射
- 财务指标计算：盈利能力、成长性、流动性、偿债能力、现金流质量、营运资本、杜邦分析
- 专业评分卡、Evidence Trail、Diagnostic Findings
- Plotly 图表展示
- 风险规则识别和人工复核建议
- 内置 DeepSeek AI memo 生成
- AI 财报问答
- 保留访问者自带 API key 模式，支持 OpenAI、DeepSeek、OpenRouter、DashScope 和 Custom OpenAI-compatible API

## 项目结构

```text
app.py                              Streamlit 网站入口
data/sample_standard_financials.csv 标准财报模板
docs/ai_financial_analysis_research.md 竞品与专业方法调研
scripts/start_finreport.ps1         一键启动本地服务和公网 tunnel
start_finreport.bat                 双击启动脚本
scripts/smoke_test.py               基础测试
src/data_loader.py                  财报读取与标准化
src/ratio_engine.py                 财务指标计算
src/professional_analysis.py        评分卡、证据表、诊断结论
src/risk_detector.py                风险规则
src/charts.py                       图表
src/report_generator.py             本地报告、DeepSeek 报告、AI 问答
```

## 运行方式

推荐直接双击：

```text
start_finreport.bat
```

或在 PowerShell 中运行：

```powershell
cd "C:\Users\yx211\Desktop\python课程project"
powershell -ExecutionPolicy Bypass -NoProfile -File scripts\start_finreport.ps1
```

脚本会启动：

- Streamlit 本地网站：`http://localhost:8501`
- Cloudflare 临时公网地址

最新地址会写入：

```text
outputs/latest_urls.txt
```

访问密码存放在不会上传到 GitHub 的 `.streamlit/secrets.toml` 中：

```toml
APP_PASSWORD = "<choose-a-password>"
```

## 手动运行

```powershell
cd "C:\Users\yx211\Desktop\python课程project"
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

## 测试

```powershell
python scripts\smoke_test.py
```

正常输出：

```text
Smoke test passed: standard statements, professional metrics, risks, and report generation all work.
```

## DeepSeek API 配置

本地运行时，内置 DeepSeek key 存放在 `.env.local`：

```text
DEEPSEEK_API_KEY=<hidden>
DEEPSEEK_MODEL=deepseek-chat
```

不要把 `.env.local` 上传到 GitHub。项目中的 `.gitignore` 已经排除了 `.env.local`。

## 固定公网部署：Streamlit Community Cloud

建议通过 Streamlit Community Cloud 部署本项目，从而获得固定的 `*.streamlit.app` 地址，并在电脑关机后继续访问网站。

部署时连接 GitHub 仓库并选择：

```text
Main file path: app.py
App URL: finreport-analyst
```

在 Streamlit Cloud 的 `Secrets` 配置中填写新的密钥，不要将真实 API key 上传到 GitHub：

```toml
APP_PASSWORD = "<choose-a-password>"
DEEPSEEK_API_KEY = "<new-deepseek-api-key>"
DEEPSEEK_MODEL = "deepseek-chat"
```

请先撤销曾经公开粘贴过的 DeepSeek API key，再为部署创建新的 key。Streamlit 的根级 secrets 会作为环境变量提供给应用，因此内置 DeepSeek 分析功能可直接使用该配置。

## 上传格式

推荐标准长表：

```text
statement,item,year,value
income_statement,营业收入,2025,183400
income_statement,净利润,2025,16800
balance_sheet,资产总计,2025,315000
balance_sheet,负债合计,2025,184000
cash_flow,经营活动产生的现金流量净额,2025,9800
```

最低需要能映射出：

```text
year
revenue
net_income
total_assets
total_liabilities
current_assets
current_liabilities
operating_cash_flow
```

### 在 Excel 中查看中文 CSV

网站提供的 `sample_standard_financials.csv` 现在使用带 UTF-8 标识的编码，重新下载后直接用新版 Excel 打开即可正常显示中文。也可以直接下载 `.xlsx` 模板，这是在 Excel 中打开中文财报数据最稳定的格式。

若你已经下载了旧的 CSV 且尚未覆盖保存，请不要直接双击打开它，而是在 Excel 中选择：

```text
数据 -> 从文本/CSV -> 选择文件 -> 文件原始格式/编码选择 UTF-8 (65001) -> 加载
```

如果已在乱码状态下另存为并覆盖了文件，请从网页重新下载模板。

## AI 设计思路

AI 不直接读取杂乱 Excel，而是读取 Python 生成的结构化 payload：

- 最近 5 年核心财务指标
- 最新年度 Evidence Trail
- Professional Scorecard
- Diagnostic Findings
- Risk Flags
- 分析风格和输出语言

这样可以让 AI 更像“专业财报分析助手”，而不是简单聊天机器人。

## 免责声明

本项目仅用于课程展示和财务分析辅助，不构成投资建议、审计意见、会计意见、法律意见或税务意见。
