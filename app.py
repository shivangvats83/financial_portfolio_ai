"""Streamlit entry point for the financial portfolio workspace."""

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from database.database import PortfolioDatabase
from services.market_data import market_service
from services.portfolio_service import portfolio_service
from ui.auth import render_login, sign_out
from ui.components import (
    CHART_CONFIG,
    NEGATIVE,
    POSITIVE,
    PRIMARY,
    configure_chart,
    detail_list,
    empty_state,
    heading,
    workspace_brand,
)
from ui.dashboard import render_dashboard
from ui.watchlist import apply_watchlist_destination, render_watchlist, render_watchlist_star
from utils.helpers import normalize_symbol


PAGES = {
    "Dashboard": ("Portfolio overview", "Track performance, returns, and the mix of your holdings."),
    "My Portfolio": ("My portfolio", "Manage your positions and compare their current values."),
    "Stocks": ("Stock analysis", "Explore price history, valuation, and technical indicators for an NSE stock."),
    "Market Intelligence": ("Market intelligence", "Compare alternatives, organize your evidence, and test opportunities."),
    "AI Insights": ("AI insights", ""),
    "Portfolio Optimizer": ("Portfolio optimizer", ""),
    "Risk Analysis": ("Risk analysis", "Review volatility, drawdown, and concentration across your holdings."),
    "Sector Analysis": ("Sector analysis", "See how your portfolio value is distributed across industries."),
    "Watchlist": ("Watchlist", ""),
    "Settings": ("Settings", "Manage your portfolio preferences."),
}
SECTORS = [
    "IT", "Banking", "Financial Services", "Healthcare", "FMCG",
    "Energy", "Auto", "Pharma", "Manufacturing", "Infrastructure",
]


def open_holding_form():
    st.session_state.workspace_page = "My Portfolio"
    st.session_state.open_holding_form = True


def gain_style(value):
    if value == 0 or pd.isna(value):
        return ""
    return f"color: {POSITIVE if value > 0 else NEGATIVE};"


def remove_holding():
    st.session_state.db.delete_holding(st.session_state.holding_to_delete)
    st.session_state.portfolio_notice = "Holding removed."


def render_portfolio():
    db = st.session_state.db
    summary = portfolio_service.get_portfolio_summary()
    count = summary["num_holdings"]

    if notice := st.session_state.pop("portfolio_notice", None):
        st.success(notice)

    open_form = st.session_state.pop("open_holding_form", False)
    with st.container(key="portfolio_form"):
        with st.expander("Add a holding", expanded=open_form or not count):
            with st.form("add_holding", border=False):
                symbol_column, quantity_column, price_column, sector_column = st.columns([1.35, 1, 1, 1.25])
                symbol = symbol_column.text_input("Stock symbol", placeholder="e.g. TCS", key="add_symbol").strip().upper()
                quantity = quantity_column.number_input("Quantity", min_value=1, value=10, key="add_qty")
                average_price = price_column.number_input(
                    "Average price (₹)", min_value=0.01, value=100.0, key="add_price"
                )
                sector = sector_column.selectbox("Sector", SECTORS, key="add_sector")
                submitted = st.form_submit_button("Add holding", type="primary")
                if submitted:
                    if symbol:
                        db.add_holding(normalize_symbol(symbol), quantity, average_price, sector=sector)
                        st.session_state.portfolio_notice = f"Added {quantity} shares of {symbol}."
                        st.rerun()
                    st.error("Enter a stock symbol.")

    with st.container(key="holdings_panel"):
        if not count:
            empty_state("No holdings yet", "Add a stock above to start tracking your portfolio.")
            return

        heading(f"Holdings ({count})")
        holdings = pd.DataFrame([
            {
                "Symbol": holding["symbol"].removesuffix(".NS"),
                "Sector": holding["sector"],
                "Quantity": holding["quantity"],
                "Avg. price": holding["average_price"],
                "Current price": holding["current_price"],
                "Invested": holding["invested_value"],
                "Market value": holding["current_value"],
                "P&L": holding["pnl"],
                "P&L %": holding["pnl_percent"],
            }
            for holding in summary["holdings"]
        ])
        currency_columns = ["Avg. price", "Current price", "Invested", "Market value", "P&L"]
        column_config = {
            column: st.column_config.NumberColumn(format="₹%.2f") for column in currency_columns
        }
        column_config["P&L %"] = st.column_config.NumberColumn(format="%.2f%%")
        st.dataframe(
            holdings.style.map(gain_style, subset=["P&L", "P&L %"]),
            column_config=column_config,
            hide_index=True,
            use_container_width=True,
        )

    with st.container(key="delete_holding"):
        with st.expander("Remove a holding"):
            with st.form("remove_holding", border=False):
                holding_symbols = {holding["holding_id"]: holding["symbol"] for holding in summary["holdings"]}
                st.selectbox("Holding", holding_symbols, format_func=holding_symbols.get, key="holding_to_delete")
                st.form_submit_button("Delete holding", on_click=remove_holding)


