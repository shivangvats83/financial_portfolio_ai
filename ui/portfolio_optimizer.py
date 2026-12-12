"""Portfolio allocation and historical what-if workflow."""

import pandas as pd
import streamlit as st

from models.historical_optimizer import (
    OptimizerError,
    SECTORS,
    breaches,
    compare_allocations,
    explanatory_cards,
    parse_holdings,
    portfolio_returns,
    sector_weights,
)
from services import research_ai
from ui.components import heading


def _controls():
    with st.container(key="optimizer_input_panel"):
        heading("Holdings and limits", "Use NSE tickers and add one or more holdings. Repeated tickers are combined.")
        mode = st.radio("Enter holdings as", ("Current value (₹)", "Percentage weights"), horizontal=True)
        percentages = mode == "Percentage weights"
        with st.form(f"optimizer_inputs_{mode}", border=False):
            editor = st.data_editor(
                pd.DataFrame({"Ticker": pd.Series(dtype=str), "Amount": pd.Series(dtype=float)}),
                column_config={
                    "Ticker": st.column_config.TextColumn(help="RELIANCE, TCS, INFY, HDFCBANK, or SBIN"),
                    "Amount": st.column_config.NumberColumn("Weight (%)" if percentages else "Current value (₹)"),
                },
                hide_index=True, num_rows="dynamic", use_container_width=True, key=f"optimizer_holdings_{mode}",
            )
            if percentages:
                st.caption("Enter weights adding to 100%. Totals within 0.01 percentage points are normalized for rounding.")
            stock_column, sector_column = st.columns(2)
            stock_cap = stock_column.number_input("Maximum stock weight (%)", 0.01, 100.0, 60.0, step=1.0)
            sector_cap = sector_column.number_input(
                "Maximum sector weight (%)", 0.01, 100.0, 100.0, step=1.0, help="100% leaves the sector limit open.",
            )
            submitted = st.form_submit_button("Run historical simulation", type="primary")
    return editor, percentages, stock_cap / 100, None if sector_cap == 100 else sector_cap / 100, submitted


def _diagnose(editor, percentages, stock_cap, sector_cap):
    current, total = parse_holdings(editor.itertuples(index=False, name=None), percentages)
    report = {"current": current, "total": total, "stock_cap": stock_cap, "sector_cap": sector_cap}
    try:
        returns, skipped = portfolio_returns(current.index)
    except OptimizerError as exc:
        report["data_issue"] = str(exc)
    else:
        report["analysis"] = compare_allocations(current, returns, stock_cap, sector_cap)
        report["skipped"] = skipped
    return report


def _health(report):
    current, total = report["current"], report["total"]
    analysis = report.get("analysis")
    with st.container(key="optimizer_health_panel"):
        heading("Portfolio Health Check")
        largest, volatility = st.columns(2)
        largest.metric("Largest stock allocation", f"{current.idxmax()} · {current.max():.2%}")
        tested = analysis["scenarios"]["Current Allocation"]["volatility"] if analysis else None
        volatility.metric("Annualized volatility · held-out", f"{tested:.2%}" if tested is not None else "Unavailable")

        stock, sector = st.columns(2)
        stock_table = [{"Stock": symbol, "Sector": SECTORS[symbol], "Allocation": f"{weight:.2%}"}
                       for symbol, weight in current.sort_values(ascending=False).items()]
        if total is not None:
            for row in stock_table:
                row["Current value"] = f"₹{total * current[row['Stock']]:,.2f}"
        stock.dataframe(stock_table, hide_index=True, use_container_width=True)
        sector.dataframe(
            [{"Sector": name, "Allocation": f"{weight:.2%}"} for name, weight in sector_weights(current).items()],
            hide_index=True, use_container_width=True,
        )
        caps = f"Stock cap {report['stock_cap']:.2%}"
        if report["sector_cap"] is not None:
            caps += f" · Sector cap {report['sector_cap']:.2%}"
        st.caption(caps)
        flags = breaches(current, report["stock_cap"], report["sector_cap"])
        for kind, name, allocation, cap in flags:
            st.warning(f"{kind} concentration · {name} is {allocation:.2%}, above your {cap:.2%} limit.")
        if not flags:
            st.caption("Current allocations are within your selected concentration limits.")

        if not analysis:
            st.warning(report["data_issue"])
            return

        st.markdown("**Holdings that moved together**")
        if pair := analysis["strongest_pair"]:
            label = "Highest held-out return correlation"
            st.write(f"{label} · {pair[0]} and {pair[1]} ({pair[2]:+.2f})")
            st.dataframe(analysis["correlations"].round(2), use_container_width=True)
        else:
            st.caption("Pair correlations require at least two holdings with varying returns.")


