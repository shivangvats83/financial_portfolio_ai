"""
Market Data Service
Handles fetching and processing market data from various sources
"""

import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import time
from pathlib import Path
from utils.helpers import normalize_symbol, calculate_rsi, calculate_moving_averages, calculate_macd


class MarketDataService:
    """Service for fetching and managing market data"""

    def __init__(self, cache_duration: int = 300):
        """
        Initialize market data service

        Args:
            cache_duration: Cache duration in seconds (default 5 minutes)
        """
        self.cache = {}
        self.cache_duration = cache_duration
        self.cache_timestamps = {}

    def _is_cache_valid(self, key: str) -> bool:
        """Check if cached data is still valid"""
        if key not in self.cache_timestamps:
            return False

        elapsed = time.time() - self.cache_timestamps[key]
        return elapsed < self.cache_duration

    def _get_from_cache(self, key: str):
        """Get data from cache if valid"""
        if self._is_cache_valid(key):
            return self.cache.get(key)
        return None

    def _set_cache(self, key: str, data):
        """Set data in cache"""
        self.cache[key] = data
        self.cache_timestamps[key] = time.time()

    def get_company_names(self, symbols):
        """Resolve company names from existing profiles, local data, or one Yahoo quote batch."""
        names = {}
        catalog = Path(__file__).resolve().parents[1] / "data/raw/ai_insights/tcs.csv"
        try:
            rows = pd.read_csv(catalog, usecols=["NSE Symbol", "Company"]).dropna()
            local_names = dict(zip(rows["NSE Symbol"] + ".NS", rows["Company"]))
        except (OSError, ValueError):
            local_names = {}
        missing = []
        for symbol in symbols:
            name = self.cache.get(f"stock_info_{symbol}", {}).get("name")
            if name and name != symbol:
                names[symbol] = name
            elif symbol in local_names:
                names[symbol] = local_names[symbol]
            else:
                missing.append(symbol)
        if missing:
            from yfinance.data import YfData

            try:
                response = YfData().get_raw_json(
                    "https://query1.finance.yahoo.com/v7/finance/quote",
                    params={"symbols": ",".join(missing), "fields": "longName,shortName"}, timeout=4,
                )
                for quote in response.get("quoteResponse", {}).get("result", []):
                    symbol = quote.get("symbol")
                    name = quote.get("longName") or quote.get("shortName")
                    if symbol in missing and isinstance(name, str) and name.strip():
                        names[symbol] = name
            except Exception:
                # Tickers and navigation remain available when metadata cannot be fetched.
                pass
        return {symbol: names.get(symbol) for symbol in symbols}

    def get_stock_data(self, symbol: str, period: str = '1y',
                       interval: str = '1d') -> Optional[pd.DataFrame]:
        """
        Fetch stock historical data

        Args:
            symbol: Stock symbol
            period: Time period (1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, 10y, ytd, max)
            interval: Data interval (1m, 2m, 5m, 15m, 30m, 60m, 90m, 1h, 1d, 5d, 1wk, 1mo, 3mo)

        Returns:
            DataFrame with OHLCV data
        """
        cache_key = f"stock_data_{symbol}_{period}_{interval}"
        cached_data = self._get_from_cache(cache_key)

        if cached_data is not None:
            return cached_data

        try:
            symbol = normalize_symbol(symbol)
            ticker = yf.Ticker(symbol)
            df = ticker.history(period=period, interval=interval)

            if df.empty:
                return None

            df = df.reset_index()
            self._set_cache(cache_key, df)
            return df

        except Exception as e:
            print(f"Error fetching data for {symbol}: {str(e)}")
            return None

    def get_current_price(self, symbol: str) -> Optional[float]:
        """Get current stock price"""
        cache_key = f"current_price_{symbol}"
        cached_price = self._get_from_cache(cache_key)

        if cached_price is not None:
            return cached_price

        try:
            symbol = normalize_symbol(symbol)
            ticker = yf.Ticker(symbol)
            data = ticker.history(period='1d')

            if data.empty:
                return None

            price = data['Close'].iloc[-1]
            self._set_cache(cache_key, price)
            return price

        except Exception as e:
            print(f"Error fetching price for {symbol}: {str(e)}")
            return None

    def get_stock_info(self, symbol: str) -> Dict:
        """Get detailed stock information"""
        cache_key = f"stock_info_{symbol}"
        cached_info = self._get_from_cache(cache_key)

        if cached_info is not None:
            return cached_info

        try:
            symbol = normalize_symbol(symbol)
            ticker = yf.Ticker(symbol)
            info = ticker.info

            # Extract relevant information
            stock_info = {
                'symbol': symbol,
                'name': info.get('longName', info.get('shortName', symbol)),
                'sector': info.get('sector', 'Unknown'),
                'industry': info.get('industry', 'Unknown'),
                'market_cap': info.get('marketCap', 0),
                'pe_ratio': info.get('trailingPE', 0),
                'pb_ratio': info.get('priceToBook', 0),
                'dividend_yield': info.get('dividendYield', 0) * 100 if info.get('dividendYield') else 0,
                'eps': info.get('trailingEps', 0),
                'beta': info.get('beta', 1.0),
                '52w_high': info.get('fiftyTwoWeekHigh', 0),
                '52w_low': info.get('fiftyTwoWeekLow', 0),
                'avg_volume': info.get('averageVolume', 0),
                'description': info.get('longBusinessSummary', ''),
                'website': info.get('website', ''),
                'employees': info.get('fullTimeEmployees', 0)
            }

            self._set_cache(cache_key, stock_info)
            return stock_info

        except Exception as e:
            print(f"Error fetching info for {symbol}: {str(e)}")
            return {
                'symbol': symbol,
                'name': symbol,
                'sector': 'Unknown',
                'industry': 'Unknown',
                'market_cap': 0,
                'pe_ratio': 0,
                'pb_ratio': 0,
                'dividend_yield': 0,
                'eps': 0,
                'beta': 1.0,
                '52w_high': 0,
                '52w_low': 0,
                'avg_volume': 0,
                'description': 'Data unavailable',
                'website': '',
                'employees': 0
            }

    def get_fundamental_metrics(self, symbol: str) -> Dict:
        """Get fundamental metrics for a stock"""
        try:
            symbol = normalize_symbol(symbol)
            ticker = yf.Ticker(symbol)
            info = ticker.info

            metrics = {
                'roe': info.get('returnOnEquity', 0) * 100 if info.get('returnOnEquity') else 0,
                'roce': 0,  # Not directly available in yfinance
                'debt_to_equity': info.get('debtToEquity', 0) / 100 if info.get('debtToEquity') else 0,
                'current_ratio': info.get('currentRatio', 0),
                'quick_ratio': info.get('quickRatio', 0),
                'revenue_growth': info.get('revenueGrowth', 0) * 100 if info.get('revenueGrowth') else 0,
                'earnings_growth': info.get('earningsGrowth', 0) * 100 if info.get('earningsGrowth') else 0,
                'profit_margin': info.get('profitMargins', 0) * 100 if info.get('profitMargins') else 0,
                'operating_margin': info.get('operatingMargins', 0) * 100 if info.get('operatingMargins') else 0,
                'peg_ratio': info.get('pegRatio', 0),
                'price_to_sales': info.get('priceToSalesTrailing12Months', 0),
                'book_value': info.get('bookValue', 0),
                'dividend_rate': info.get('dividendRate', 0),
                'payout_ratio': info.get('payoutRatio', 0) * 100 if info.get('payoutRatio') else 0
            }

            return metrics

        except Exception as e:
            print(f"Error fetching fundamentals for {symbol}: {str(e)}")
            return {key: 0 for key in ['roe', 'roce', 'debt_to_equity', 'current_ratio',
                                       'quick_ratio', 'revenue_growth', 'earnings_growth',
                                       'profit_margin', 'operating_margin', 'peg_ratio',
                                       'price_to_sales', 'book_value', 'dividend_rate',
                                       'payout_ratio']}

    def get_technical_indicators(self, symbol: str, period: str = '1y') -> Dict:
        """Calculate technical indicators for a stock"""
        df = self.get_stock_data(symbol, period=period)

        if df is None or df.empty:
            return {
                'rsi': 50.0,
                'macd': 0.0,
                'signal': 0.0,
                'macd_histogram': 0.0,
                'sma_20': 0.0,
                'sma_50': 0.0,
                'sma_200': 0.0,
                'ema_12': 0.0,
                'ema_26': 0.0,
                'current_price': 0.0,
                'volatility': 0.0
            }

        prices = df['Close']

        # Calculate indicators
        rsi = calculate_rsi(prices)
        macd_data = calculate_macd(prices)
        ma_data = calculate_moving_averages(prices)

        # Calculate volatility
        returns = prices.pct_change().dropna()
        volatility = returns.std() * np.sqrt(252) * 100  # Annualized

        return {
            'rsi': rsi,
            'macd': macd_data['macd'],
            'signal': macd_data['signal'],
            'macd_histogram': macd_data['histogram'],
            'sma_20': ma_data['sma_20'],
            'sma_50': ma_data['sma_50'],
            'sma_200': ma_data['sma_200'],
            'ema_12': ma_data['ema_12'],
            'ema_26': ma_data['ema_26'],
            'current_price': prices.iloc[-1],
            'volatility': volatility
        }

    def get_stock_returns(self, symbol: str, period: str = '1y') -> Dict:
        """Calculate returns over various periods"""
        df = self.get_stock_data(symbol, period='2y')  # Get extra data for all calculations

        if df is None or df.empty:
            return {
                '1d': 0.0,
                '1w': 0.0,
                '1m': 0.0,
                '6m': 0.0,
                '1y': 0.0
            }

        current_price = df['Close'].iloc[-1]

        returns = {}

        # 1 Day
        if len(df) >= 2:
            prev_price = df['Close'].iloc[-2]
            returns['1d'] = ((current_price - prev_price) / prev_price) * 100
        else:
            returns['1d'] = 0.0

        # 1 Week (5 trading days)
        if len(df) >= 6:
            week_ago_price = df['Close'].iloc[-6]
            returns['1w'] = ((current_price - week_ago_price) / week_ago_price) * 100
        else:
            returns['1w'] = 0.0

        # 1 Month (21 trading days)
        if len(df) >= 22:
            month_ago_price = df['Close'].iloc[-22]
            returns['1m'] = ((current_price - month_ago_price) / month_ago_price) * 100
        else:
            returns['1m'] = 0.0

        # 6 Months
        if len(df) >= 126:
            six_month_ago_price = df['Close'].iloc[-126]
            returns['6m'] = ((current_price - six_month_ago_price) / six_month_ago_price) * 100
        else:
            returns['6m'] = 0.0

        # 1 Year
        if len(df) >= 252:
            year_ago_price = df['Close'].iloc[-252]
            returns['1y'] = ((current_price - year_ago_price) / year_ago_price) * 100
        else:
            returns['1y'] = 0.0

        return returns

    def get_multiple_stocks_data(self, symbols: List[str],
                                 period: str = '1y') -> Dict[str, pd.DataFrame]:
        """Fetch data for multiple stocks"""
        data = {}

        for symbol in symbols:
            df = self.get_stock_data(symbol, period=period)
            if df is not None and not df.empty:
                data[symbol] = df

        return data

    def get_benchmark_data(self, benchmark: str = '^NSEI',
                          period: str = '1y') -> Optional[pd.DataFrame]:
        """
        Get benchmark index data

        Args:
            benchmark: Benchmark symbol (^NSEI for NIFTY 50, ^BSESN for SENSEX)
            period: Time period
        """
        return self.get_stock_data(benchmark, period=period)

    def calculate_correlation_matrix(self, symbols: List[str],
                                    period: str = '1y') -> pd.DataFrame:
        """Calculate correlation matrix for multiple stocks"""
        data = self.get_multiple_stocks_data(symbols, period=period)

        if not data:
            return pd.DataFrame()

        # Extract close prices
        prices_dict = {}
        for symbol, df in data.items():
            if not df.empty:
                prices_dict[symbol] = df.set_index('Date')['Close']

        if not prices_dict:
            return pd.DataFrame()

        # Create combined DataFrame
        prices_df = pd.DataFrame(prices_dict)

        # Calculate returns
        returns_df = prices_df.pct_change().dropna()

        # Calculate correlation
        correlation_matrix = returns_df.corr()

        return correlation_matrix

    def get_sector_stocks(self, sector: str) -> List[str]:
        """Get list of stocks in a sector (simplified implementation)"""
        # This is a simplified mapping. In production, use a proper database
        sector_stocks = {
            'IT': ['TCS.NS', 'INFY.NS', 'WIPRO.NS', 'HCLTECH.NS', 'TECHM.NS'],
            'Banking': ['HDFCBANK.NS', 'ICICIBANK.NS', 'SBIN.NS', 'AXISBANK.NS', 'KOTAKBANK.NS'],
            'Financial Services': ['BAJFINANCE.NS', 'HDFC.NS', 'BAJAJFINSV.NS'],
            'Healthcare': ['SUNPHARMA.NS', 'DRREDDY.NS', 'CIPLA.NS', 'DIVISLAB.NS'],
            'FMCG': ['ITC.NS', 'HINDUNILVR.NS', 'NESTLEIND.NS', 'BRITANNIA.NS'],
            'Energy': ['RELIANCE.NS', 'ONGC.NS', 'BPCL.NS', 'IOC.NS'],
            'Auto': ['MARUTI.NS', 'TATAMOTORS.NS', 'M&M.NS', 'BAJAJ-AUTO.NS'],
            'Pharma': ['SUNPHARMA.NS', 'DRREDDY.NS', 'CIPLA.NS', 'AUROPHARMA.NS'],
            'Manufacturing': ['LT.NS', 'BHARTIARTL.NS', 'ULTRACEMCO.NS'],
            'Infrastructure': ['LT.NS', 'ADANIPORTS.NS']
        }

        return sector_stocks.get(sector, [])

    def get_demo_data(self, symbol: str) -> Dict:
        """
        Get demo/synthetic data when live API is unavailable
        Clearly marked as demo data
        """
        return {
            'is_demo': True,
            'symbol': symbol,
            'name': f"{symbol} (DEMO DATA)",
            'current_price': np.random.uniform(1000, 3000),
            'change': np.random.uniform(-5, 5),
            'change_percent': np.random.uniform(-3, 3),
            'volume': np.random.randint(100000, 10000000),
            'market_cap': np.random.uniform(10000, 100000) * 10000000,
            'pe_ratio': np.random.uniform(15, 30),
            'pb_ratio': np.random.uniform(2, 5),
            'dividend_yield': np.random.uniform(0.5, 3),
            '52w_high': np.random.uniform(2500, 4000),
            '52w_low': np.random.uniform(800, 1500),
            'beta': np.random.uniform(0.8, 1.3),
            'sector': 'Demo Sector',
            'warning': '⚠️ DEMO DATA - Not real market data'
        }

    def clear_cache(self):
        """Clear all cached data"""
        self.cache = {}
        self.cache_timestamps = {}


# Create singleton instance
market_service = MarketDataService()


if __name__ == "__main__":
    # Test the service
    print("Testing Market Data Service...")

    service = MarketDataService()

    # Test single stock
    print("\nFetching TCS data...")
    data = service.get_stock_data("TCS.NS", period="1mo")
    if data is not None:
        print(f"✓ Fetched {len(data)} days of data")
        print(data.tail())

    # Test stock info
    print("\nFetching TCS info...")
    info = service.get_stock_info("TCS.NS")
    print(f"Name: {info['name']}")
    print(f"Sector: {info['sector']}")
    print(f"Market Cap: ₹{info['market_cap']/10000000:.2f} Cr")

    # Test current price
    print("\nFetching current price...")
    price = service.get_current_price("TCS.NS")
    print(f"Current Price: ₹{price:.2f}")

    print("\n✓ Market Data Service test complete!")