def display_number(value, pattern="{:,.2f}"):
    return pattern.format(value) if pd.notna(value) else "—"


def render_stocks():
    with st.container(key="stock_search"):
        with st.form("stock_lookup", border=False):
            field, action = st.columns([3, 1], vertical_alignment="bottom")
            symbol_input = field.text_input(
                "Stock symbol", value=st.session_state.get("analyzed_stock", "TCS"), key="stock_symbol",
            )
            submitted = action.form_submit_button("Analyze stock", type="primary", use_container_width=True)

        if submitted:
            symbol = symbol_input.strip().upper()
            if symbol:
                st.session_state.analyzed_stock = symbol
            else:
                st.error("Enter a stock symbol.")

    symbol = st.session_state.get("analyzed_stock")
    if not symbol:
        return

    normalized_symbol = normalize_symbol(symbol)
    with st.spinner(f"Fetching market data for {symbol}…"):
        info = market_service.get_stock_info(normalized_symbol)
        current_price = market_service.get_current_price(normalized_symbol)
        returns = market_service.get_stock_returns(normalized_symbol)
        technicals = market_service.get_technical_indicators(normalized_symbol)
        history = market_service.get_stock_data(normalized_symbol, period="1y")

    render_watchlist_star(normalized_symbol, info.get("name"))

    price, day, week, month = st.columns(4)
    price.metric("Current price", display_number(current_price, "₹{:,.2f}"))
    day.metric("1-day return", display_number(returns["1d"], "{:+.2f}%"))
    week.metric("1-week return", display_number(returns["1w"], "{:+.2f}%"))
    month.metric("1-month return", display_number(returns["1m"], "{:+.2f}%"))

    with st.container(key="price_panel"):
        heading(f"{symbol} price history", "1 year · Daily price in INR")
        if history is not None and not history.empty:
            fig = go.Figure(go.Candlestick(
                x=history["Date"], open=history["Open"], high=history["High"],
                low=history["Low"], close=history["Close"], name=symbol,
                increasing_line_color=POSITIVE, decreasing_line_color=NEGATIVE,
            ))
            configure_chart(fig, height=360)
            fig.update_xaxes(rangeslider_visible=False)
            fig.update_yaxes(tickprefix="₹", tickformat=",.0f")
            st.plotly_chart(fig, theme=None, config=CHART_CONFIG, use_container_width=True)
        else:
            st.info("Price history is currently unavailable for this symbol.")

    company_column, valuation_column = st.columns(2)
    with company_column:
        with st.container(key="stock_company"):
            heading("Company profile")
            market_cap = info["market_cap"]
            detail_list([
                ("Company", info["name"]),
                ("Sector", info["sector"]),
                ("Market cap", display_number(market_cap / 10_000_000 if pd.notna(market_cap) else None, "₹{:,.2f} Cr")),
                ("52-week high", display_number(info["52w_high"], "₹{:,.2f}")),
                ("52-week low", display_number(info["52w_low"], "₹{:,.2f}")),
            ])
    with valuation_column:
        with st.container(key="stock_valuation"):
            heading("Valuation")
            detail_list([
                ("P/E ratio", display_number(info["pe_ratio"])),
                ("P/B ratio", display_number(info["pb_ratio"])),
                ("Dividend yield", display_number(info["dividend_yield"], "{:.2f}%")),
                ("Beta", display_number(info["beta"])),
            ])

    heading("Technical indicators")
    rsi, volatility, sma_20, sma_50 = st.columns(4)
    rsi.metric("RSI", display_number(technicals["rsi"]))
    volatility.metric("Volatility", display_number(technicals["volatility"], "{:.2f}%"))
    sma_20.metric("20-day SMA", display_number(technicals["sma_20"], "₹{:,.2f}"))
    sma_50.metric("50-day SMA", display_number(technicals["sma_50"], "₹{:,.2f}"))