def _rebalancer(report):
    result = report["analysis"]
    scenarios = result["scenarios"]
    title = "Lower Historical Volatility"
    strategy_names = ["Current Allocation", "Equal Weight", title]
    with st.container(key="optimizer_what_if_panel"):
        heading("What-If Rebalancer", "Minimum variance is fitted on the older period. All fixed weights are evaluated on the same later dates.")
        fit_start, fit_end, fit_size = result["fit_range"]
        test_start, test_end, test_size = result["test_range"]
        st.caption(f"Fit period {fit_start} to {fit_end} · {fit_size} returns. "
                   f"Held-out period {test_start} to {test_end} · {test_size} returns.")
        if report["skipped"]:
            st.caption(f"Skipped {report['skipped']} return dates with missing or invalid shared prices.")
        if result["issue"]:
            st.warning(f"Constrained scenario unavailable. {result['issue']}")
        rows = {"Stock · allocation": list(report["current"].index) + [
            "Annualized volatility · held-out", "Portfolio value moved", "Within selected limits",
        ]}
        for name in strategy_names:
            if name not in scenarios:
                rows[name] = ["Unavailable"] * len(rows["Stock · allocation"])
                continue
            scenario = scenarios[name]
            moved = f"{scenario['turnover']:.2%}"
            if report["total"] is not None:
                moved += f" (₹{scenario['turnover'] * report['total']:,.2f})"
            rows[name] = [f"{weight:.2%}" for weight in scenario["weights"].reindex(report["current"].index)] + [
                f"{scenario['volatility']:.2%}", moved, "Exceeds limits" if scenario["breaches"] else "Yes",
            ]
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        st.caption("Value moved counts each reallocated rupee once. Volatility uses daily sample standard deviation × √252.")


def _insights(report):
    candidates = explanatory_cards(report["current"], report["analysis"], report["stock_cap"], report["sector_cap"])
    with st.container(key="optimizer_explanations_panel"):
        heading("AI Insights", "Explanations use the calculated allocations, correlations, and held-out volatility.")
        if research_ai.available():
            if st.button("Prioritize summaries with AI", help="Sends only the calculated summaries to the hosted provider."):
                with st.spinner("Prioritizing the calculated summaries…"):
                    try:
                        st.session_state.optimizer_priorities = research_ai.prioritize_metric_cards(candidates)
                    except research_ai.ResearchAIError as exc:
                        st.warning(f"{exc} The calculated summaries are shown below.")
                        st.session_state.pop("optimizer_priorities", None)
        else:
            st.caption("Rule-based summaries")
        selected = st.session_state.get("optimizer_priorities", {})
        for column, (title, choices) in zip(st.columns(3), candidates.items()):
            column.markdown(f"**{title}**")
            column.write(selected.get(title, choices[0]))


def render_portfolio_optimizer():
    st.caption("Historical simulation · Educational use only. Results do not predict future portfolio risk.")
    editor, percentages, stock_cap, sector_cap, submitted = _controls()
    if submitted:
        st.session_state.pop("optimizer_report", None)
        st.session_state.pop("optimizer_priorities", None)
        with st.spinner("Validating holdings and aligning historical prices…"):
            try:
                st.session_state.optimizer_report = _diagnose(editor, percentages, stock_cap, sector_cap)
            except OptimizerError as exc:
                st.error(str(exc))

    if report := st.session_state.get("optimizer_report"):
        _health(report)
        if "analysis" in report:
            _rebalancer(report)
            _insights(report)
