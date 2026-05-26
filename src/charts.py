from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots


def _safe_float(value: object, default: float = 0.0) -> float:
    if value is None or pd.isna(value):
        return default
    return float(value)


def make_financial_pulse_chart(metrics: pd.DataFrame, overall_score: int, review_flag_count: int) -> go.Figure:
    ordered = metrics.sort_values("year").reset_index(drop=True)
    latest = ordered.iloc[-1]

    cash_quality = _safe_float(latest.get("ocf_to_net_income")) * 100
    roe = _safe_float(latest.get("return_on_equity")) * 100
    current_ratio = _safe_float(latest.get("current_ratio"))
    debt_to_assets = _safe_float(latest.get("debt_to_assets"))

    pulse_rows = [
        {
            "label": "Health",
            "score": max(0, min(100, float(overall_score))),
            "value": f"{overall_score}/100",
            "color": "#12b76a" if overall_score >= 70 else "#f79009" if overall_score >= 45 else "#f04438",
        },
        {
            "label": "Cash quality",
            "score": max(0, min(100, cash_quality)),
            "value": f"{cash_quality:.1f}%",
            "color": "#12b76a" if cash_quality >= 100 else "#f79009" if cash_quality >= 70 else "#f04438",
        },
        {
            "label": "ROE",
            "score": max(0, min(100, roe / 25 * 100)),
            "value": f"{roe:.1f}%",
            "color": "#12b76a" if roe >= 15 else "#f79009" if roe >= 8 else "#f04438",
        },
        {
            "label": "Liquidity",
            "score": max(0, min(100, current_ratio / 2 * 100)),
            "value": f"{current_ratio:.2f}x",
            "color": "#12b76a" if current_ratio >= 1.5 else "#f79009" if current_ratio >= 1.0 else "#f04438",
        },
        {
            "label": "Leverage safety",
            "score": max(0, min(100, (1 - debt_to_assets) * 140)),
            "value": f"{debt_to_assets:.1%} D/A",
            "color": "#12b76a" if debt_to_assets <= 0.55 else "#f79009" if debt_to_assets <= 0.7 else "#f04438",
        },
    ]

    fig = make_subplots(
        rows=1,
        cols=2,
        column_widths=[0.52, 0.48],
        specs=[[{"type": "bar"}, {"type": "scatter"}]],
        horizontal_spacing=0.13,
        subplot_titles=("Signal strength", "Statement trend"),
    )

    labels = [row["label"] for row in pulse_rows][::-1]
    scores = [row["score"] for row in pulse_rows][::-1]
    colors = [row["color"] for row in pulse_rows][::-1]
    values = [row["value"] for row in pulse_rows][::-1]

    fig.add_trace(
        go.Bar(
            x=scores,
            y=labels,
            orientation="h",
            marker_color=colors,
            text=values,
            textposition="outside",
            hovertemplate="%{y}<br>Normalized score: %{x:.0f}<br>%{text}<extra></extra>",
            showlegend=False,
            cliponaxis=False,
        ),
        row=1,
        col=1,
    )

    trend_columns = [
        ("revenue", "Revenue", "#344054"),
        ("net_income", "Net income", "#1570ef"),
        ("operating_cash_flow", "OCF", "#12b76a"),
    ]
    for column, label, color in trend_columns:
        if column in ordered:
            first_valid = ordered[column].replace(0, pd.NA).dropna()
            if first_valid.empty:
                continue
            base = float(first_valid.iloc[0])
            indexed = ordered[column] / base * 100
            fig.add_trace(
                go.Scatter(
                    x=ordered["year"],
                    y=indexed,
                    mode="lines+markers",
                    name=label,
                    line=dict(color=color, width=2.4),
                    marker=dict(size=6),
                    hovertemplate=f"{label}<br>Year %{{x}}<br>Index: %{{y:.1f}}<extra></extra>",
                ),
                row=1,
                col=2,
            )

    fig.add_annotation(
        text=f"{review_flag_count} review flags",
        xref="paper",
        yref="paper",
        x=0,
        y=1.12,
        showarrow=False,
        font=dict(size=12, color="#667085"),
        align="left",
    )
    fig.update_xaxes(range=[0, 112], showgrid=False, zeroline=False, row=1, col=1)
    fig.update_xaxes(title_text="", showgrid=False, row=1, col=2)
    fig.update_yaxes(showgrid=False, row=1, col=1)
    fig.update_yaxes(title_text="", showgrid=True, gridcolor="#edf0f3", row=1, col=2)
    fig.update_layout(
        title="Financial Pulse",
        template="plotly_white",
        height=286,
        margin=dict(l=10, r=20, t=51, b=9),
        legend=dict(orientation="h", yanchor="bottom", y=-0.14, xanchor="center", x=0.74),
        font=dict(color="#344054"),
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
    )
    return fig


def make_mobile_financial_trend_chart(metrics: pd.DataFrame) -> go.Figure:
    ordered = metrics.sort_values("year").reset_index(drop=True)
    fig = go.Figure()
    for column, label, color in [
        ("revenue", "Revenue", "#344054"),
        ("net_income", "Net income", "#1570ef"),
        ("operating_cash_flow", "OCF", "#12b76a"),
    ]:
        if column not in ordered:
            continue
        first_valid = ordered[column].replace(0, pd.NA).dropna()
        if first_valid.empty:
            continue
        base = float(first_valid.iloc[0])
        fig.add_trace(
            go.Scatter(
                x=ordered["year"],
                y=ordered[column] / base * 100,
                mode="lines+markers",
                name=label,
                line=dict(color=color, width=2.4),
                marker=dict(size=6),
                hovertemplate=f"{label}<br>Year %{{x}}<br>Index: %{{y:.1f}}<extra></extra>",
            )
        )

    fig.update_layout(
        title="Five-year Statement Trend",
        template="plotly_white",
        height=252,
        margin=dict(l=8, r=10, t=45, b=45),
        legend=dict(orientation="h", yanchor="top", y=-0.17, xanchor="left", x=0),
        font=dict(color="#344054", size=11),
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
    )
    fig.update_xaxes(showgrid=False, tickmode="array", tickvals=ordered["year"])
    fig.update_yaxes(showgrid=True, gridcolor="#edf0f3", title_text="")
    return fig


