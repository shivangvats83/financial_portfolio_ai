"""Presentation for the Streamlit portfolio overview."""

from html import escape
from typing import Callable

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from services.portfolio_service import portfolio_service
from ui.components import (
    ALLOCATION_COLORS, CHART_CONFIG, MUTED, PRIMARY, configure_chart, empty_state, heading,
)
from utils.helpers import format_currency


# The labels use familiar time ranges. Yahoo Finance uses different period codes.
PERFORMANCE_RANGES = {
    "1D": "1d",
    "1W": "5d",
    "1M": "1mo",
    "6M": "6mo",
    "1Y": "1y",
    "3Y": "5y",
    "ALL": "max",
}


def _change(value: float) -> str:
    if pd.isna(value):
        return '<span class="kpi-change is-neutral">&mdash;</span>'

    direction = "is-neutral"
    if value > 0:
        direction = "is-positive"
    elif value < 0:
        direction = "is-negative"

    sign = "+" if value > 0 else ""
    return f'<span class="kpi-change {direction}">{sign}{value:.2f}%</span>'


def _metric_card(label: str, value: str, detail: str = "", *, featured: bool = False) -> None:
    variant = " is-featured" if featured else ""
    st.markdown(
        f'<div class="dashboard-kpi{variant}">'
        f'<div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div>{detail}</div>',
        unsafe_allow_html=True,
    )


def _show_headline_metrics(summary: dict) -> None:
    with st.container(key="dashboard_metrics"):
        balance, cost, gain, holdings = st.columns(4)
        with balance:
            _metric_card("Current value", format_currency(summary["current_value"]), featured=True)
        with cost:
            _metric_card("Total invested", format_currency(summary["total_invested"]))
        with gain:
            _metric_card("Total P&L", format_currency(summary["total_pnl"]), _change(summary["total_pnl_percent"]))
        with holdings:
            _metric_card("Holdings", f"{summary['num_holdings']:,}")


def _show_performance() -> None:
    heading("Portfolio performance", "Current holdings valued at historical closing prices.")
    with st.container(key="chart_range"):
        selected_range = st.radio(
            "Performance time range",
            list(PERFORMANCE_RANGES),
            index=4,
            horizontal=True,
            key="performance_range",
            label_visibility="collapsed",
        )

    values = portfolio_service.calculate_portfolio_returns(period=PERFORMANCE_RANGES[selected_range]).get("values")
    if values is not None:
        values = values.dropna().sort_index()
    if values is None or values.empty:
        st.markdown(
            '<div class="chart-empty"><h3>Price history unavailable</h3>'
            '<p>Try another date range to see portfolio performance.</p></div>',
            unsafe_allow_html=True,
        )
        return

    if selected_range == "3Y":
        cutoff = values.index[-1] - pd.DateOffset(years=3)
        values = values.loc[cutoff:]

    has_history = len(values) > 1
    fig = go.Figure(
        go.Scatter(
            x=values.index,
            y=values.to_list(),
            mode="lines" if has_history else "markers",
            name="Portfolio value",
            line=dict(color=PRIMARY, width=2.5),
            marker=dict(color=PRIMARY, size=8),
            fill="tozeroy" if has_history else None,
            fillcolor="rgba(50, 93, 230, 0.10)",
            hovertemplate="₹%{y:,.2f}<extra></extra>",
        )
    )
    configure_chart(fig, height=310)
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(nticks=6, hoverformat="%d %b %Y")
    low, high = values.min(), values.max()
    padding = max((high - low) * 0.14, abs(high) * 0.015, 1)
    fig.update_yaxes(nticks=7, tickprefix="₹", range=[low - padding, high + padding])
    st.plotly_chart(fig, use_container_width=True, theme=None, config=CHART_CONFIG)


