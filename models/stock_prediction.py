"""
Stock Prediction Model
ML-based stock prediction using XGBoost and Random Forest
Predicts return categories: NEGATIVE, NEUTRAL, POSITIVE
"""

import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split, TimeSeriesSplit
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix
from sklearn.preprocessing import StandardScaler
import xgboost as xgb
import pickle
import os
from typing import Dict, Tuple, Optional
from services.market_data import market_service


class StockPredictionModel:
    """ML model for stock price prediction"""

    def __init__(self):
        self.models = {
            'xgboost': None,
            'random_forest': None,
            'logistic': None
        }
        self.scaler = StandardScaler()
        self.feature_names = []
        self.is_trained = False

    def create_features(self, symbol: str, period: str = '2y') -> Optional[pd.DataFrame]:
        """Create features for ML model"""
        # Get historical data
        df = market_service.get_stock_data(symbol, period=period)

        if df is None or df.empty or len(df) < 50:
            return None

        df = df.copy()
        df = df.sort_values('Date')

        # Price-based features
        df['returns_1d'] = df['Close'].pct_change(1)
        df['returns_5d'] = df['Close'].pct_change(5)
        df['returns_10d'] = df['Close'].pct_change(10)
        df['returns_20d'] = df['Close'].pct_change(20)

        # Moving averages
        df['sma_5'] = df['Close'].rolling(window=5).mean()
        df['sma_10'] = df['Close'].rolling(window=10).mean()
        df['sma_20'] = df['Close'].rolling(window=20).mean()
        df['sma_50'] = df['Close'].rolling(window=50).mean()

        # Moving average ratios
        df['price_to_sma5'] = df['Close'] / df['sma_5']
        df['price_to_sma20'] = df['Close'] / df['sma_20']
        df['sma5_to_sma20'] = df['sma_5'] / df['sma_20']

        # Exponential moving averages
        df['ema_12'] = df['Close'].ewm(span=12).mean()
        df['ema_26'] = df['Close'].ewm(span=26).mean()

        # MACD
        df['macd'] = df['ema_12'] - df['ema_26']
        df['macd_signal'] = df['macd'].ewm(span=9).mean()
        df['macd_histogram'] = df['macd'] - df['macd_signal']

        # RSI
        delta = df['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        df['rsi'] = 100 - (100 / (1 + rs))

        # Bollinger Bands
        df['bb_middle'] = df['Close'].rolling(window=20).mean()
        df['bb_std'] = df['Close'].rolling(window=20).std()
        df['bb_upper'] = df['bb_middle'] + (df['bb_std'] * 2)
        df['bb_lower'] = df['bb_middle'] - (df['bb_std'] * 2)
        df['bb_position'] = (df['Close'] - df['bb_lower']) / (df['bb_upper'] - df['bb_lower'])

        # Volatility
        df['volatility_5d'] = df['returns_1d'].rolling(window=5).std()
        df['volatility_20d'] = df['returns_1d'].rolling(window=20).std()

        # Volume features
        df['volume_ratio'] = df['Volume'] / df['Volume'].rolling(window=20).mean()
        df['volume_change'] = df['Volume'].pct_change(1)

        # High-Low range
        df['hl_range'] = (df['High'] - df['Low']) / df['Close']
        df['oc_range'] = abs(df['Open'] - df['Close']) / df['Close']

        # Momentum
        df['momentum_5'] = df['Close'] - df['Close'].shift(5)
        df['momentum_10'] = df['Close'] - df['Close'].shift(10)

        # Target: Future returns (5 days ahead)
        df['future_returns'] = df['Close'].shift(-5).pct_change(5)

        # Create target categories
        df['target'] = pd.cut(df['future_returns'],
                             bins=[-np.inf, -0.02, 0.02, np.inf],
                             labels=['NEGATIVE', 'NEUTRAL', 'POSITIVE'])

        # Drop NaN values
        df = df.dropna()

        return df

    def prepare_training_data(self, symbols: list, period: str = '2y') -> Tuple[pd.DataFrame, pd.Series]:
        """Prepare training data from multiple symbols"""
        all_data = []

        for symbol in symbols:
            df = self.create_features(symbol, period)
            if df is not None and not df.empty:
                all_data.append(df)

        if not all_data:
            return pd.DataFrame(), pd.Series()

        combined_df = pd.concat(all_data, ignore_index=True)

        # Select feature columns
        feature_cols = [
            'returns_1d', 'returns_5d', 'returns_10d', 'returns_20d',
            'price_to_sma5', 'price_to_sma20', 'sma5_to_sma20',
            'macd', 'macd_signal', 'macd_histogram',
            'rsi', 'bb_position',
            'volatility_5d', 'volatility_20d',
            'volume_ratio', 'volume_change',
            'hl_range', 'oc_range',
            'momentum_5', 'momentum_10'
        ]

        self.feature_names = feature_cols

        X = combined_df[feature_cols]
        y = combined_df['target']

        return X, y

    def train_models(self, X: pd.DataFrame, y: pd.Series) -> Dict:
        """Train all models"""
        if X.empty or y.empty:
            return {'error': 'No training data available'}

        # Time series split to avoid data leakage
        tscv = TimeSeriesSplit(n_splits=5)

        # Scale features
        X_scaled = self.scaler.fit_transform(X)
        X_scaled = pd.DataFrame(X_scaled, columns=X.columns)

        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X_scaled, y, test_size=0.2, shuffle=False
        )

        results = {}

        # Train XGBoost
        print("Training XGBoost...")
        xgb_model = xgb.XGBClassifier(
            n_estimators=100,
            max_depth=5,
            learning_rate=0.1,
            random_state=42,
            eval_metric='mlogloss'
        )
        xgb_model.fit(X_train, y_train)
        self.models['xgboost'] = xgb_model

        y_pred_xgb = xgb_model.predict(X_test)
        results['xgboost'] = self._calculate_metrics(y_test, y_pred_xgb)

        # Train Random Forest
        print("Training Random Forest...")
        rf_model = RandomForestClassifier(
            n_estimators=100,
            max_depth=10,
            random_state=42,
            n_jobs=-1
        )
        rf_model.fit(X_train, y_train)
        self.models['random_forest'] = rf_model

        y_pred_rf = rf_model.predict(X_test)
        results['random_forest'] = self._calculate_metrics(y_test, y_pred_rf)

        # Train Logistic Regression
        print("Training Logistic Regression...")
        lr_model = LogisticRegression(
            max_iter=1000,
            random_state=42,
            multi_class='multinomial'
        )
        lr_model.fit(X_train, y_train)
        self.models['logistic'] = lr_model

        y_pred_lr = lr_model.predict(X_test)
        results['logistic'] = self._calculate_metrics(y_test, y_pred_lr)

        self.is_trained = True

        return results

    def _calculate_metrics(self, y_true, y_pred) -> Dict:
        """Calculate model performance metrics"""
        return {
            'accuracy': accuracy_score(y_true, y_pred),
            'precision': precision_score(y_true, y_pred, average='weighted', zero_division=0),
            'recall': recall_score(y_true, y_pred, average='weighted', zero_division=0),
            'f1_score': f1_score(y_true, y_pred, average='weighted', zero_division=0),
            'confusion_matrix': confusion_matrix(y_true, y_pred).tolist()
        }

    def predict(self, symbol: str, model_name: str = 'xgboost') -> Dict:
        """Predict stock movement"""
        if not self.is_trained:
            return {
                'prediction': 'NEUTRAL',
                'confidence': 0.33,
                'error': 'Model not trained'
            }

        if model_name not in self.models or self.models[model_name] is None:
            return {
                'prediction': 'NEUTRAL',
                'confidence': 0.33,
                'error': f'Model {model_name} not available'
            }

        # Create features
        df = self.create_features(symbol, period='1y')

        if df is None or df.empty:
            return {
                'prediction': 'NEUTRAL',
                'confidence': 0.33,
                'error': 'Unable to create features'
            }

        # Get latest data point
        X_latest = df[self.feature_names].iloc[-1:].copy()

        # Scale features
        X_scaled = self.scaler.transform(X_latest)

        # Predict
        model = self.models[model_name]
        prediction = model.predict(X_scaled)[0]
        probabilities = model.predict_proba(X_scaled)[0]

        confidence = probabilities.max()

        return {
            'prediction': prediction,
            'confidence': confidence,
            'probabilities': {
                'NEGATIVE': probabilities[0],
                'NEUTRAL': probabilities[1],
                'POSITIVE': probabilities[2]
            }
        }

    def get_feature_importance(self, model_name: str = 'xgboost') -> pd.DataFrame:
        """Get feature importance"""
        if not self.is_trained or self.models[model_name] is None:
            return pd.DataFrame()

        model = self.models[model_name]

        if hasattr(model, 'feature_importances_'):
            importances = model.feature_importances_
        else:
            return pd.DataFrame()

        importance_df = pd.DataFrame({
            'feature': self.feature_names,
            'importance': importances
        }).sort_values('importance', ascending=False)

        return importance_df

    def save_models(self, path: str = 'models/saved'):
        """Save trained models"""
        os.makedirs(path, exist_ok=True)

        for model_name, model in self.models.items():
            if model is not None:
                model_path = os.path.join(path, f'{model_name}.pkl')
                with open(model_path, 'wb') as f:
                    pickle.dump(model, f)

        # Save scaler
        scaler_path = os.path.join(path, 'scaler.pkl')
        with open(scaler_path, 'wb') as f:
            pickle.dump(self.scaler, f)

        # Save metadata
        metadata = {
            'feature_names': self.feature_names,
            'is_trained': self.is_trained
        }
        metadata_path = os.path.join(path, 'metadata.pkl')
        with open(metadata_path, 'wb') as f:
            pickle.dump(metadata, f)

    def load_models(self, path: str = 'models/saved'):
        """Load trained models"""
        try:
            for model_name in self.models.keys():
                model_path = os.path.join(path, f'{model_name}.pkl')
                if os.path.exists(model_path):
                    with open(model_path, 'rb') as f:
                        self.models[model_name] = pickle.load(f)

            # Load scaler
            scaler_path = os.path.join(path, 'scaler.pkl')
            if os.path.exists(scaler_path):
                with open(scaler_path, 'rb') as f:
                    self.scaler = pickle.load(f)

            # Load metadata
            metadata_path = os.path.join(path, 'metadata.pkl')
            if os.path.exists(metadata_path):
                with open(metadata_path, 'rb') as f:
                    metadata = pickle.load(f)
                    self.feature_names = metadata['feature_names']
                    self.is_trained = metadata['is_trained']

            return True
        except Exception as e:
            print(f"Error loading models: {str(e)}")
            return False


