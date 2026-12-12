"""Dated market evidence and positioning hypotheses for Portfolio AI."""

CHECKED = "2026-12-07"

# Source keys keep starter notes and comparisons linked when records are edited.
SOURCES = {
    "nse": (
        "NSE Market Pulse · November 2026",
        "https://nsearchives.nseindia.com/web/mediaattachment/2026-11/Market_Pulse_November_2026.pdf#page=53",
        CHECKED,
        "NSE reported 13.8 crore unique registered investors in October 2026. Registration counts do not measure paying demand for portfolio software.",
    ),
    "zerodha": (
        "Zerodha · Console overview",
        "https://support.zerodha.com/category/console/profile/account/articles/what-is-console",
        CHECKED,
        "Console gives Zerodha clients access to holdings, positions, reporting, and analytics.",
    ),
    "zerodha_price": (
        "Zerodha · Charges",
        "https://zerodha.com/charges/",
        CHECKED,
        "Equity delivery brokerage is ₹0. Transaction taxes and fees still apply. The listed standard non-BSDA demat maintenance fee is ₹300/year plus GST, subject to applicable waivers.",
    ),
    "tickertape": (
        "Tickertape · Pro pricing and features",
        "https://www.tickertape.in/pricing",
        CHECKED,
        "Tickertape advertises a free tier and Pro at ₹399 monthly or ₹2,999 annually on the pricing page. It lists portfolio analysis, demat linking, stock screens, and forecasts.",
    ),
    "screener": (
        "Screener · Premium comparison",
        "https://www.screener.in/premium/",
        CHECKED,
        "Screener lists a free Hobby Investor tier and Active Investor at ₹4,999/year including GST. The comparison lists stock screens, ratios, fundamental charts, AI summaries, and paid detailed peer comparisons.",
    ),
}

COMPETITORS = (
    (
        "Zerodha Console", "Zerodha clients who track investments and trades",
        "Broker client access. ₹0 equity delivery brokerage. Account fees and statutory charges may apply.",
        "Holdings and positions, portfolio analytics, downloadable reports and tax P&L.",
        "Test whether investors want a portable, source-linked research notebook alongside broker reporting.",
        "zerodha", "zerodha_price",
    ),
    (
        "Tickertape", "Self-directed Indian equity, ETF, and mutual fund investors",
        "Free tier. Pro ₹399/month or ₹2,999/year as advertised.",
        "Stock screens, portfolio analysis, linked demat accounts, forecasts and alerts.",
        "Test whether a manual, no-account-linking workflow with dated evidence appeals to a distinct segment.",
        "tickertape", "tickertape",
    ),
    (
        "Screener.in", "Hobby and active investors doing company-level fundamental research",
        "Free tier. Premium ₹4,999/year including GST.",
        "Stock screens, custom ratios, AI summaries, and premium peer comparisons.",
        "Test whether investors want to carry their company research into a portfolio-level risk review.",
        "screener", "screener",
    ),
)

OPPORTUNITIES = (
    (
        "Source-linked portfolio reviews",
        "Investors may value a short review that connects holdings and risk to dated evidence they can reopen.",
        "Show five investors a sample review and ask them to verify one claim using its citation.",
        "screener",
    ),
    (
        "Portfolio checks without account linking",
        "Privacy-conscious investors may prefer to enter holdings manually for a quick risk check.",
        "Watch five investors enter three sample holdings and complete a concentration check in under five minutes.",
        "tickertape",
    ),
    (
        "Plain-language concentration checks",
        "Newer investors may want to understand risk metrics during a monthly portfolio review.",
        "Compare a plain-language concentration explanation with the current metric-only view in five short usability sessions.",
        "zerodha",
    ),
)
