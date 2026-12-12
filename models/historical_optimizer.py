"""Historical allocation diagnostics and constrained minimum variance."""

from zipfile import BadZipFile

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from models.historical_insights import FILES, RAW, load_history


SECTORS = {"RELIANCE": "Energy", "TCS": "IT", "INFY": "IT", "HDFCBANK": "Banking", "SBIN": "Banking"}
MIN_FIT = 60
MIN_TEST = 20
TOLERANCE = 1e-7


class OptimizerError(ValueError):
    """An input, history, or solver problem that can be shown to the user."""


def parse_holdings(rows, percentages):
    merged = {}
    for index, (ticker, amount) in enumerate(rows, start=1):
        symbol = "" if pd.isna(ticker) else str(ticker).strip().upper().removesuffix(".NS")
        if not symbol and pd.isna(amount):
            continue
        if symbol not in FILES:
            raise OptimizerError(f"Row {index}: {symbol + ' is unsupported' if symbol else 'enter a ticker'}. "
                                 f"Supported tickers are {', '.join(FILES)}.")
        try:
            amount = float(amount)
        except (TypeError, ValueError) as exc:
            raise OptimizerError(f"Row {index}: enter a numeric value for {symbol}.") from exc
        if not np.isfinite(amount) or amount <= 0:
            raise OptimizerError(f"Row {index}: enter a positive, finite value for {symbol}.")
        merged[symbol] = merged.get(symbol, 0.0) + amount
    total = sum(merged.values())
    if not np.isfinite(total) or total <= 0:
        raise OptimizerError("Enter at least one holding with a positive value.")
    if percentages and abs(total - 100) > 0.010000001:
        raise OptimizerError(f"Entered weights total {total:g}%. They must sum to 100% (within 0.01 percentage points).")
    return pd.Series(merged, dtype=float) / total, None if percentages else total


def sector_weights(weights):
    return weights.groupby([SECTORS[symbol] for symbol in weights.index]).sum().sort_values(ascending=False)


def breaches(weights, stock_cap, sector_cap):
    checks = [("Stock", weights, stock_cap)]
    if sector_cap is not None:
        checks.append(("Sector", sector_weights(weights), sector_cap))
    return [(kind, name, weight, cap) for kind, allocation, cap in checks
            for name, weight in allocation.items() if weight > cap + TOLERANCE]


def align_returns(closes):
    """Keep a common observed date grid and leave missing prices as gaps."""
    prices = pd.concat(closes, axis=1).sort_index()
    first = max(series.first_valid_index() for series in closes.values())
    last = min(series.last_valid_index() for series in closes.values())
    prices = prices.loc[first:last]
    returns = prices.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).dropna()
    return returns, max(0, len(prices) - 1 - len(returns))


def portfolio_returns(symbols, directory=RAW):
    closes = {}
    problems = []
    for symbol in symbols:
        if symbol not in FILES:
            problems.append(f"{symbol}: unsupported ticker")
            continue
        try:
            history, _, reason = load_history(symbol, directory)
        except (OSError, ValueError, BadZipFile) as exc:
            problems.append(f"{symbol}: {exc}")
            continue
        if history is None:
            problems.append(f"{symbol}: {reason}")
            continue
        close = history.Close
        count = int(close.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).count())
        if count < MIN_FIT + MIN_TEST:
            problems.append(f"{symbol}: {count} usable daily returns. At least {MIN_FIT + MIN_TEST} are required.")
            continue
        closes[symbol] = close
    if problems:
        raise OptimizerError("Every holding needs usable history. " + " ".join(problems))
    aligned, skipped = align_returns(closes)
    if len(aligned) < MIN_FIT + MIN_TEST:
        raise OptimizerError(
            f"{', '.join(symbols)} have only {len(aligned)} shared daily returns. "
            f"At least {MIN_FIT + MIN_TEST} are required for a fit and a held-out period."
        )
    return aligned, skipped


