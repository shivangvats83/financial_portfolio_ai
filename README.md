# 🚀 AI-Based Financial Portfolio Management System

A premium, professional-grade financial portfolio management and analysis platform powered by AI and machine learning. This MCA-level project delivers enterprise-quality portfolio analytics, risk management, and intelligent investment insights.

![Python](https://img.shields.io/badge/Python-3.9%2B-blue)
![Streamlit](https://img.shields.io/badge/Streamlit-1.39-red)
![ML](https://img.shields.io/badge/ML-XGBoost%20%7C%20Scikit--learn-green)
![License](https://img.shields.io/badge/License-MIT-yellow)

---

## 🌟 Key Features

### 📊 Portfolio Management
- Real-time portfolio tracking and performance monitoring
- Multi-asset portfolio support
- Transaction history with realized/unrealized P&L
- CSV import/export functionality
- Portfolio rebalancing suggestions

### 🤖 AI-Powered Analysis
- Machine learning-based stock prediction (XGBoost, Random Forest)
- Explainable AI using SHAP values
- Natural language portfolio advisor
- Intelligent stock screening and opportunity detection
- Sentiment analysis on market news

### 📈 Advanced Analytics
- Monte Carlo simulation (1,000+ scenarios)
- Portfolio optimization (Minimum Volatility, Maximum Sharpe)
- Risk metrics (VaR, CVaR, Beta, Sharpe Ratio, Sortino Ratio)
- Performance attribution analysis
- Correlation analysis and heatmaps
- Backtesting engine

### 🎯 Market Intelligence
- Dated market overview, target segments, competitor comparisons, and opportunities to test
- Editable research notes, competitor records, and source links in the portfolio database
- [On-demand research AI and saved cited briefs](#research-ai-setup)

### 🛡️ Risk Management
- Volatility tracking
- Maximum drawdown analysis
- Concentration risk detection
- Beta and correlation monitoring
- Custom alert system

### 🎨 Premium UI/UX
- Modern fintech-inspired design
- Dark/Light theme support
- Interactive Plotly visualizations
- Responsive layout
- Professional color semantics
- Clean typography and spacing

---

## 🏗️ Architecture

```
financial_portfolio_ai/
│
├── app.py                          # Main Streamlit application
├── requirements.txt                # Python dependencies
├── README.md                       # Documentation
│
├── data/
│   ├── raw/                        # Raw market data
│   └── processed/                  # Processed datasets
│
├── models/
│   ├── stock_prediction.py         # ML prediction models
│   ├── portfolio_optimizer.py      # Portfolio optimization
│   └── risk_model.py              # Risk analysis models
│
├── services/
│   ├── market_data.py             # Market data fetching
│   ├── portfolio_service.py       # Portfolio operations
│   ├── news_service.py            # News aggregation
│   └── sentiment_service.py       # Sentiment analysis
│
├── analytics/
│   ├── returns.py                 # Return calculations
│   ├── risk.py                    # Risk metrics
│   ├── performance.py             # Performance attribution
│   └── attribution.py             # Contribution analysis
│
├── ui/
│   ├── dashboard.py               # Main dashboard
│   ├── portfolio.py               # Portfolio management
│   ├── stocks.py                  # Stock analysis
│   ├── optimizer.py               # Portfolio optimizer
│   └── risk.py                    # Risk analysis UI
│
├── database/
│   └── database.py                # SQLite database layer
│
└── utils/
    └── helpers.py                 # Utility functions
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.9 or higher
- pip package manager

### Installation

1. **Clone or navigate to the project directory:**
```bash
cd financial_portfolio_ai
```

2. **Create a virtual environment (recommended):**
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. **Install dependencies:**
```bash
pip install -r requirements.txt
```

4. **Initialize the database:**
```bash
python database/database.py
```

5. **Configure sign-in and run the application**

Follow the [login setup and launch instructions](QUICKSTART.md#step-5-set-up-sign-in-and-run-the-app).

---

## 📖 User Guide

### 1. Dashboard
- View overall portfolio performance
- Track P&L across multiple timeframes (1D, 1W, 1M, 6M, 1Y, 3Y, ALL)
- Monitor key metrics: Sharpe Ratio, Volatility, Max Drawdown
- Compare against benchmarks

### 2. Portfolio Management
- Add/Edit/Delete holdings
- Import portfolio from CSV
- View detailed holding-level analytics
- Track realized and unrealized gains/losses

### 3. Stock Intelligence
- Analyze individual stocks
- View Stock Health Score (0-100)
- Understand fundamental and technical metrics
- Get AI-generated insights

### 4. AI Insights

Open **AI Insights** in the sidebar to view the supplied historical series, saved next-session estimates, and held-out results. The app reads the prepared artifacts on demand.

**Data and training.** Place the original files in `data/raw/ai_insights/`: `RELIANCE.csv.csv`, `tcs.csv`, `INFY.csv`, `HDFCBANK_15m.csv`, and `SBIN.csv.zip` (single member `SBIN.csv`). The supplied copies are already staged there. The default artifact directory is `data/processed/ai_insights/`. Each ticker gets an audit and evaluation JSON. Usable charts have history CSVs. Trained tickers also have XGBoost UBJ models and test predictions.

```bash
python -m pip install -r requirements.txt
python -m models.historical_insights
python -m streamlit run app.py
```

The trainer uses Python, pandas, NumPy, and XGBoost. The UI uses the existing Streamlit and Plotly dependencies. Use `--data-dir` and `--output-dir` to train against another local directory or isolate artifacts. The app reads the default artifact directory. The supplied artifacts were trained with XGBoost 3.4.1, pandas 3.0.3, and NumPy 2.4.6. Use those versions in a separate training environment to reproduce the reported run. LSTM is an optional future comparison.

**Backtest method.** Fixed XGBoost settings, a fixed seed, and one CPU thread. The first 70% of dated rows define training, the next 15% define validation, and the final 15% define the test. Rows whose labels cross a boundary are excluded from the earlier period. Validation measures the fixed model and does not tune it. Each target is the next recorded session's close divided by the current close, minus one, expressed as a percentage. Features use only data through the current close. MAE and RMSE are percentage points of return. The baseline predicts zero return. A saved estimate applies the model return to the last usable close and uses the label **Next trading session** because an exact exchange date is unverified.

**Data quality and limitations.** Only the supplied files were used. RELIANCE matches the daily schema and date range of [Rohan Rao’s NIFTY-50 dataset](https://www.kaggle.com/datasets/rohanrao/nifty50-stock-market-data). INFY uses the supplied daily export through January 2023. SBIN and HDFCBANK use the supplied intraday exports. SBIN uses epoch milliseconds. HDFCBANK's naive timestamps are interpreted as UTC because their regular grid aligns with NSE hours after conversion to IST. This timezone is inferred. Regular-session intraday bars are aggregated only when the full 09:15–15:30 IST bar grid is present. Bad and incomplete sessions remain gaps. Duplicates keep the first source row, and missing inputs are excluded without imputation. An exchange calendar was not used to reconcile entirely absent dates or special sessions.

RELIANCE has no adjusted-close field or adjustment factors. Its reported previous close agrees with the preceding close within ₹0.02 throughout the file, which does not establish corporate-action adjustment. INFY includes dividend and split fields but no adjustment methodology. The intraday exports provide no adjustment metadata. The pipeline preserves supplied prices, so splits, dividends, or vendor adjustments can affect measured returns. TCS lacks OHLCV. HDFCBANK has 61 complete sessions, insufficient for the 50-session lookback and the required minimum of 60 training, 15 validation, and 15 test rows. Its history is still shown.

### 5. Portfolio Optimizer

Open **Portfolio Optimizer**, enter NSE holdings as rupee values or weights totaling 100%, choose concentration limits, and select **Run historical simulation**. Repeated tickers are merged. The health check shows stock and sector weights, correlations, and held-out volatility. The rebalancer compares the current allocation, an equal-weight reference, and a long-only minimum-variance allocation. Every scenario displays whether it meets the selected limits. Value moved is half the sum of the absolute allocation changes, shown in rupees when a portfolio value was entered.

The optimizer reads the same local files in [AI Insights data setup](#4-ai-insights), using the existing CSV validation and intraday-to-daily aggregation. It uses the supplied close without applying corporate-action adjustments. RELIANCE and the intraday files lack adjustment metadata, and INFY's adjustment method is unverified. Corporate actions can affect the returns and risk estimates. Prices are aligned on the union of observed dates within the common range before returns are calculated. A return requires all selected prices on both consecutive dates. The app skips gaps without filling prices. An exchange session missing from every selected file cannot be detected by this method.

The simulation requires every holding to have usable history and at least 60 shared fitting returns and 20 later shared test returns. It uses the oldest approximately 75% for the fit, subject to those minimums, and applies all three fixed allocations to the same later returns. Annualized volatility is the sample standard deviation of daily portfolio returns multiplied by √252. The simulator uses close-to-close price risk and assumes fixed weights throughout the comparison. TCS currently lacks price data, and HDFCBANK supplies 60 usable daily returns. A portfolio containing either reports the problem without dropping the holding.

The Review, Avoid, and Trade-off cards are generated from the calculated metrics. With a hosted key configured as described under [Research AI setup](#research-ai-setup), the optional AI action prioritizes those prewritten summaries. It receives only calculated summaries and selects from them. The simulator uses historical prices for weights and risk estimates.

Run `python -m streamlit run app.py` from the project root and `python -m unittest discover -s tests -v` for the optimizer tests.

### 6. Risk Analysis
- View portfolio risk metrics
- Analyze correlation matrix
- Run Monte Carlo simulations
- Understand concentration risks

### 7. Sector Analysis
- Track sector-wise allocation
- Identify missing exposures
- Explore sector opportunities
- Compare sector performance

### 8. Opportunity Scanner
- Screen stocks by fundamental and technical criteria
- Discover growth, value, and dividend candidates
- Filter by sector, market cap, and financial ratios
- View momentum watchlist

### 9. Watchlist

Search for a stock and select its star on the detail page. Open **Watchlist** to revisit or remove saved stocks. Choose **Browse stocks without signing in** on the sign-in screen to use the same watchlist as a guest.

The browser saves up to 50 unique ticker symbols for the app's address. Company names come from existing profiles, the local company catalog, or one batched Yahoo Finance lookup for names still missing. If the browser blocks storage, the page warns you and keeps changes for the current session.

Run the storage tests with `node --test tests/watchlist.test.js`.

---

### Research AI setup

Open **Market Intelligence → Research library** to add or edit evidence. In **AI tools**, choose **AI Brief**, **Ask Your Research**, or **Find Market Gaps**, then select **Generate**. Open previously generated briefs from the saved list.

Set `MARKET_AI_API_KEY` or `OPENAI_API_KEY` in the environment before starting Streamlit to enable hosted OpenAI requests. `MARKET_AI_MODEL` optionally overrides `gpt-4.1-mini`. Browsing, edits, and opening saved briefs work without an API key.

The app loads 10 records per library page and five competitors per comparison page. Each request sends at most 12 excerpts of 650 characters each, plus a question of up to 400 characters, within a 12,000-byte request body. The provider can generate up to 600 tokens. The app caps the response body at 32,768 bytes and allows one in-flight request per server process, with a 25-second socket timeout. It loads no local model for these tools.

## 🔬 Technical Details

### Machine Learning Models

#### Stock Prediction
- **Algorithms**: XGBoost, Random Forest, Logistic Regression
- **Features**: Technical indicators, fundamental metrics, sector performance
- **Output**: Return category prediction (Negative/Neutral/Positive)
- **Explainability**: SHAP values for feature importance

#### Portfolio Optimization
- **Library**: PyPortfolioOpt
- **Methods**: Efficient Frontier, Minimum Volatility, Maximum Sharpe
- **Constraints**: Sector limits, position sizing

### Risk Analysis
- **Value at Risk (VaR)**: 95% and 99% confidence levels
- **Conditional VaR (CVaR)**: Expected shortfall
- **Monte Carlo**: 1,000+ simulated scenarios
- **Correlation**: Pearson correlation matrix

### Data Sources
- **Market Data**: yfinance (Yahoo Finance)
- **Benchmarks**: NIFTY 50, SENSEX
- **News**: Web scraping with sentiment analysis
- **Demo Mode**: Synthetic data when APIs unavailable

---

## ⚠️ Important Disclaimers

### Educational Purpose
This system is designed for **educational and analytical purposes only**. It is NOT:
- Financial advice
- Investment recommendation
- A guaranteed prediction system
- A substitute for professional financial consultation

### Model Limitations
- All predictions are based on historical data
- Past performance does not guarantee future results
- Models may not account for unprecedented events
- Always conduct independent research before investing

### Data Accuracy
- Market data depends on external API availability
- Demo mode uses synthetic data clearly labeled as such
- Real-time data may have delays
- Always verify critical information from authoritative sources

---

## 🛠️ Development

### Running Tests
```bash
pytest tests/
```

### Code Quality
```bash
pylint financial_portfolio_ai/
```

### Training ML Models
```bash
python models/stock_prediction.py --train
```

---

## 📊 Sample Data

The system includes sample/demo data for testing:
- 20+ Indian stocks across sectors
- Historical price data (1-3 years)
- Fundamental metrics
- Demo portfolio with sample holdings

---

## 🤝 Contributing

This is an MCA academic project. Contributions, suggestions, and feedback are welcome:
1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

---

## 📝 Future Enhancements

- [ ] FastAPI backend + React frontend migration
- [ ] Real-time WebSocket price updates
- [ ] Multi-user authentication
- [ ] Cloud deployment (AWS/GCP)
- [ ] Mobile app (React Native)
- [ ] Advanced NLP for earnings call analysis
- [ ] Options and derivatives support
- [ ] International market support
- [ ] Tax optimization module
- [ ] Robo-advisory features

---

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

---

## 👨‍💻 Author

**MCA AI/ML Major Project**
Developed as a demonstration of:
- Machine Learning & AI
- Financial Analytics
- Full-Stack Development
- Data Science & Visualization
- Software Engineering Best Practices

---

## 🙏 Acknowledgments

- Python & Streamlit communities
- Scikit-learn & XGBoost developers
- PyPortfolioOpt for optimization algorithms
- Yahoo Finance for market data
- Open-source contributors

---

## 📞 Support

For issues, questions, or feedback:
- Create an issue in the repository
- Check documentation in `/docs`
- Review code comments

---

**Note**: Always consult with a qualified financial advisor before making investment decisions. This system provides analytical tools and insights but does not constitute financial advice.

---

*Built with ❤️ using Python, Streamlit, and AI/ML technologies*