def _show_allocation() -> None:
    heading("Sector allocation", "Share of current portfolio value.")
    allocation = portfolio_service.get_sector_allocation()
    if not allocation.empty:
        allocation = allocation.loc[allocation["allocation_percent"] > 0]
    if allocation.empty:
        st.markdown(
            '<div class="chart-empty"><h3>No sector data</h3>'
            '<p>Sector weights appear when holdings have assigned sectors.</p></div>',
            unsafe_allow_html=True,
        )
        return

    sectors = [escape(str(sector)) for sector in allocation["sector"]]
    weights = allocation["allocation_percent"].tolist()
    colors = [ALLOCATION_COLORS[index % len(ALLOCATION_COLORS)] for index in range(len(sectors))]
    fig = go.Figure(
        go.Pie(
            labels=sectors,
            values=weights,
            customdata=weights,
            hole=0.80,
            sort=False,
            direction="clockwise",
            textinfo="none",
            marker=dict(colors=colors, line=dict(color="#ffffff", width=2)),
            hovertemplate="%{label}<br>%{customdata:.1f}% of portfolio<extra></extra>",
        )
    )
    configure_chart(fig, height=190, cartesian=False)
    fig.update_layout(margin=dict(l=8, r=8, t=5, b=5), showlegend=False)
    fig.add_annotation(
        text=f"<b>{len(sectors)}</b>", x=0.5, y=0.54, showarrow=False, font=dict(size=28),
    )
    fig.add_annotation(
        text="sector" if len(sectors) == 1 else "sectors",
        x=0.5, y=0.36, showarrow=False, font=dict(size=12, color=MUTED),
    )
    st.plotly_chart(fig, use_container_width=True, theme=None, config=CHART_CONFIG)

    rows = []
    for sector, weight, color in zip(sectors, weights, colors):
        rows.append(
            f'<li><span class="allocation-sector">'
            f'<span class="allocation-dot" aria-hidden="true" style="background-color:{color}"></span>'
            f'{sector}</span><span class="allocation-weight">{weight:.1f}%</span></li>'
        )
    st.markdown(f'<ul class="allocation-legend">{"".join(rows)}</ul>', unsafe_allow_html=True)


def _stat_rows(rows: list[tuple[str, str]]) -> None:
    markup = "".join(
        f'<div class="dashboard-stat-row"><dt>{label}</dt><dd>{value}</dd></div>'
        for label, value in rows
    )
    st.markdown(f'<dl class="dashboard-stats">{markup}</dl>', unsafe_allow_html=True)


def _show_performers(summary: dict) -> None:
    heading("Holding performance")
    rows = []
    for label, key in (("Best performer", "best_performer"), ("Worst performer", "worst_performer")):
        holding = summary[key]
        if not holding:
            continue
        symbol = escape(str(holding["symbol"]))
        rows.append(
            f'<div class="performer-row"><div><div class="performer-label">{label}</div>'
            f'<div class="performer-symbol">{symbol}</div></div>'
            f'<div class="performer-result">{_change(holding["pnl_percent"])}'
            f'<div class="kpi-detail">{format_currency(holding["pnl"])}</div></div></div>'
        )
    st.markdown("".join(rows), unsafe_allow_html=True)


def render_dashboard(on_add_holding: Callable[[], None]) -> None:
    summary = portfolio_service.get_portfolio_summary()
    if not summary["num_holdings"]:
        with st.container(key="dashboard_empty"):
            empty_state("Build your portfolio", "Add a holding to start tracking its value, returns, and sector exposure.")
            st.button("Add a holding", type="primary", on_click=on_add_holding)
        return

    _show_headline_metrics(summary)

    with st.container(key="dashboard_charts"):
        performance, allocation = st.columns([2, 1])
        with performance.container(key="performance_panel"):
            _show_performance()
        with allocation.container(key="allocation_panel"):
            _show_allocation()

    with st.container(key="dashboard_detail"):
        returns_column, risk_column, holdings_column = st.columns(3)
        with returns_column.container(key="return_panel"):
            heading("Returns by period")
            returns = portfolio_service.calculate_period_returns()
            _stat_rows([
                ("1 day", _change(returns["1d"])),
                ("1 week", _change(returns["1w"])),
                ("1 month", _change(returns["1m"])),
                ("1 year", _change(returns["1y"])),
            ])
        with risk_column.container(key="risk_panel"):
            heading("Risk metrics")
            risk = portfolio_service.calculate_portfolio_metrics()
            _stat_rows([
                ("Volatility", f"{risk['volatility']:.2f}%"),
                ("Sharpe ratio", f"{risk['sharpe_ratio']:.2f}"),
                ("Max drawdown", f"{risk['max_drawdown']:.2f}%"),
                ("Beta", f"{risk['beta']:.2f}"),
            ])
        with holdings_column.container(key="performer_panel"):
            _show_performers(summary)
