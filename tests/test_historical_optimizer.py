from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import numpy as np
import pandas as pd

from models import historical_optimizer as optimizer
from services import research_ai


class HistoricalOptimizerTests(TestCase):
    def test_merge_value_and_percentage_inputs(self):
        weights, total = optimizer.parse_holdings(
            [("infy.ns", 20_000), ("INFY", 30_000), ("SBIN", 50_000), (None, None)], False,
        )
        self.assertEqual(total, 100_000)
        self.assertEqual(weights.to_dict(), {"INFY": .5, "SBIN": .5})
        weights, total = optimizer.parse_holdings([("INFY", 33.33), ("TCS", 33.33), ("SBIN", 33.33)], True)
        self.assertIsNone(total)
        self.assertAlmostEqual(weights.sum(), 1.0)

    def test_invalid_inputs(self):
        for rows, percent, message in (
            ([("UNKNOWN", 1)], False, "UNKNOWN is unsupported"),
            ([("INFY", -50)], False, "positive"),
            ([("INFY", float("inf"))], False, "finite"),
            ([("INFY", 55)], True, "must sum to 100%"),
            ([("", 10)], False, "enter a ticker"),
        ):
            with self.subTest(rows=rows), self.assertRaisesRegex(optimizer.OptimizerError, message):
                optimizer.parse_holdings(rows, percent)

    def test_missing_dates_are_not_filled_or_bridged(self):
        dates = pd.date_range("2024-01-01", periods=5)
        aligned, skipped = optimizer.align_returns({
            "INFY": pd.Series([100, 101, 102, 103, 104], index=dates),
            "SBIN": pd.Series([100, 101, 103, 104], index=dates[[0, 1, 3, 4]]),
        })
        self.assertEqual(list(aligned.index), list(dates[[1, 4]]))
        self.assertEqual(skipped, 2)

    def test_missing_and_unsupported_files_identify_every_holding(self):
        with TemporaryDirectory() as temp:
            with self.assertRaisesRegex(optimizer.OptimizerError, "MISSING: unsupported ticker.*TCS"):
                optimizer.portfolio_returns(["MISSING", "TCS"], Path(temp))

    def test_short_history_cannot_be_silently_excluded(self):
        dates = pd.date_range("2024-01-01", periods=60)
        history = pd.DataFrame({"Close": np.arange(100.0, 160.0)}, index=dates)
        with patch.object(optimizer, "load_history", return_value=(history, {}, None)):
            with self.assertRaisesRegex(optimizer.OptimizerError, "HDFCBANK: 59 usable daily returns"):
                optimizer.portfolio_returns(["HDFCBANK"])

    def setUp(self):
        dates = pd.date_range("2024-01-01", periods=120)
        self.returns = pd.DataFrame(
            np.random.default_rng(42).normal(size=(120, 3)) * [.01, .02, .03],
            index=dates, columns=["INFY", "TCS", "SBIN"],
        )
        self.current = pd.Series([.5, .3, .2], index=self.returns.columns)

    def test_constrained_weights_and_impossible_limits(self):
        fit = self.returns.iloc[:90]
        weights = optimizer.minimum_variance(fit, .6, .55)
        self.assertAlmostEqual(weights.sum(), 1.0)
        self.assertTrue((weights >= 0).all())
        self.assertFalse(optimizer.breaches(weights, .6, .55))
        with self.assertRaisesRegex(optimizer.OptimizerError, "per stock permits only"):
            optimizer.minimum_variance(fit, .30, None)
        with self.assertRaisesRegex(optimizer.OptimizerError, "sector limits allow only"):
            optimizer.minimum_variance(fit, .45, .50)

    def test_test_metrics_use_identical_later_dates(self):
        with patch.object(optimizer, "minimum_variance", wraps=optimizer.minimum_variance) as solver:
            result = optimizer.compare_allocations(self.current, self.returns, .6, .55)
        pd.testing.assert_frame_equal(solver.call_args.args[0], self.returns.iloc[:90])
        self.assertEqual(result["test_range"][0], self.returns.index[90].date())
        for scenario in result["scenarios"].values():
            expected = self.returns.iloc[90:].dot(scenario["weights"]).std() * np.sqrt(252)
            self.assertAlmostEqual(scenario["volatility"], expected)
        self.assertAlmostEqual(result["scenarios"]["Equal Weight"]["turnover"], 1 / 6)

    def test_solver_failure_preserves_comparison_and_rejects_bad_weights(self):
        with patch.object(optimizer, "minimize", return_value=SimpleNamespace(success=False, message="iteration limit")):
            result = optimizer.compare_allocations(self.current, self.returns, .6, .55)
        self.assertEqual(list(result["scenarios"]), ["Current Allocation", "Equal Weight"])
        self.assertIn("iteration limit", result["issue"])
        with patch.object(optimizer, "minimize", return_value=SimpleNamespace(success=True, x=[1, 0, 0])):
            with self.assertRaisesRegex(optimizer.OptimizerError, "outside the selected limits"):
                optimizer.minimum_variance(self.returns.iloc[:90], .6, .55)

    def test_optional_ai_can_only_select_calculated_statements(self):
        cards = {"Review": ["First calculation", "Second calculation"]}
        with patch.object(research_ai, "_api_key", return_value="test"), patch.object(
            research_ai, "_limited_request", return_value={"Review": 1, "new claim": "unsupported"},
        ):
            self.assertEqual(research_ai.prioritize_metric_cards(cards), {"Review": "Second calculation"})
        with patch.object(research_ai, "_api_key", return_value="test"), patch.object(
            research_ai, "_limited_request", return_value={"Review": 2},
        ):
            with self.assertRaisesRegex(research_ai.ResearchAIError, "invalid card selection"):
                research_ai.prioritize_metric_cards(cards)