# Create singleton instance
stock_prediction_model = StockPredictionModel()


if __name__ == "__main__":
    print("Training Stock Prediction Model...")

    # Sample Indian stocks for training
    training_symbols = [
        'TCS.NS', 'INFY.NS', 'HDFCBANK.NS', 'RELIANCE.NS',
        'ICICIBANK.NS', 'HINDUNILVR.NS', 'ITC.NS', 'SBIN.NS',
        'BHARTIARTL.NS', 'KOTAKBANK.NS'
    ]

    model = StockPredictionModel()

    print("\nPreparing training data...")
    X, y = model.prepare_training_data(training_symbols, period='2y')

    if not X.empty:
        print(f"Training data shape: {X.shape}")
        print(f"Target distribution:\n{y.value_counts()}")

        print("\nTraining models...")
        results = model.train_models(X, y)

        print("\n=== Model Performance ===")
        for model_name, metrics in results.items():
            if 'error' not in metrics:
                print(f"\n{model_name.upper()}:")
                print(f"  Accuracy: {metrics['accuracy']:.4f}")
                print(f"  Precision: {metrics['precision']:.4f}")
                print(f"  Recall: {metrics['recall']:.4f}")
                print(f"  F1 Score: {metrics['f1_score']:.4f}")

        # Save models
        model.save_models()
        print("\n✓ Models saved successfully!")

        # Test prediction
        print("\nTesting prediction on TCS...")
        prediction = model.predict('TCS.NS', 'xgboost')
        print(f"Prediction: {prediction['prediction']}")
        print(f"Confidence: {prediction['confidence']:.2%}")
    else:
        print("⚠ No training data available")
