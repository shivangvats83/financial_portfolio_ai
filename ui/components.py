"""Shared visual elements for the portfolio workspace."""

from html import escape

import streamlit as st


PRIMARY = "#325de6"
POSITIVE = "#087963"
NEGATIVE = "#ba4546"
MUTED = "#59667a"
INK = "#172338"
GRID = "#e9edf3"
ALLOCATION_COLORS = [
    PRIMARY, "#17a592", "#8399ec", "#eea852", "#6a728e",
    "#b18de1", "#51adb9", "#ce7c84", "#91a662", "#ac8269",
]
CHART_CONFIG = {"displayModeBar": False, "scrollZoom": False, "responsive": True}


def configure_chart(fig, *, height=320, cartesian=True):
    """Apply the workspace typography, axes, and hover styling to a figure."""
    fig.update_layout(
        template="plotly_white",
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="-apple-system, BlinkMacSystemFont, Segoe UI, sans-serif", color=MUTED, size=12),
        margin=dict(l=12, r=14, t=12, b=14),
        hoverlabel=dict(bgcolor=INK, bordercolor=INK, font_color="#ffffff"),
    )
    if cartesian:
        fig.update_xaxes(showgrid=False, zeroline=False, automargin=True)
        fig.update_yaxes(gridcolor=GRID, zeroline=False, automargin=True)
    return fig


def workspace_brand():
    st.markdown(
        """
        <div class="workspace-brand">
            <span class="brand-mark" aria-hidden="true"><span></span><span></span><span></span></span>
            <div><div class="brand-name">Portfolio AI</div><div class="brand-caption">Investment workspace</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def heading(title, description="", *, page=False):
    """Render a consistently styled and semantically ordered heading."""
    element = "h1" if page else "h2"
    css_class = "page-heading" if page else "panel-heading"
    subtitle = f"<p>{escape(description)}</p>" if description else ""
    st.markdown(
        f'<div class="{css_class}"><{element}>{escape(title)}</{element}>{subtitle}</div>',
        unsafe_allow_html=True,
    )


def detail_list(items):
    rows = "".join(
        f"<div><dt>{escape(label)}</dt><dd>{escape(str(value))}</dd></div>"
        for label, value in items
    )
    st.markdown(f'<dl class="detail-list">{rows}</dl>', unsafe_allow_html=True)


def empty_state(title, description):
    st.markdown(
        f'<div class="empty-state"><h2>{escape(title)}</h2><p>{escape(description)}</p></div>',
        unsafe_allow_html=True,
    )