def minimum_variance(fit, stock_cap, sector_cap):
    """Solve the long-only problem inside the supplied concentration limits."""
    if not 0 < stock_cap <= 1 or (sector_cap is not None and not 0 < sector_cap <= 1):
        raise OptimizerError("Stock and sector limits must be above 0% and at most 100%.")
    groups = {}
    for index, symbol in enumerate(fit.columns):
        groups.setdefault(SECTORS[symbol], []).append(index)
    if len(fit.columns) * stock_cap < 1 - TOLERANCE:
        raise OptimizerError(
            f"{len(fit.columns)} holdings × {stock_cap:.2%} per stock permits only "
            f"{len(fit.columns) * stock_cap:.2%}. The limits must allow a total of 100%."
        )
    capacity = {name: min(len(indices) * stock_cap, sector_cap if sector_cap is not None else 1.0)
                for name, indices in groups.items()}
    total_capacity = sum(capacity.values())
    if total_capacity < 1 - TOLERANCE:
        details = ", ".join(f"{name} {limit:.2%}" for name, limit in capacity.items())
        raise OptimizerError(f"Combined stock and sector limits allow only {total_capacity:.2%} ({details}). "
                             "The limits must allow a total of 100%.")
    initial = np.zeros(len(fit.columns))
    for name, indices in groups.items():
        initial[indices] = capacity[name] / (total_capacity * len(indices))

    covariance = fit.cov().to_numpy() * 252
    constraints = [{"type": "eq", "fun": lambda weights: weights.sum() - 1,
                    "jac": lambda weights: np.ones_like(weights)}]
    if sector_cap is not None:
        matrix = np.array([[int(index in indices) for index in range(len(fit.columns))]
                           for indices in groups.values()])
        constraints.append({"type": "ineq", "fun": lambda weights: sector_cap - matrix @ weights,
                            "jac": lambda weights: -matrix})

    try:
        result = minimize(lambda weights: weights @ covariance @ weights, initial,
                          jac=lambda weights: 2 * covariance @ weights, method="SLSQP",
                          bounds=[(0.0, stock_cap)] * len(initial), constraints=constraints,
                          options={"ftol": 1e-12, "maxiter": 300})
    except (RuntimeError, ValueError, FloatingPointError, np.linalg.LinAlgError) as exc:
        raise OptimizerError("The solver could not calculate a constrained allocation.") from exc
    if not result.success:
        raise OptimizerError(f"The solver did not converge ({result.message}).")
    weights = pd.Series(result.x, index=fit.columns)
    if (not np.isfinite(weights).all() or abs(weights.sum() - 1) > TOLERANCE
            or (weights < -TOLERANCE).any() or breaches(weights, stock_cap, sector_cap)):
        raise OptimizerError("The solver returned weights outside the selected limits.")
    return weights


def compare_allocations(current, returns, stock_cap, sector_cap):
    """Fit on older observations, evaluate all fixed weights on the same later dates."""
    boundary = min(max(int(len(returns) * .75), MIN_FIT), len(returns) - MIN_TEST)
    fit, test = returns.iloc[:boundary], returns.iloc[boundary:]
    weights = {
        "Current Allocation": current,
        "Equal Weight": pd.Series(1 / len(current), index=current.index),
    }
    issue = None
    try:
        weights["Lower Historical Volatility"] = minimum_variance(fit, stock_cap, sector_cap)
    except OptimizerError as exc:
        issue = str(exc)
    scenarios = {}
    for name, allocation in weights.items():
        scenarios[name] = {
            "weights": allocation,
            "volatility": float(test.mul(allocation, axis=1).sum(axis=1).std() * np.sqrt(252)),
            "turnover": float((allocation - current).abs().sum() / 2),
            "breaches": breaches(allocation, stock_cap, sector_cap),
        }
    correlations = test.corr()
    pairs = [(left, right, float(correlations.loc[left, right])) for i, left in enumerate(current.index)
             for right in current.index[i + 1:] if pd.notna(correlations.loc[left, right])]
    return {
        "scenarios": scenarios, "issue": issue, "correlations": correlations,
        "strongest_pair": max(pairs, key=lambda item: item[2]) if pairs else None,
        "fit_range": (fit.index[0].date(), fit.index[-1].date(), len(fit)),
        "test_range": (test.index[0].date(), test.index[-1].date(), len(test)),
    }


def explanatory_cards(current, result, stock_cap, sector_cap):
    largest = current.idxmax()
    flagged = breaches(current, stock_cap, sector_cap)
    review = [f"{largest} is the largest holding at {current[largest]:.1%}."]
    if flagged:
        review.insert(0, " ".join(
            f"{name} has a {weight:.1%} {kind.lower()} weight, above your {limit:.1%} limit."
            for kind, name, weight, limit in flagged
        ))
    avoid = ["Avoid treating historical volatility as a forecast. All allocations were measured on the same held-out dates."]
    if pair := result["strongest_pair"]:
        left, right, correlation = pair
        if correlation > 0:
            avoid.insert(0, f"Avoid assuming {left} and {right} diversify independently. Their held-out return correlation was {correlation:.2f}.")
    scenarios = result["scenarios"]
    if optimized := scenarios.get("Lower Historical Volatility"):
        before = scenarios["Current Allocation"]["volatility"]
        after = optimized["volatility"]
        tradeoff = [
            f"The constrained scenario changes held-out volatility from {before:.2%} to {after:.2%} "
            f"and moves {optimized['turnover']:.1%} of portfolio value in the simulation."
        ]
        if after >= before:
            tradeoff.append(f"The fitted allocation did not reduce held-out volatility ({after:.2%} versus {before:.2%}).")
    else:
        tradeoff = ["The constrained scenario is unavailable. The current and equal-weight results can still be compared."]
    return {"Review": review, "Avoid": avoid, "Trade-off": tradeoff}