def render_risk():
    if not portfolio_service.get_portfolio_summary()["num_holdings"]:
        with st.container(key="concentration_panel"):
            empty_state("No risk data yet", "Add holdings to see the risk metrics for your portfolio.")
            st.button("Add a holding", type="primary", on_click=open_holding_form)
        return

    metrics = portfolio_service.calculate_portfolio_metrics()
    volatility, sharpe, drawdown = st.columns(3)
    volatility.metric("Volatility", f"{metrics['volatility']:.2f}%")
    sharpe.metric("Sharpe ratio", f"{metrics['sharpe_ratio']:.2f}")
    drawdown.metric("Maximum drawdown", f"{metrics['max_drawdown']:.2f}%")

    concentration = portfolio_service.analyze_concentration_risk()
    with st.container(key="concentration_panel"):
        heading("Concentration risk")
        detail_list([
            ("Risk level", concentration["risk_level"].replace("_", " ").title()),
            ("Largest holding", f"{concentration['top_holding_percent']:.2f}%"),
            ("Three largest holdings", f"{concentration['top_3_holdings_percent']:.2f}%"),
        ])
        for warning in concentration["warnings"]:
            st.warning(warning)


def render_sectors():
    allocation = portfolio_service.get_sector_allocation()
    with st.container(key="sector_panel"):
        if allocation.empty:
            empty_state("No sector data yet", "Add holdings to see how your investments are allocated.")
            st.button("Add a holding", type="primary", on_click=open_holding_form)
            return

        heading("Sector weights")
        chart_data = allocation.sort_values("allocation_percent")
        fig = go.Figure(go.Bar(
            x=chart_data["allocation_percent"], y=chart_data["sector"], orientation="h",
            marker_color=PRIMARY, hovertemplate="%{y}<br>%{x:.2f}%<extra></extra>",
        ))
        configure_chart(fig, height=max(240, 38 * len(allocation) + 54))
        fig.update_layout(bargap=0.45)
        fig.update_xaxes(ticksuffix="%", showgrid=True, gridcolor="#e9edf3", range=[0, max(1, allocation["allocation_percent"].max()) * 1.05])
        fig.update_yaxes(showgrid=False)
        st.plotly_chart(fig, theme=None, config=CHART_CONFIG, use_container_width=True)
        st.dataframe(
            allocation,
            hide_index=True,
            use_container_width=True,
            column_config={
                "sector": "Sector",
                "value": st.column_config.NumberColumn("Market value", format="₹%.2f"),
                "allocation_percent": st.column_config.NumberColumn("Weight", format="%.2f%%"),
            },
        )


def _save_theme():
    db = st.session_state.db
    settings = db.get_user_settings()
    db.update_user_settings({**settings, "theme": st.session_state.theme_preference})