def make_income_cashflow_chart(metrics: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for column, label in [
        ("revenue", "Revenue"),
        ("net_income", "Net income"),
        ("operating_cash_flow", "Operating cash flow"),
        ("free_cash_flow", "Free cash flow"),
    ]:
        if column in metrics:
            fig.add_trace(go.Scatter(x=metrics["year"], y=metrics[column], mode="lines+markers", name=label))

    fig.update_layout(
        title="Income and Cash Flow Trend",
        xaxis_title="Fiscal year",
        yaxis_title="Amount",
        hovermode="x unified",
        template="plotly_white",
        legend_orientation="h",
        margin=dict(l=10, r=10, t=60, b=10),
    )
    return fig


def make_margin_chart(metrics: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for column, label in [
        ("gross_margin", "Gross margin"),
        ("operating_margin", "Operating margin"),
        ("net_margin", "Net margin"),
        ("ocf_margin", "OCF margin"),
    ]:
        if column in metrics:
            fig.add_trace(go.Scatter(x=metrics["year"], y=metrics[column], mode="lines+markers", name=label))

    fig.update_layout(
        title="Profitability and Cash Conversion Margins",
        xaxis_title="Fiscal year",
        yaxis_tickformat=".0%",
        hovermode="x unified",
        template="plotly_white",
        legend_orientation="h",
        margin=dict(l=10, r=10, t=60, b=10),
    )
    return fig


def make_solvency_chart(metrics: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for column, label in [
        ("debt_to_assets", "Debt-to-assets"),
        ("debt_to_equity", "Debt-to-equity"),
        ("current_ratio", "Current ratio"),
        ("quick_ratio", "Quick ratio"),
    ]:
        if column in metrics:
            fig.add_trace(go.Bar(x=metrics["year"], y=metrics[column], name=label))

    fig.update_layout(
        title="Liquidity and Solvency Ratios",
        xaxis_title="Fiscal year",
        yaxis_title="Ratio",
        barmode="group",
        template="plotly_white",
        legend_orientation="h",
        margin=dict(l=10, r=10, t=60, b=10),
    )
    return fig


def make_scorecard_chart(scorecard: pd.DataFrame) -> go.Figure:
    display = scorecard[scorecard["category"] != "Overall"].copy()
    fig = px.bar(
        display,
        x="score",
        y="category",
        orientation="h",
        color="score",
        color_continuous_scale=["#b42318", "#f79009", "#12b76a"],
        range_color=[0, 100],
        text="score",
    )
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_layout(
        title="Professional Financial Health Scorecard",
        xaxis_title="Score",
        yaxis_title="",
        template="plotly_white",
        margin=dict(l=10, r=40, t=60, b=10),
        coloraxis_showscale=False,
        height=360,
    )
    fig.update_xaxes(range=[0, 105])
    return fig


def make_dupont_chart(metrics: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for column, label in [
        ("net_margin", "Net margin"),
        ("asset_turnover", "Asset turnover"),
        ("equity_multiplier", "Equity multiplier"),
        ("return_on_equity", "ROE"),
    ]:
        if column in metrics:
            fig.add_trace(go.Scatter(x=metrics["year"], y=metrics[column], mode="lines+markers", name=label))
    fig.update_layout(
        title="DuPont Decomposition Trend",
        xaxis_title="Fiscal year",
        yaxis_title="Ratio",
        hovermode="x unified",
        template="plotly_white",
        legend_orientation="h",
        margin=dict(l=10, r=10, t=60, b=10),
    )
    return fig


def make_working_capital_chart(metrics: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for column, label in [
        ("working_capital", "Working capital"),
        ("operating_cash_flow", "Operating cash flow"),
        ("free_cash_flow", "Free cash flow"),
    ]:
        if column in metrics:
            fig.add_trace(go.Bar(x=metrics["year"], y=metrics[column], name=label))
    fig.update_layout(
        title="Working Capital and Cash Flow",
        xaxis_title="Fiscal year",
        yaxis_title="Amount",
        barmode="group",
        template="plotly_white",
        legend_orientation="h",
        margin=dict(l=10, r=10, t=60, b=10),
    )
    return fig


def make_ratio_heatmap(metrics: pd.DataFrame) -> go.Figure:
    ratio_columns = [
        "gross_margin",
        "net_margin",
        "return_on_equity",
        "current_ratio",
        "quick_ratio",
        "debt_to_assets",
        "ocf_to_net_income",
        "free_cash_flow_growth",
    ]
    available = [column for column in ratio_columns if column in metrics.columns]
    heatmap_data = metrics[["year", *available]].set_index("year").T
    fig = go.Figure(
        data=go.Heatmap(
            z=heatmap_data.values,
            x=[str(year) for year in heatmap_data.columns],
            y=[label.replace("_", " ").title() for label in heatmap_data.index],
            colorscale="RdYlGn",
            zmid=0,
            hovertemplate="Year %{x}<br>%{y}: %{z:.2f}<extra></extra>",
        )
    )
    fig.update_layout(
        title="Ratio Heatmap",
        template="plotly_white",
        margin=dict(l=10, r=10, t=60, b=10),
        height=380,
    )
    return fig
