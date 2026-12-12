"""Small Streamlit bridge for the browser-local watchlist controls."""

import re
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from services.market_data import market_service
from ui.components import heading

_WIDGET = components.declare_component("stock_watchlist", path=str(Path(__file__).with_name("watchlist_component")))
_SYMBOL = re.compile(r"[A-Z0-9][A-Z0-9&_-]{0,29}\.(NS|BO)\Z")
_LIMIT = 50


def _symbols(value):
    if not isinstance(value, list):
        return []
    return list(dict.fromkeys(symbol for symbol in value[:_LIMIT]
                              if isinstance(symbol, str) and _SYMBOL.fullmatch(symbol)))


def _handle(event):
    if not isinstance(event, dict):
        return
    if event.get("kind") == "open":
        identifier, symbol = event.get("id"), event.get("symbol")
        if not isinstance(identifier, str) or identifier == st.session_state.get("watchlist_open_id"):
            return
        if symbol is None or (isinstance(symbol, str) and _SYMBOL.fullmatch(symbol)):
            st.session_state.watchlist_open_id = identifier
            st.session_state.watchlist_destination = {"symbol": symbol}
            st.rerun()
    elif event.get("kind") == "sync":
        updated = _symbols(event.get("symbols"))
        if event.get("temporary") and updated != st.session_state.get("watchlist_temporary"):
            st.session_state.watchlist_temporary = updated
        if updated != st.session_state.get("watchlist_symbols", []):
            st.session_state.watchlist_symbols = updated
            st.rerun()


def apply_watchlist_destination(page_key, public=False):
    destination = st.session_state.pop("watchlist_destination", None)
    if destination is not None:
        st.session_state[page_key] = "Stocks"
        if destination["symbol"] is None:
            st.session_state.pop("analyzed_stock", None)
        else:
            st.session_state.analyzed_stock = destination["symbol"]
        if public:
            st.query_params["browse"] = "stocks"


def render_watchlist_star(symbol, name):
    if _SYMBOL.fullmatch(symbol):
        if name and name != symbol and symbol in st.session_state.get("watchlist_symbols", []):
            st.session_state.setdefault("watchlist_names", {})[symbol] = str(name)
        fallback = st.session_state.get("watchlist_temporary")
        _handle(_WIDGET(mode="star", symbol=symbol, name=str(name or symbol), fallback=fallback,
                        palette=st.session_state.app_theme, key="watchlist_star", default=None))


def render_watchlist():
    tickers = st.session_state.get("watchlist_symbols", [])
    previous = st.session_state.get("watchlist_names", {})
    names = {symbol: previous[symbol] for symbol in tickers if symbol in previous}
    missing = [symbol for symbol in tickers if symbol not in names]
    if missing:
        names.update(market_service.get_company_names(missing))
    st.session_state.watchlist_names = names
    with st.container(key="watchlist_panel"):
        heading("Saved stocks", "Saved locally in this browser.")
        _handle(_WIDGET(mode="list", names=names, fallback=st.session_state.get("watchlist_temporary"),
                        palette=st.session_state.app_theme, key="watchlist_list", default=None))