def render_settings():
    db = st.session_state.db
    settings = db.get_user_settings()
    themes = ["dark", "light"]
    risk_profiles = ["conservative", "moderate", "aggressive"]

    with st.container(key="preferences_panel"):
        heading("Preferences")
        st.selectbox("Theme preference", themes, index=themes.index(st.session_state.app_theme),
                     format_func=str.title, key="theme_preference", on_change=_save_theme)
        with st.form("portfolio_preferences", border=False):
            risk_preference = st.selectbox(
                "Risk preference", risk_profiles, index=risk_profiles.index(settings["risk_preference"]),
                format_func=str.title,
            )
            if st.form_submit_button("Save settings", type="primary"):
                db.update_user_settings({**settings, "risk_preference": risk_preference})
                st.success("Settings saved.")


def _open_public_stocks():
    st.query_params["browse"] = "stocks"


def _sync_public_route():
    st.query_params["browse"] = st.session_state.public_stock_page.lower()


def _close_public_stocks():
    del st.query_params["browse"]


def _render_public_stocks():
    apply_watchlist_destination("public_stock_page", public=True)
    with st.sidebar:
        workspace_brand()
        default = 1 if st.query_params.get("browse") == "watchlist" else 0
        page = st.radio("Workspace", ("Stocks", "Watchlist"), index=default,
                        key="public_stock_page", on_change=_sync_public_route)
        st.button("Sign in", on_click=_close_public_stocks)
    title, description = PAGES[page]
    heading(title, description, page=True)
    if page == "Stocks":
        render_stocks()
    else:
        render_watchlist()


def main():
    st.set_page_config(
        page_title="Portfolio AI",
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="auto",
    )
    if "db" not in st.session_state:
        st.session_state.db = PortfolioDatabase()
    preference = st.session_state.db.get_user_settings()["theme"]
    theme = "dark" if preference == "dark" else "light"
    st.session_state.app_theme = theme
    ui_dir = Path(__file__).parent / "ui"
    tokens = (ui_dir / "watchlist_component" / "theme_tokens.css").read_text(encoding="utf-8")
    styles = (ui_dir / "theme.css").read_text(encoding="utf-8")
    st.markdown(f'<style>{tokens}\n{styles}</style>\n\n<div data-portfolio-theme="{theme}" hidden></div>',
                unsafe_allow_html=True)

    if not st.session_state.get("signed_in"):
        if st.query_params.get("browse") in {"stocks", "watchlist"}:
            _render_public_stocks()
        else:
            render_login()
            st.button("Browse stocks without signing in", on_click=_open_public_stocks)
        return

    apply_watchlist_destination("workspace_page")
    with st.sidebar:
        workspace_brand()
        page = st.radio("Workspace", list(PAGES), key="workspace_page")
        st.markdown('<div class="workspace-market">Indian equities <span>INR</span></div>', unsafe_allow_html=True)
        st.button("Sign out", key="sign_out", on_click=sign_out, use_container_width=True)

    title, description = PAGES[page]
    heading(title, description, page=True)

    if page == "Dashboard":
        render_dashboard(open_holding_form)
    elif page == "My Portfolio":
        render_portfolio()
    elif page == "Stocks":
        render_stocks()
    elif page == "Market Intelligence":
        from ui.market_intelligence import render_market_intelligence

        render_market_intelligence(st.session_state.db.db_path)
    elif page == "AI Insights":
        from ui.ai_insights import render_ai_insights

        render_ai_insights()
    elif page == "Portfolio Optimizer":
        from ui.portfolio_optimizer import render_portfolio_optimizer

        render_portfolio_optimizer()
    elif page == "Risk Analysis":
        render_risk()
    elif page == "Sector Analysis":
        render_sectors()
    elif page == "Watchlist":
        render_watchlist()
    elif page == "Settings":
        render_settings()

    st.markdown(
        '<footer class="workspace-footer"><strong>Portfolio AI</strong><span>For educational purposes only. Not financial advice.</span></footer>',
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
