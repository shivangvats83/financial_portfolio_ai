"""
Portfolio Optimizer
Uses PyPortfolioOpt for portfolio optimization
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
from pypfopt import EfficientFrontier, risk_models, expected_returns
from pypfopt.discrete_allocation import DiscreteAllocation
from services.market_data import market_service


class PortfolioOptimizer:
    """Portfolio optimization using Modern Portfolio Theory"""

    def __init__(self):
        self.efficient_frontier = None
        self.expected_returns = None
        self.cov_matrix = None

    def prepare_data(self, symbols: List[str], period: str = '3y') -> Tuple[pd.DataFrame, bool]:
        """Prepare price data for optimization"""
        prices_dict = {}

        for symbol in symbols:
            df = market_service.get_stock_data(symbol, period=period)
            if df is not None and not df.empty:
                prices_dict[symbol] = df.set_index('Date')['Close']

        if not prices_dict:
            return pd.DataFrame(), False

        prices_df = pd.DataFrame(prices_dict)
        prices_df = prices_df.dropna()

        return prices_df, True

    def optimize_portfolio(self, symbols: List[str],
                          objective: str = 'max_sharpe',
                          risk_free_rate: float = 0.06,
                          target_return: Optional[float] = None,
                          period: str = '3y') -> Dict:
        """
        Optimize portfolio allocation

        Args:
            symbols: List of stock symbols
            objective: 'max_sharpe', 'min_volatility', 'max_return', or 'efficient_risk'
            risk_free_rate: Risk-free rate (default 6% for India)
            target_return: Target return for efficient risk optimization
            period: Historical data period
        """
        # Get price data
        prices_df, success = self.prepare_data(symbols, period)

        if not success or prices_df.empty:
            return {
                'success': False,
                'error': 'Unable to fetch price data',
                'weights': {},
                'performance': {}
            }

        try:
            # Calculate expected returns and covariance matrix
            self.expected_returns = expected_returns.mean_historical_return(prices_df)
            self.cov_matrix = risk_models.sample_cov(prices_df)

            # Initialize efficient frontier
            ef = EfficientFrontier(self.expected_returns, self.cov_matrix)

            # Optimize based on objective
            if objective == 'max_sharpe':
                weights = ef.max_sharpe(risk_free_rate=risk_free_rate)
            elif objective == 'min_volatility':
                weights = ef.min_volatility()
            elif objective == 'max_return':
                # Maximum return subject to constraints
                weights = ef.max_sharpe(risk_free_rate=risk_free_rate)
            elif objective == 'efficient_risk' and target_return:
                weights = ef.efficient_return(target_return=target_return)
            else:
                weights = ef.max_sharpe(risk_free_rate=risk_free_rate)

            # Clean weights (remove very small allocations)
            cleaned_weights = ef.clean_weights()

            # Get performance
            performance = ef.portfolio_performance(
                verbose=False,
                risk_free_rate=risk_free_rate
            )

            return {
                'success': True,
                'weights': cleaned_weights,
                'performance': {
                    'expected_return': performance[0] * 100,
                    'volatility': performance[1] * 100,
                    'sharpe_ratio': performance[2]
                },
                'objective': objective
            }

        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'weights': {},
                'performance': {}
            }

    def get_efficient_frontier_points(self, symbols: List[str],
                                     num_points: int = 50,
                                     period: str = '3y') -> pd.DataFrame:
        """Generate efficient frontier curve"""
        prices_df, success = self.prepare_data(symbols, period)

        if not success:
            return pd.DataFrame()

        try:
            mu = expected_returns.mean_historical_return(prices_df)
            S = risk_models.sample_cov(prices_df)

            # Generate points along efficient frontier
            target_returns = np.linspace(mu.min(), mu.max(), num_points)
            frontier_volatility = []
            frontier_returns = []

            for target in target_returns:
                try:
                    ef = EfficientFrontier(mu, S)
                    ef.efficient_return(target_return=target)
                    ret, vol, _ = ef.portfolio_performance(verbose=False)
                    frontier_returns.append(ret * 100)
                    frontier_volatility.append(vol * 100)
                except:
                    continue

            return pd.DataFrame({
                'return': frontier_returns,
                'volatility': frontier_volatility
            })

        except Exception as e:
            print(f"Error generating frontier: {str(e)}")
            return pd.DataFrame()

    def compare_allocations(self, current_weights: Dict[str, float],
                          optimized_weights: Dict[str, float]) -> pd.DataFrame:
        """Compare current vs optimized allocations"""
        all_symbols = set(current_weights.keys()) | set(optimized_weights.keys())

        comparison_data = []
        for symbol in all_symbols:
            current = current_weights.get(symbol, 0.0)
            optimized = optimized_weights.get(symbol, 0.0)
            difference = optimized - current

            comparison_data.append({
                'symbol': symbol,
                'current_allocation': current * 100,
                'optimized_allocation': optimized * 100,
                'difference': difference * 100,
                'action': self._get_action_label(difference)
            })

        df = pd.DataFrame(comparison_data)
        df = df.sort_values('optimized_allocation', ascending=False)

        return df

    def _get_action_label(self, difference: float) -> str:
        """Get action label based on allocation difference"""
        if difference > 0.05:
            return 'Increase'
        elif difference < -0.05:
            return 'Decrease'
        else:
            return 'Hold'

    def optimize_by_risk_preference(self, symbols: List[str],
                                   risk_preference: str = 'moderate',
                                   period: str = '3y') -> Dict:
        """
        Optimize portfolio based on risk preference

        Args:
            symbols: List of stock symbols
            risk_preference: 'conservative', 'moderate', or 'aggressive'
            period: Historical data period
        """
        risk_free_rates = {
            'conservative': 0.07,  # Higher risk aversion
            'moderate': 0.06,
            'aggressive': 0.05  # Lower risk aversion
        }

        risk_free_rate = risk_free_rates.get(risk_preference, 0.06)

        if risk_preference == 'conservative':
            # Minimize volatility
            result = self.optimize_portfolio(symbols, objective='min_volatility',
                                           risk_free_rate=risk_free_rate, period=period)
        elif risk_preference == 'aggressive':
            # Maximize Sharpe with lower risk-free rate
            result = self.optimize_portfolio(symbols, objective='max_sharpe',
                                           risk_free_rate=risk_free_rate, period=period)
        else:
            # Balanced approach
            result = self.optimize_portfolio(symbols, objective='max_sharpe',
                                           risk_free_rate=risk_free_rate, period=period)

        result['risk_preference'] = risk_preference
        return result

    def suggest_rebalancing(self, current_portfolio: Dict[str, Dict],
                          total_value: float,
                          optimized_weights: Dict[str, float]) -> pd.DataFrame:
        """Suggest rebalancing actions"""
        suggestions = []

        for symbol, weight in optimized_weights.items():
            target_value = total_value * weight
            current_value = current_portfolio.get(symbol, {}).get('current_value', 0)
            difference = target_value - current_value

            if abs(difference) > total_value * 0.02:  # 2% threshold
                suggestions.append({
                    'symbol': symbol,
                    'current_value': current_value,
                    'target_value': target_value,
                    'difference': difference,
                    'action': 'Buy' if difference > 0 else 'Sell',
                    'amount': abs(difference)
                })

        df = pd.DataFrame(suggestions)
        if not df.empty:
            df = df.sort_values('amount', ascending=False)

        return df


# Create singleton instance
portfolio_optimizer = PortfolioOptimizer()


if __name__ == "__main__":
    print("Testing Portfolio Optimizer...")

    optimizer = PortfolioOptimizer()

    # Test symbols
    symbols = ['TCS.NS', 'INFY.NS', 'HDFCBANK.NS', 'RELIANCE.NS', 'ITC.NS']

    print(f"\nOptimizing portfolio with {len(symbols)} stocks...")

    # Test max Sharpe optimization
    result = optimizer.optimize_portfolio(symbols, objective='max_sharpe')

    if result['success']:
        print("\n✓ Optimization successful!")
        print("\nOptimized Weights:")
        for symbol, weight in result['weights'].items():
            if weight > 0:
                print(f"  {symbol}: {weight*100:.2f}%")

        print("\nExpected Performance:")
        print(f"  Return: {result['performance']['expected_return']:.2f}%")
        print(f"  Volatility: {result['performance']['volatility']:.2f}%")
        print(f"  Sharpe Ratio: {result['performance']['sharpe_ratio']:.2f}")
    else:
        print(f"✗ Optimization failed: {result['error']}")

    print("\n✓ Portfolio Optimizer test complete!")
