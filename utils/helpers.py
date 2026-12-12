"""
Utility Functions for Financial Portfolio Management System
Helper functions used across the application
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
import yfinance as yf


def format_currency(value: float, currency: str = '₹') -> str:
    """Format number as currency"""
    if pd.isna(value):
        return f"{currency}0.00"

    if abs(value) >= 10000000:  # 1 Crore
        return f"{currency}{value/10000000:.2f}Cr"
    elif abs(value) >= 100000:  # 1 Lakh
        return f"{currency}{value/100000:.2f}L"
    else:
        return f"{currency}{value:,.2f}"


def format_percentage(value: float, decimals: int = 2) -> str:
    """Format number as percentage"""
    if pd.isna(value):
        return "0.00%"
    return f"{value:.{decimals}f}%"


def calculate_returns(start_value: float, end_value: float) -> float:
    """Calculate percentage returns"""
    if start_value == 0 or pd.isna(start_value) or pd.isna(end_value):
        return 0.0
    return ((end_value - start_value) / start_value) * 100


def calculate_cagr(start_value: float, end_value: float, years: float) -> float:
    """Calculate Compound Annual Growth Rate"""
    if start_value <= 0 or end_value <= 0 or years <= 0:
        return 0.0
    return (((end_value / start_value) ** (1 / years)) - 1) * 100


def get_color_for_value(value: float) -> str:
    """Get color based on positive/negative value"""
    if pd.isna(value):
        return '#808080'
    return '#00D084' if value >= 0 else '#FF4444'


def get_risk_color(risk_level: str) -> str:
    """Get color for risk levels"""
    colors = {
        'low': '#00D084',
        'moderate': '#FFA500',
        'high': '#FF4444',
        'very_high': '#CC0000'
    }
    return colors.get(risk_level.lower(), '#808080')


def normalize_symbol(symbol: str, exchange: str = 'NSE') -> str:
    """Normalize stock symbol for yfinance"""
    symbol = symbol.upper().strip()

    # Remove existing suffix if present
    if '.NS' in symbol or '.BO' in symbol:
        return symbol

    # Add appropriate suffix
    if exchange.upper() == 'NSE':
        return f"{symbol}.NS"
    elif exchange.upper() == 'BSE':
        return f"{symbol}.BO"
    else:
        return symbol


def get_indian_market_status() -> Dict[str, any]:
    """Check if Indian stock market is open"""
    now = datetime.now()

    # Market hours: 9:15 AM - 3:30 PM IST, Monday-Friday
    market_open = now.replace(hour=9, minute=15, second=0, microsecond=0)
    market_close = now.replace(hour=15, minute=30, second=0, microsecond=0)

    is_weekend = now.weekday() >= 5  # Saturday = 5, Sunday = 6
    is_market_hours = market_open <= now <= market_close

    is_open = not is_weekend and is_market_hours

    status = {
        'is_open': is_open,
        'next_open': None,
        'time_to_open': None,
        'message': ''
    }

    if is_open:
        status['message'] = 'Market is Open'
    elif is_weekend:
        # Calculate next Monday
        days_ahead = 7 - now.weekday()
        if days_ahead == 1:  # Sunday
            days_ahead = 1
        elif days_ahead == 2:  # Saturday
            days_ahead = 2
        next_open = (now + timedelta(days=days_ahead)).replace(hour=9, minute=15)
        status['next_open'] = next_open
        status['message'] = 'Market Closed - Weekend'
    else:
        if now < market_open:
            status['next_open'] = market_open
            status['message'] = 'Market Opens Soon'
        else:
            # Market closed, opens next day
            next_open = (now + timedelta(days=1)).replace(hour=9, minute=15)
            status['next_open'] = next_open
            status['message'] = 'Market Closed'

    return status


def calculate_volatility(returns: pd.Series, periods: int = 252) -> float:
    """Calculate annualized volatility"""
    if len(returns) < 2:
        return 0.0
    return returns.std() * np.sqrt(periods)


def calculate_sharpe_ratio(returns: pd.Series, risk_free_rate: float = 0.06,
                          periods: int = 252) -> float:
    """Calculate Sharpe Ratio"""
    if len(returns) < 2:
        return 0.0

    excess_returns = returns - (risk_free_rate / periods)

    if excess_returns.std() == 0:
        return 0.0

    return (excess_returns.mean() / excess_returns.std()) * np.sqrt(periods)


def calculate_sortino_ratio(returns: pd.Series, risk_free_rate: float = 0.06,
                           periods: int = 252) -> float:
    """Calculate Sortino Ratio (uses downside deviation)"""
    if len(returns) < 2:
        return 0.0

    excess_returns = returns - (risk_free_rate / periods)
    downside_returns = excess_returns[excess_returns < 0]

    if len(downside_returns) == 0 or downside_returns.std() == 0:
        return 0.0

    return (excess_returns.mean() / downside_returns.std()) * np.sqrt(periods)


def calculate_max_drawdown(prices: pd.Series) -> float:
    """Calculate maximum drawdown percentage"""
    if len(prices) < 2:
        return 0.0

    cumulative = (1 + prices.pct_change()).cumprod()
    running_max = cumulative.expanding().max()
    drawdown = (cumulative - running_max) / running_max

    return drawdown.min() * 100


def calculate_beta(stock_returns: pd.Series, market_returns: pd.Series) -> float:
    """Calculate stock beta relative to market"""
    if len(stock_returns) < 2 or len(market_returns) < 2:
        return 1.0

    # Align the series
    combined = pd.concat([stock_returns, market_returns], axis=1).dropna()

    if len(combined) < 2:
        return 1.0

    covariance = combined.iloc[:, 0].cov(combined.iloc[:, 1])
    market_variance = combined.iloc[:, 1].var()

    if market_variance == 0:
        return 1.0

    return covariance / market_variance


def get_time_period_dates(period: str) -> Tuple[datetime, datetime]:
    """Get start and end dates for a time period"""
    end_date = datetime.now()

    if period == '1D':
        start_date = end_date - timedelta(days=1)
    elif period == '1W':
        start_date = end_date - timedelta(weeks=1)
    elif period == '1M':
        start_date = end_date - timedelta(days=30)
    elif period == '6M':
        start_date = end_date - timedelta(days=180)
    elif period == '1Y':
        start_date = end_date - timedelta(days=365)
    elif period == '3Y':
        start_date = end_date - timedelta(days=1095)
    elif period == 'ALL':
        start_date = end_date - timedelta(days=3650)  # 10 years
    else:
        start_date = end_date - timedelta(days=365)

    return start_date, end_date


def categorize_market_cap(market_cap: float) -> str:
    """Categorize market cap into Large/Mid/Small"""
    if pd.isna(market_cap) or market_cap == 0:
        return 'Unknown'

    # In Crores (Indian market)
    market_cap_cr = market_cap / 10000000

    if market_cap_cr >= 20000:
        return 'Large Cap'
    elif market_cap_cr >= 5000:
        return 'Mid Cap'
    else:
        return 'Small Cap'


def calculate_rsi(prices: pd.Series, period: int = 14) -> float:
    """Calculate Relative Strength Index"""
    if len(prices) < period + 1:
        return 50.0

    delta = prices.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()

    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))

    return rsi.iloc[-1] if not pd.isna(rsi.iloc[-1]) else 50.0


def calculate_moving_averages(prices: pd.Series) -> Dict[str, float]:
    """Calculate various moving averages"""
    return {
        'sma_20': prices.rolling(window=20).mean().iloc[-1] if len(prices) >= 20 else prices.mean(),
        'sma_50': prices.rolling(window=50).mean().iloc[-1] if len(prices) >= 50 else prices.mean(),
        'sma_200': prices.rolling(window=200).mean().iloc[-1] if len(prices) >= 200 else prices.mean(),
        'ema_12': prices.ewm(span=12).mean().iloc[-1] if len(prices) >= 12 else prices.mean(),
        'ema_26': prices.ewm(span=26).mean().iloc[-1] if len(prices) >= 26 else prices.mean()
    }


def calculate_macd(prices: pd.Series) -> Dict[str, float]:
    """Calculate MACD indicator"""
    if len(prices) < 26:
        return {'macd': 0.0, 'signal': 0.0, 'histogram': 0.0}

    ema_12 = prices.ewm(span=12).mean()
    ema_26 = prices.ewm(span=26).mean()
    macd_line = ema_12 - ema_26
    signal_line = macd_line.ewm(span=9).mean()
    histogram = macd_line - signal_line

    return {
        'macd': macd_line.iloc[-1],
        'signal': signal_line.iloc[-1],
        'histogram': histogram.iloc[-1]
    }


def assess_risk_level(volatility: float, beta: float = 1.0) -> str:
    """Assess risk level based on volatility and beta"""
    risk_score = (volatility * 0.6) + (abs(beta - 1) * 40 * 0.4)

    if risk_score < 15:
        return 'Low'
    elif risk_score < 25:
        return 'Moderate'
    elif risk_score < 35:
        return 'High'
    else:
        return 'Very High'


def generate_health_score_breakdown(fundamentals: Dict, technicals: Dict,
                                    valuation: Dict) -> Dict:
    """Generate detailed health score breakdown"""
    score_components = {
        'fundamentals': 0,
        'growth': 0,
        'valuation': 0,
        'profitability': 0,
        'risk': 0,
        'momentum': 0
    }

    # Fundamentals Score (30%)
    fund_score = 0
    if fundamentals.get('roe', 0) > 15:
        fund_score += 10
    elif fundamentals.get('roe', 0) > 10:
        fund_score += 7

    if fundamentals.get('roce', 0) > 15:
        fund_score += 10
    elif fundamentals.get('roce', 0) > 10:
        fund_score += 7

    if fundamentals.get('debt_to_equity', 999) < 1:
        fund_score += 10
    elif fundamentals.get('debt_to_equity', 999) < 2:
        fund_score += 5

    score_components['fundamentals'] = min(fund_score, 30)

    # Growth Score (20%)
    growth_score = 0
    if fundamentals.get('revenue_growth', 0) > 15:
        growth_score += 10
    elif fundamentals.get('revenue_growth', 0) > 10:
        growth_score += 7

    if fundamentals.get('profit_growth', 0) > 15:
        growth_score += 10
    elif fundamentals.get('profit_growth', 0) > 10:
        growth_score += 7

    score_components['growth'] = min(growth_score, 20)

    # Valuation Score (15%)
    val_score = 15  # Start with full score
    if valuation.get('pe_ratio', 0) > 30:
        val_score -= 5
    if valuation.get('pb_ratio', 0) > 5:
        val_score -= 5

    score_components['valuation'] = max(val_score, 0)

    # Profitability Score (15%)
    prof_score = 0
    if fundamentals.get('roe', 0) > 15:
        prof_score += 8
    elif fundamentals.get('roe', 0) > 10:
        prof_score += 5

    if fundamentals.get('profit_margin', 0) > 10:
        prof_score += 7
    elif fundamentals.get('profit_margin', 0) > 5:
        prof_score += 4

    score_components['profitability'] = min(prof_score, 15)

    # Risk Score (10%)
    risk_score = 10
    if technicals.get('volatility', 0) > 35:
        risk_score -= 5
    if fundamentals.get('debt_to_equity', 0) > 2:
        risk_score -= 3

    score_components['risk'] = max(risk_score, 0)

    # Momentum Score (10%)
    mom_score = 0
    if technicals.get('rsi', 50) > 50 and technicals.get('rsi', 50) < 70:
        mom_score += 5

    if technicals.get('macd_histogram', 0) > 0:
        mom_score += 5

    score_components['momentum'] = mom_score

    total_score = sum(score_components.values())

    return {
        'total_score': total_score,
        'components': score_components,
        'rating': get_rating_from_score(total_score)
    }


def get_rating_from_score(score: float) -> str:
    """Convert score to rating"""
    if score >= 75:
        return 'Strong'
    elif score >= 60:
        return 'Good'
    elif score >= 40:
        return 'Moderate'
    else:
        return 'Needs Review'


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Safely divide two numbers"""
    if pd.isna(numerator) or pd.isna(denominator) or denominator == 0:
        return default
    return numerator / denominator


