"""Train historical next-session return models from the local attachments."""

import argparse
import json
from pathlib import Path
from zipfile import BadZipFile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/ai_insights"
OUTPUT = ROOT / "data/processed/ai_insights"
FILES = {
    "RELIANCE": "RELIANCE.csv.csv", "TCS": "tcs.csv", "INFY": "INFY.csv",
    "HDFCBANK": "HDFCBANK_15m.csv", "SBIN": "SBIN.csv.zip",
}
OHLCV = ["Open", "High", "Low", "Close", "Volume"]
FEATURES = ["r1", "r5", "r20", "ma20_relative", "ma50_relative", "volatility", "volume_change"]
PROVENANCE = {
    "RELIANCE": "Kaggle-style NSE daily export. Close has no accompanying adjusted close or adjustment factors.",
    "INFY": "Supplied daily export with dividends and splits fields. Price adjustment policy is unverified.",
    "HDFCBANK": "Supplied 15-minute bars. Naive timestamps align to NSE hours when interpreted as UTC. Price adjustment is unverified.",
    "SBIN": "Supplied one-minute bars with epoch timestamps. Price adjustment is unverified.",
    "TCS": "Supplied file is a company directory.",
}


def load_history(symbol, directory):
    raw = pd.read_csv(directory / FILES[symbol])
    columns = {name.strip().lower(): name for name in raw.columns}
    date_col = next((columns[key] for key in ("date", "datetime", "timestamp") if key in columns), None)
    audit = {
        "file": FILES[symbol], "rows": len(raw), "columns": list(raw.columns),
        "missing": {col: int(count) for col, count in raw.isna().sum().items()},
        "duplicate_rows": int(raw.duplicated().sum()),
        "duplicate_timestamps": int(raw[date_col].duplicated().sum()) if date_col else None,
        "first": None, "last": None, "source": PROVENANCE[symbol],
    }
    if date_col is None or any(col.lower() not in columns for col in OHLCV):
        return None, audit, "Missing required date/time and OHLCV columns."
    if "symbol" in columns and not raw[columns["symbol"]].eq(symbol).all():
        return None, audit, "Unexpected ticker in the source rows."
    values = raw[[columns[col.lower()] for col in OHLCV]].apply(pd.to_numeric, errors="coerce")
    values.columns = OHLCV
    intraday = date_col.lower() == "timestamp"
    time = raw[date_col]
    if intraday:
        parsed = pd.to_datetime(time, unit="ms" if pd.api.types.is_numeric_dtype(time) else None,
                                errors="coerce", utc=True)
        dates = parsed.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    elif date_col.lower() == "datetime":
        dates = pd.to_datetime(time, errors="coerce", utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    else:
        dates = pd.to_datetime(time, format="%Y-%m-%d", errors="coerce")
    audit["invalid_dates"] = int(dates.isna().sum())
    audit["first"] = dates.min().isoformat() if dates.notna().any() else None
    audit["last"] = dates.max().isoformat() if dates.notna().any() else None
    invalid = (~np.isfinite(values).all(axis=1) | (values[OHLCV[:4]] <= 0).any(axis=1)
               | (values.Volume < 0) | (values.High < values[["Open", "Low", "Close"]].max(axis=1))
               | (values.Low > values[["Open", "High", "Close"]].min(axis=1)))
    audit["invalid_ohlcv_rows"] = int(invalid.sum())
    values.loc[invalid, OHLCV] = np.nan
    values.index = pd.DatetimeIndex(dates if intraday else dates.dt.normalize(), name="Date")
    audit["duplicates_removed"] = int(values.index[values.index.notna()].duplicated().sum())
    values = values[values.index.notna()]
    values = values[~values.index.duplicated(keep="first")].sort_index()
    if intraday:
        interval = 15 if symbol == "HDFCBANK" else 1
        expected = np.arange(9 * 60 + 15, 15 * 60 + 30, interval)
        sessions = []
        for day, bars in values.groupby(values.index.normalize()):
            minutes = bars.index.hour * 60 + bars.index.minute
            regular = bars[(minutes >= expected[0]) & (minutes <= expected[-1])]
            actual = regular.index.hour * 60 + regular.index.minute
            complete = (np.array_equal(actual, expected) and (regular.index.second == 0).all()
                        and regular.notna().to_numpy().all())
            sessions.append((day, regular.Open.iloc[0], regular.High.max(), regular.Low.min(),
                             regular.Close.iloc[-1], regular.Volume.sum()) if complete else (day, *([np.nan] * 5)))
        values = pd.DataFrame(sessions, columns=["Date", *OHLCV]).set_index("Date")
    audit["complete_sessions"] = int(values.Close.notna().sum())
    audit["invalid_or_incomplete_sessions"] = int(values.Close.isna().sum())
    if "prev close" in columns and not intraday:
        prior = pd.to_numeric(raw[columns["prev close"]], errors="coerce")
        compare = (prior - pd.to_numeric(raw[columns["close"]], errors="coerce").shift()).abs()
        audit["previous_close_disagreements"] = int((compare > 0.02).sum())
    return values, audit, None


def make_features(history):
    close = history.Close
    out = pd.DataFrame(index=history.index)
    for period in (1, 5, 20):
        out[f"r{period}"] = close.pct_change(period, fill_method=None)
    for period in (20, 50):
        out[f"MA{period}"] = close.rolling(period).mean()
        out[f"ma{period}_relative"] = out[f"MA{period}"] / close - 1
    out["volatility"] = out.r1.rolling(20).std()
    out["volume_change"] = history.Volume.pct_change(fill_method=None)
    out["target"] = (close.shift(-1) / close - 1) * 100
    out["target_date"] = history.index.to_series().shift(-1)
    return out.replace([np.inf, -np.inf], np.nan)


def split_periods(features):
    first = features.index[int(len(features) * .70)]
    second = features.index[int(len(features) * .85)]
    eligible = features.dropna(subset=[*FEATURES, "target", "target_date"])
    return (
        eligible[(eligible.index < first) & (eligible.target_date < first)],
        eligible[(eligible.index >= first) & (eligible.index < second) & (eligible.target_date < second)],
        eligible[eligible.index >= second],
    )


def score(actual, predicted):
    error = actual - predicted
    return {"mae": float(np.abs(error).mean()), "rmse": float(np.sqrt(np.square(error).mean()))}


def train_all(directory, output):
    from xgboost import XGBRegressor, __version__

    output.mkdir(parents=True, exist_ok=True)
    for symbol in FILES:
        for suffix in (".history.csv", ".test.csv", ".ubj"):
            (output / (symbol + suffix)).unlink(missing_ok=True)
        try:
            history, audit, issue = load_history(symbol, directory)
        except (OSError, ValueError, BadZipFile) as exc:
            history, audit, issue = None, {"file": FILES[symbol]}, str(exc)
        result = {"audit": audit, "issue": issue, "xgboost_version": __version__}
        if history is not None and not history.empty:
            features = make_features(history)
            history.join(features[["MA20", "MA50"]]).to_csv(output / (symbol + ".history.csv"))
            train, validation, test = split_periods(features)
            result["periods"] = {
                name: {"rows": len(frame), "start": str(frame.index[0].date()) if len(frame) else None,
                       "end": str(frame.target_date.iloc[-1].date()) if len(frame) else None}
                for name, frame in (("train", train), ("validation", validation), ("test", test))
            }
            if len(train) >= 60 and len(validation) >= 15 and len(test) >= 15:
                model = XGBRegressor(n_estimators=120, max_depth=2, learning_rate=.03, reg_lambda=10,
                                     objective="reg:squarederror", random_state=42, n_jobs=1, tree_method="hist")
                model.fit(train[FEATURES], train.target)
                prediction = model.predict(test[FEATURES])
                result["test"] = {"xgboost": score(test.target, prediction), "baseline": score(test.target, 0)}
                result["validation"] = score(validation.target, model.predict(validation[FEATURES]))
                model.save_model(output / (symbol + ".ubj"))
                pd.DataFrame({"Date": test.target_date, "Actual": test.target, "XGBoost": prediction,
                              "Baseline": 0}).to_csv(output / (symbol + ".test.csv"), index=False)
                latest = features.iloc[[-1]]
                if latest[FEATURES].notna().all(axis=None):
                    estimate = float(model.predict(latest[FEATURES])[0])
                    close = float(history.Close.iloc[-1])
                    result["forecast"] = {"date": str(latest.index[0].date()), "return": estimate,
                                          "close": close, "estimated_close": close * (1 + estimate / 100)}
            else:
                result["issue"] = "Insufficient complete history for a 50-session lookback and chronological evaluation."
        (output / (symbol + ".json")).write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(symbol, result.get("test") or result["issue"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=RAW)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    args = parser.parse_args()
    train_all(args.data_dir, args.output_dir)
