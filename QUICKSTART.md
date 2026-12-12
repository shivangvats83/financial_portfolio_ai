# 🚀 Quick Start Guide

## Setup Instructions (5 minutes)

### Step 1: Navigate to Project Directory
```bash
cd /Users/shivangvats/Downloads/MCA/financial_portfolio_ai
```

### Step 2: Create Virtual Environment (Recommended)
```bash
python3 -m venv venv
source venv/bin/activate
```

### Step 3: Install Dependencies
```bash
pip install -r requirements.txt
```

This will install:
- Streamlit (Web UI)
- Pandas, NumPy (Data processing)
- Scikit-learn, XGBoost (Machine Learning)
- yfinance (Market data)
- PyPortfolioOpt (Portfolio optimization)
- Plotly (Interactive charts)
- And other required packages

**Note:** Installation may take 5-10 minutes depending on your internet speed.

### Step 4: Initialize Database
```bash
python database/database.py
```

This will:
- Create SQLite database
- Set up all tables
- Create default user
- Add sample holdings (TCS, HDFC Bank, Reliance, Infosys, ITC)

### Step 5: Set up sign-in and run the app

```bash
streamlit run app.py
```

Open `http://127.0.0.1:8501`. On your first visit, enter an email address or phone number and choose a password with at least 12 characters. Click **Create your login** to open your existing portfolio. Use the same credentials to sign in again.

To configure the owner from the terminal, set `PORTFOLIO_LOGIN_USER` and `PORTFOLIO_PASSWORD_HASH` before launching. Run `python -m ui.auth` to generate the hash.

---

## What You'll See

### 🏠 Dashboard
- Total invested amount and current value
- Overall P&L (profit/loss)
- Performance metrics (Volatility, Sharpe Ratio, Max Drawdown)
- Performance charts
- Best/Worst performers
- Sector allocation

### 💼 My Portfolio
- View all holdings
- Add new stocks
- Edit/Delete holdings
- Real-time P&L tracking

### 📈 Stocks
- Individual stock analysis
- Price charts
- Technical indicators (RSI, MACD, Moving Averages)
- Fundamental metrics
- Stock health scoring

### ⚠️ Risk Analysis
- Portfolio volatility
- Sharpe ratio
- Maximum drawdown
- Concentration risk
- VaR analysis

### 📊 Sector Analysis
- Sector-wise allocation
- Sector performance
- Diversification insights

---

## Troubleshooting

### Issue: Port already in use
```bash
streamlit run app.py --server.port 8502
```

### Issue: Module not found
Make sure you're in the virtual environment:
```bash
source venv/bin/activate  # Mac/Linux
venv\Scripts\activate     # Windows
```

Then reinstall:
```bash
pip install -r requirements.txt
```

### Issue: Database error
Reinitialize the database:
```bash
python database/database.py
```

### Issue: Market data not loading
- Check your internet connection
- yfinance requires internet to fetch real-time data
- The app will show sample data if APIs are unavailable

---

## Adding Your Own Holdings

1. Go to **💼 My Portfolio**
2. Click **➕ Add New Holding**
3. Enter:
   - Stock Symbol (e.g., TCS, INFY, RELIANCE)
   - Quantity (number of shares)
   - Average Price (your purchase price)
   - Sector
4. Click **Add Holding**

**Popular Indian Stock Symbols:**
- IT: TCS, INFY, WIPRO, HCLTECH
- Banking: HDFCBANK, ICICIBANK, SBIN, AXISBANK
- Energy: RELIANCE, ONGC, BPCL
- Auto: MARUTI, TATAMOTORS, M&M
- FMCG: ITC, HINDUNILVR, BRITANNIA

**Note:** Use the base symbol without .NS suffix when entering

---

## Features Status

✅ **Working Now:**
- Portfolio dashboard
- Holdings management
- Stock analysis
- Risk metrics
- Sector analysis
- Real-time price data
- Interactive charts

🔨 **Coming Soon:**
- ML prediction models
- Portfolio optimization
- Monte Carlo simulation
- AI chatbot advisor
- News sentiment analysis

---

## Project Structure

```
financial_portfolio_ai/
├── app.py                  # Main application (START HERE)
├── requirements.txt        # Dependencies
├── database/
│   └── database.py        # Database layer
├── services/
│   ├── market_data.py     # Market data fetching
│   └── portfolio_service.py # Portfolio calculations
├── models/
│   ├── stock_prediction.py   # ML models
│   └── portfolio_optimizer.py # Optimization
├── utils/
│   └── helpers.py         # Utility functions
└── data/
    └── portfolio.db       # SQLite database (auto-created)
```

---

## Tips

1. **First Time Setup:** The database initialization adds sample holdings automatically
2. **Real Data:** Delete sample holdings and add your actual portfolio
3. **Performance:** First load may be slow as it fetches market data
4. **Updates:** Stock prices update every 5 minutes (cached)
5. **Demo Mode:** App works offline with sample data if needed

---

## Next Steps

After running the basic app:

1. ✅ Add your real portfolio holdings
2. ✅ Explore different time periods (1D, 1W, 1M, 1Y)
3. ✅ Analyze individual stocks
4. ✅ Check risk metrics
5. ✅ Review sector allocation

---

## Support

**Common Questions:**

**Q: How do I stop the app?**
A: Press `Ctrl+C` in the terminal

**Q: Can I use international stocks?**
A: Currently optimized for Indian stocks (NSE). Use .NS suffix for NSE stocks

**Q: Is my data saved?**
A: Yes, all data is stored in `data/portfolio.db` SQLite database

**Q: Can I export my portfolio?**
A: Yes, via the portfolio page (feature coming soon)

---

## Educational Disclaimer

⚠️ **Important:** This system is for educational and analytical purposes only.
- Not financial advice
- Not investment recommendations
- Past performance doesn't guarantee future results
- Always consult a qualified financial advisor

---

**Ready to start?** Run:
```bash
cd /Users/shivangvats/Downloads/MCA/financial_portfolio_ai
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python database/database.py
streamlit run app.py
```

🎉 **Your AI Portfolio Manager will open in your browser!**