def interpolate_missing_dates(df: pd.DataFrame, date_column: str = 'Date') -> pd.DataFrame:
    """Fill missing dates in time series data"""
    if df.empty:
        return df

    df[date_column] = pd.to_datetime(df[date_column])
    df = df.set_index(date_column)
    df = df.asfreq('D', method='ffill')
    df = df.reset_index()

    return df


def validate_stock_symbol(symbol: str) -> bool:
    """Validate if stock symbol exists"""
    try:
        ticker = yf.Ticker(normalize_symbol(symbol))
        info = ticker.info
        return 'symbol' in info or 'shortName' in info
    except:
        return False


def chunk_list(lst: List, chunk_size: int) -> List[List]:
    """Split list into chunks"""
    return [lst[i:i + chunk_size] for i in range(0, len(lst), chunk_size)]


def get_business_days_between(start_date: datetime, end_date: datetime) -> int:
    """Calculate number of business days between two dates"""
    return len(pd.bdate_range(start_date, end_date))


def format_large_number(num: float) -> str:
    """Format large numbers with suffixes"""
    if pd.isna(num):
        return 'N/A'

    abs_num = abs(num)
    sign = '-' if num < 0 else ''

    if abs_num >= 1e7:  # Crores
        return f"{sign}{abs_num/1e7:.2f}Cr"
    elif abs_num >= 1e5:  # Lakhs
        return f"{sign}{abs_num/1e5:.2f}L"
    elif abs_num >= 1e3:  # Thousands
        return f"{sign}{abs_num/1e3:.2f}K"
    else:
        return f"{sign}{abs_num:.2f}"
