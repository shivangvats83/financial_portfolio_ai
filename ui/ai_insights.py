"""Render saved historical model results without loading XGBoost."""

import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from models.historical_insights import FILES, OUTPUT
from ui.components import CHART_CONFIG, MUTED, PRIMARY, configure_chart, heading


def _plot(fig):
    st.plotly_chart(fig, use_container_width=True, config=CHART_CONFIG, theme=None)


def _history(symbol, path):
    with st.container(key="insights_history_panel"):
        heading("Historical prices and volume")
        window = st.radio("Chart range", ["1M", "3M", "1Y"], index=2, horizontal=True)
        history = pd.read_csv(path, parse_dates=["Date"])
        months = {"1M": 1, "3M": 3, "1Y": 12}[window]
        end = history.loc[history.Close.notna(), "Date"].max()
        recent = history[history.Date.between(end - pd.DateOffset(months=months), end)]
        price = go.Figure()
        for column, name, color in (("Close", symbol, PRIMARY), ("MA20", "20-session MA", "#087963"),
                                    ("MA50", "50-session MA", "#aa6631")):
            price.add_scatter(x=recent.Date, y=recent[column], name=name, mode="lines", line=dict(color=color))
        configure_chart(price)
        price.update_yaxes(tickprefix="₹")
        _plot(price)
        volume = go.Figure(go.Bar(x=recent.Date, y=recent.Volume, name="Volume", marker_color=PRIMARY))
        configure_chart(volume, height=175)
        volume.update_yaxes(title_text="Shares")
        _plot(volume)


def _performance(result, path):
    with st.container(key="insights_performance_panel"):
        heading("Held-out test performance", "Error in percentage points of next-session return. Lower is better.")
        periods = result["periods"]
        st.caption("  ·  ".join(f"{name.title()}: {part['start']} to {part['end']} ({part['rows']} forecasts)"
                                for name, part in periods.items()))
        scores = result["test"]
        baseline, model = scores["baseline"], scores["xgboost"]
        st.table(pd.DataFrame([
            {"Model": name, "MAE (pp)": f"{metrics['mae']:.3f}", "RMSE (pp)": f"{metrics['rmse']:.3f}"}
            for name, metrics in [("XGBoost", model), ("Zero-return baseline", baseline)]
        ]))
        statements = []
        for key in ("mae", "rmse"):
            comparison = "beat" if model[key] < baseline[key] else "tied" if model[key] == baseline[key] else "underperformed"
            statements.append(f"XGBoost {comparison} the baseline on {key.upper()}.")
        st.write(" ".join(statements))
        test = pd.read_csv(path, parse_dates=["Date"])
        figure = go.Figure()
        for name, color in (("Actual", MUTED), ("XGBoost", PRIMARY), ("Baseline", "#aa6631")):
            figure.add_scatter(x=test.Date, y=test[name], name=name, mode="lines", line=dict(color=color))
        configure_chart(figure)
        figure.update_yaxes(title_text="Session return (%)")
        _plot(figure)


def render_ai_insights():
    symbol = st.selectbox("Stock", list(FILES))
    st.caption("Historical backtest · Experimental forecast, not investment advice.")
    prefix = OUTPUT / symbol
    try:
        with st.spinner("Loading saved historical results…"):
            result = json.loads(prefix.with_suffix(".json").read_text(encoding="utf-8"))
        audit = result["audit"]
        if audit.get("last"):
            st.caption(f"Last source timestamp: {audit['last'].replace('T', ' ')} IST · {audit['source']}")

        with st.container(key="insights_forecast_panel"):
            heading("Historical demo forecast", "Next trading session")
            if forecast := result.get("forecast"):
                move, price, date = st.columns(3)
                move.metric("Predicted return", f"{forecast['return']:+.2f}%")
                price.metric("Estimated close", f"₹{forecast['estimated_close']:,.2f}")
                date.metric("Last session used", forecast["date"])
            else:
                st.info(result.get("issue") or "The final session has incomplete data or insufficient recent features.")

        if audit.get("complete_sessions"):
            _history(symbol, prefix.with_suffix(".history.csv"))
        if result.get("test"):
            _performance(result, prefix.with_suffix(".test.csv"))
    except FileNotFoundError:
        st.info("Saved results are unavailable. Run the training command in the README.")
    except (OSError, ValueError, KeyError) as error:
        st.error(f"Could not read the saved results for {symbol}: {error}")
