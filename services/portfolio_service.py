"""
Portfolio Service
Handles portfolio operations, calculations, and analytics
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
from datetime import datetime
from database.database import PortfolioDatabase
from services.market_data import market_service
from utils.helpers import (
    calculate_returns, calculate_volatility, calculate_sharpe_ratio,
    calculate_sortino_ratio, calculate_max_drawdown, calculate_beta
)


class PortfolioService:
    """Service for portfolio management and analysis"""

    def __init__(self):
        self.db = PortfolioDatabase()
        self.market_service = market_service

    def get_portfolio_summary(self, portfolio_id: Optional[int] = None) -> Dict:
        """Get comprehensive portfolio summary"""
        holdings_df = self.db.get_portfolio_holdings(portfolio_id)

        if holdings_df.empty:
            return {
                'total_invested': 0.0,
                'current_value': 0.0,
                'total_pnl': 0.0,
                'total_pnl_percent': 0.0,
                'num_holdings': 0,
                'best_performer': None,
                'worst_performer': None,
                'holdings': []
            }

        # Calculate current values for each holding
        holdings_data = []
        total_invested = 0.0
        total_current_value = 0.0

        for _, holding in holdings_df.iterrows():
            symbol = holding['symbol']
            quantity = holding['quantity']
            avg_price = holding['average_price']
            invested = quantity * avg_price

            # Get current price
            current_price = self.market_service.get_current_price(symbol)
            if current_price is None:
                current_price = avg_price  # Fallback

            current_value = quantity * current_price
            pnl = current_value - invested
            pnl_percent = (pnl / invested) * 100 if invested > 0 else 0

            holding_data = {
                'holding_id': holding['holding_id'],
                'symbol': symbol,
                'quantity': quantity,
                'average_price': avg_price,
                'current_price': current_price,
                'invested_value': invested,
                'current_value': current_value,
                'pnl': pnl,
                'pnl_percent': pnl_percent,
                'sector': holding.get('sector', 'Unknown')
            }

            holdings_data.append(holding_data)
            total_invested += invested
            total_current_value += current_value

        # Calculate overall P&L
        total_pnl = total_current_value - total_invested
        total_pnl_percent = (total_pnl / total_invested * 100) if total_invested > 0 else 0

        # Find best and worst performers
        if holdings_data:
            best = max(holdings_data, key=lambda x: x['pnl_percent'])
            worst = min(holdings_data, key=lambda x: x['pnl_percent'])
        else:
            best = worst = None

        return {
            'total_invested': total_invested,
            'current_value': total_current_value,
            'total_pnl': total_pnl,
            'total_pnl_percent': total_pnl_percent,
            'num_holdings': len(holdings_data),
            'best_performer': best,
            'worst_performer': worst,
            'holdings': holdings_data
        }

    def get_portfolio_allocation(self, portfolio_id: Optional[int] = None) -> pd.DataFrame:
        """Get portfolio allocation by sector and stock"""
        summary = self.get_portfolio_summary(portfolio_id)

        if not summary['holdings']:
            return pd.DataFrame()

        holdings = summary['holdings']
        total_value = summary['current_value']

        allocation_data = []
        for holding in holdings:
            allocation_data.append({
                'symbol': holding['symbol'],
                'sector': holding['sector'],
                'value': holding['current_value'],
                'allocation_percent': (holding['current_value'] / total_value * 100) if total_value > 0 else 0
            })

        return pd.DataFrame(allocation_data)

    def get_sector_allocation(self, portfolio_id: Optional[int] = None) -> pd.DataFrame:
        """Get portfolio allocation by sector"""
        allocation_df = self.get_portfolio_allocation(portfolio_id)

        if allocation_df.empty:
            return pd.DataFrame()

        sector_allocation = allocation_df.groupby('sector').agg({
            'value': 'sum',
            'allocation_percent': 'sum'
        }).reset_index()

        sector_allocation = sector_allocation.sort_values('allocation_percent', ascending=False)

        return sector_allocation

    def calculate_portfolio_returns(self, portfolio_id: Optional[int] = None,
                                   period: str = '1y') -> Dict:
        """Calculate portfolio returns over time"""
        holdings_df = self.db.get_portfolio_holdings(portfolio_id)

        if holdings_df.empty:
            return {
                'returns': pd.Series(),
                'cumulative_returns': 0.0,
                'period': period
            }

        # Get historical data for all holdings
        portfolio_values = None

        for _, holding in holdings_df.iterrows():
            symbol = holding['symbol']
            quantity = holding['quantity']

            hist_data = self.market_service.get_stock_data(symbol, period=period)

            if hist_data is None or hist_data.empty:
                continue

            # Calculate position value over time
            position_values = hist_data.set_index('Date')['Close'] * quantity

            if portfolio_values is None:
                portfolio_values = position_values
            else:
                portfolio_values = portfolio_values.add(position_values, fill_value=0)

        if portfolio_values is None or len(portfolio_values) == 0:
            return {
                'returns': pd.Series(),
                'cumulative_returns': 0.0,
                'period': period
            }

        # Calculate returns
        returns = portfolio_values.pct_change().dropna()
        cumulative_return = ((portfolio_values.iloc[-1] / portfolio_values.iloc[0]) - 1) * 100

        return {
            'returns': returns,
            'cumulative_returns': cumulative_return,
            'period': period,
            'values': portfolio_values
        }

    def calculate_portfolio_metrics(self, portfolio_id: Optional[int] = None) -> Dict:
        """Calculate advanced portfolio metrics"""
        returns_data = self.calculate_portfolio_returns(portfolio_id, period='1y')

        if returns_data['returns'].empty:
            return {
                'volatility': 0.0,
                'sharpe_ratio': 0.0,
                'sortino_ratio': 0.0,
                'max_drawdown': 0.0,
                'beta': 1.0,
                'var_95': 0.0,
                'cvar_95': 0.0
            }

        returns = returns_data['returns']
        values = returns_data['values']

        # Calculate metrics
        volatility = calculate_volatility(returns) * 100
        sharpe = calculate_sharpe_ratio(returns)
        sortino = calculate_sortino_ratio(returns)
        max_dd = calculate_max_drawdown(values)

        # Calculate beta against NIFTY 50
        benchmark_data = self.market_service.get_benchmark_data('^NSEI', period='1y')
        if benchmark_data is not None and not benchmark_data.empty:
            benchmark_returns = benchmark_data.set_index('Date')['Close'].pct_change().dropna()
            beta = calculate_beta(returns, benchmark_returns)
        else:
            beta = 1.0

        # Calculate VaR and CVaR
        var_95 = np.percentile(returns, 5) * 100 if len(returns) > 0 else 0
        cvar_95 = returns[returns <= np.percentile(returns, 5)].mean() * 100 if len(returns) > 0 else 0

        return {
            'volatility': volatility,
            'sharpe_ratio': sharpe,
            'sortino_ratio': sortino,
            'max_drawdown': max_dd,
            'beta': beta,
            'var_95': var_95,
            'cvar_95': cvar_95
        }

    def calculate_period_returns(self, portfolio_id: Optional[int] = None) -> Dict:
        """Calculate returns for different time periods"""
        holdings_df = self.db.get_portfolio_holdings(portfolio_id)

        if holdings_df.empty:
            return {
                '1d': 0.0,
                '1w': 0.0,
                '1m': 0.0,
                '6m': 0.0,
                '1y': 0.0
            }

        period_returns = {
            '1d': 0.0,
            '1w': 0.0,
            '1m': 0.0,
            '6m': 0.0,
            '1y': 0.0
        }

        total_invested = 0.0
        weighted_returns = {key: 0.0 for key in period_returns.keys()}

        for _, holding in holdings_df.iterrows():
            symbol = holding['symbol']
            quantity = holding['quantity']
            avg_price = holding['average_price']
            invested = quantity * avg_price

            stock_returns = self.market_service.get_stock_returns(symbol, period='2y')

            for period in period_returns.keys():
                weighted_returns[period] += stock_returns.get(period, 0) * invested

            total_invested += invested

        # Calculate weighted average returns
        if total_invested > 0:
            for period in period_returns.keys():
                period_returns[period] = weighted_returns[period] / total_invested

        return period_returns

    def get_correlation_matrix(self, portfolio_id: Optional[int] = None) -> pd.DataFrame:
        """Get correlation matrix for portfolio holdings"""
        holdings_df = self.db.get_portfolio_holdings(portfolio_id)

        if holdings_df.empty:
            return pd.DataFrame()

        symbols = holdings_df['symbol'].tolist()

        correlation_matrix = self.market_service.calculate_correlation_matrix(symbols, period='1y')

        return correlation_matrix

    def analyze_concentration_risk(self, portfolio_id: Optional[int] = None) -> Dict:
        """Analyze portfolio concentration risk"""
        allocation_df = self.get_portfolio_allocation(portfolio_id)

        if allocation_df.empty:
            return {
                'risk_level': 'Low',
                'top_holding_percent': 0.0,
                'top_3_holdings_percent': 0.0,
                'top_5_holdings_percent': 0.0,
                'herfindahl_index': 0.0,
                'warnings': []
            }

        allocation_df = allocation_df.sort_values('allocation_percent', ascending=False)

        top_holding = allocation_df.iloc[0]['allocation_percent']
        top_3 = allocation_df.head(3)['allocation_percent'].sum()
        top_5 = allocation_df.head(5)['allocation_percent'].sum() if len(allocation_df) >= 5 else top_3

        # Herfindahl Index (sum of squared allocation percentages)
        herfindahl = (allocation_df['allocation_percent'] ** 2).sum()

        warnings = []
        risk_level = 'Low'

        if top_holding > 40:
            warnings.append(f"Single holding accounts for {top_holding:.1f}% of portfolio")
            risk_level = 'High'
        elif top_holding > 30:
            warnings.append(f"Largest holding is {top_holding:.1f}% of portfolio")
            risk_level = 'Moderate'

        if top_3 > 70:
            warnings.append(f"Top 3 holdings account for {top_3:.1f}% of portfolio")
            if risk_level != 'High':
                risk_level = 'Moderate'

        return {
            'risk_level': risk_level,
            'top_holding_percent': top_holding,
            'top_3_holdings_percent': top_3,
            'top_5_holdings_percent': top_5,
            'herfindahl_index': herfindahl,
            'warnings': warnings
        }

    def compare_with_benchmark(self, portfolio_id: Optional[int] = None,
                              benchmark: str = '^NSEI',
                              period: str = '1y') -> Dict:
        """Compare portfolio performance with benchmark"""
        portfolio_returns = self.calculate_portfolio_returns(portfolio_id, period)
        benchmark_data = self.market_service.get_benchmark_data(benchmark, period)

        if portfolio_returns['returns'].empty or benchmark_data is None:
            return {
                'portfolio_return': 0.0,
                'benchmark_return': 0.0,
                'alpha': 0.0,
                'outperformance': False
            }

        portfolio_cumulative = portfolio_returns['cumulative_returns']

        # Calculate benchmark return
        benchmark_start = benchmark_data['Close'].iloc[0]
        benchmark_end = benchmark_data['Close'].iloc[-1]
        benchmark_return = ((benchmark_end - benchmark_start) / benchmark_start) * 100

        alpha = portfolio_cumulative - benchmark_return

        return {
            'portfolio_return': portfolio_cumulative,
            'benchmark_return': benchmark_return,
            'alpha': alpha,
            'outperformance': alpha > 0
        }

    def get_performance_attribution(self, portfolio_id: Optional[int] = None) -> pd.DataFrame:
        """Calculate performance attribution by stock"""
        summary = self.get_portfolio_summary(portfolio_id)

        if not summary['holdings']:
            return pd.DataFrame()

        holdings = summary['holdings']

        attribution_data = []
        for holding in holdings:
            contribution = holding['pnl']
            contribution_percent = (contribution / summary['total_invested'] * 100) if summary['total_invested'] > 0 else 0

            attribution_data.append({
                'symbol': holding['symbol'],
                'sector': holding['sector'],
                'pnl': holding['pnl'],
                'pnl_percent': holding['pnl_percent'],
                'contribution_to_portfolio': contribution_percent,
                'weight': (holding['current_value'] / summary['current_value'] * 100) if summary['current_value'] > 0 else 0
            })

        df = pd.DataFrame(attribution_data)
        df = df.sort_values('contribution_to_portfolio', ascending=False)

        return df


# Create singleton instance
portfolio_service = PortfolioService()


if __name__ == "__main__":
    print("Testing Portfolio Service...")

    service = PortfolioService()

    # Get portfolio summary
    print("\nPortfolio Summary:")
    summary = service.get_portfolio_summary()
    print(f"Total Invested: ₹{summary['total_invested']:,.2f}")
    print(f"Current Value: ₹{summary['current_value']:,.2f}")
    print(f"Total P&L: ₹{summary['total_pnl']:,.2f} ({summary['total_pnl_percent']:.2f}%)")
    print(f"Number of Holdings: {summary['num_holdings']}")

    # Get metrics
    print("\nPortfolio Metrics:")
    metrics = service.calculate_portfolio_metrics()
    print(f"Volatility: {metrics['volatility']:.2f}%")
    print(f"Sharpe Ratio: {metrics['sharpe_ratio']:.2f}")
    print(f"Max Drawdown: {metrics['max_drawdown']:.2f}%")

    print("\n✓ Portfolio Service test complete!")
