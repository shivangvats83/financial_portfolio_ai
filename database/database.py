"""
Database Layer for Financial Portfolio Management System
Handles all database operations using SQLite
"""

import sqlite3
import pandas as pd
from datetime import datetime
from typing import List, Dict, Optional, Tuple
import os


class PortfolioDatabase:
    """Main database class for portfolio management"""

    def __init__(self, db_path: str = "data/portfolio.db"):
        """Initialize database connection"""
        self.db_path = db_path
        self._ensure_directory()
        self.conn = None
        self.create_tables()

    def _ensure_directory(self):
        """Ensure database directory exists"""
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)

    def get_connection(self):
        """Get database connection"""
        if self.conn is None:
            self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self.conn.row_factory = sqlite3.Row
        return self.conn

    def create_tables(self):
        """Create all required database tables"""
        conn = self.get_connection()
        cursor = conn.cursor()

        # Users table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_login TIMESTAMP
            )
        """)

        # Portfolio table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS portfolio (
                portfolio_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                portfolio_name TEXT NOT NULL,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        """)

        # Holdings table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS holdings (
                holding_id INTEGER PRIMARY KEY AUTOINCREMENT,
                portfolio_id INTEGER,
                symbol TEXT NOT NULL,
                quantity REAL NOT NULL,
                average_price REAL NOT NULL,
                purchase_date DATE,
                sector TEXT,
                exchange TEXT DEFAULT 'NSE',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (portfolio_id) REFERENCES portfolio(portfolio_id)
            )
        """)

        # Transactions table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
                portfolio_id INTEGER,
                symbol TEXT NOT NULL,
                transaction_type TEXT NOT NULL CHECK(transaction_type IN ('BUY', 'SELL', 'DIVIDEND')),
                quantity REAL NOT NULL,
                price REAL NOT NULL,
                transaction_date DATE NOT NULL,
                fees REAL DEFAULT 0,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (portfolio_id) REFERENCES portfolio(portfolio_id)
            )
        """)

        # Watchlist table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS watchlist (
                watchlist_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                symbol TEXT NOT NULL,
                added_date DATE DEFAULT CURRENT_DATE,
                notes TEXT,
                target_price REAL,
                alert_enabled INTEGER DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        """)

        # Alerts table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS alerts (
                alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                alert_type TEXT NOT NULL,
                symbol TEXT,
                condition_type TEXT,
                threshold_value REAL,
                is_active INTEGER DEFAULT 1,
                last_triggered TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        """)

        # Analysis history table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS analysis_history (
                analysis_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                analysis_type TEXT NOT NULL,
                symbol TEXT,
                analysis_data TEXT,
                result_summary TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        """)

        # Settings table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_settings (
                setting_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER UNIQUE,
                theme TEXT DEFAULT 'dark',
                currency TEXT DEFAULT 'INR',
                risk_preference TEXT DEFAULT 'moderate',
                notification_enabled INTEGER DEFAULT 1,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        """)

        conn.commit()

        # Create default user if not exists
        self._create_default_user()

    def _create_default_user(self):
        """Create a default user for the application"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT user_id FROM users WHERE username = ?", ('default_user',))
        if cursor.fetchone() is None:
            cursor.execute("""
                INSERT INTO users (username, email, created_at)
                VALUES (?, ?, ?)
            """, ('default_user', 'demo@portfolio.com', datetime.now()))

            user_id = cursor.lastrowid

            # Create default portfolio
            cursor.execute("""
                INSERT INTO portfolio (user_id, portfolio_name, description)
                VALUES (?, ?, ?)
            """, (user_id, 'My Portfolio', 'Main investment portfolio'))

            # Create default settings
            cursor.execute("""
                INSERT INTO user_settings (user_id, theme, currency, risk_preference)
                VALUES (?, ?, ?, ?)
            """, (user_id, 'dark', 'INR', 'moderate'))

            conn.commit()

    # User operations
    def get_default_user_id(self) -> int:
        """Get default user ID"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT user_id FROM users WHERE username = ?", ('default_user',))
        result = cursor.fetchone()
        return result[0] if result else 1

    # Portfolio operations
    def get_default_portfolio_id(self) -> int:
        """Get default portfolio ID"""
        user_id = self.get_default_user_id()
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT portfolio_id FROM portfolio WHERE user_id = ? LIMIT 1", (user_id,))
        result = cursor.fetchone()
        return result[0] if result else 1

    def get_portfolio_holdings(self, portfolio_id: Optional[int] = None) -> pd.DataFrame:
        """Get all holdings for a portfolio"""
        if portfolio_id is None:
            portfolio_id = self.get_default_portfolio_id()

        query = """
            SELECT holding_id, symbol, quantity, average_price,
                   purchase_date, sector, exchange, created_at, updated_at
            FROM holdings
            WHERE portfolio_id = ?
            ORDER BY symbol
        """

        df = pd.read_sql_query(query, self.get_connection(), params=(portfolio_id,))
        return df

    def add_holding(self, symbol: str, quantity: float, average_price: float,
                   purchase_date: Optional[str] = None, sector: Optional[str] = None,
                   portfolio_id: Optional[int] = None) -> int:
        """Add a new holding to portfolio"""
        if portfolio_id is None:
            portfolio_id = self.get_default_portfolio_id()

        if purchase_date is None:
            purchase_date = datetime.now().strftime('%Y-%m-%d')

        conn = self.get_connection()
        cursor = conn.cursor()

        # Check if holding already exists
        cursor.execute("""
            SELECT holding_id, quantity, average_price FROM holdings
            WHERE portfolio_id = ? AND symbol = ?
        """, (portfolio_id, symbol))

        existing = cursor.fetchone()

        if existing:
            # Update existing holding (average down/up)
            old_quantity = existing[1]
            old_avg_price = existing[2]

            new_quantity = old_quantity + quantity
            new_avg_price = ((old_quantity * old_avg_price) + (quantity * average_price)) / new_quantity

            cursor.execute("""
                UPDATE holdings
                SET quantity = ?, average_price = ?, updated_at = ?
                WHERE holding_id = ?
            """, (new_quantity, new_avg_price, datetime.now(), existing[0]))

            holding_id = existing[0]
        else:
            # Insert new holding
            cursor.execute("""
                INSERT INTO holdings (portfolio_id, symbol, quantity, average_price,
                                    purchase_date, sector, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (portfolio_id, symbol, quantity, average_price, purchase_date,
                  sector, datetime.now(), datetime.now()))

            holding_id = cursor.lastrowid

        # Record transaction
        self.add_transaction(symbol, 'BUY', quantity, average_price, purchase_date, portfolio_id)

        conn.commit()
        return holding_id

    def update_holding(self, holding_id: int, quantity: float, average_price: float) -> bool:
        """Update an existing holding"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE holdings
            SET quantity = ?, average_price = ?, updated_at = ?
            WHERE holding_id = ?
        """, (quantity, average_price, datetime.now(), holding_id))

        conn.commit()
        return cursor.rowcount > 0

    def delete_holding(self, holding_id: int) -> bool:
        """Delete a holding from portfolio"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("DELETE FROM holdings WHERE holding_id = ?", (holding_id,))
        conn.commit()
        return cursor.rowcount > 0

    # Transaction operations
    def add_transaction(self, symbol: str, transaction_type: str, quantity: float,
                       price: float, transaction_date: Optional[str] = None,
                       portfolio_id: Optional[int] = None, fees: float = 0,
                       notes: Optional[str] = None) -> int:
        """Add a transaction record"""
        if portfolio_id is None:
            portfolio_id = self.get_default_portfolio_id()

        if transaction_date is None:
            transaction_date = datetime.now().strftime('%Y-%m-%d')

        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO transactions (portfolio_id, symbol, transaction_type,
                                    quantity, price, transaction_date, fees, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (portfolio_id, symbol, transaction_type, quantity, price,
              transaction_date, fees, notes))

        conn.commit()
        return cursor.lastrowid

    def get_transactions(self, portfolio_id: Optional[int] = None,
                        symbol: Optional[str] = None) -> pd.DataFrame:
        """Get transaction history"""
        if portfolio_id is None:
            portfolio_id = self.get_default_portfolio_id()

        query = """
            SELECT transaction_id, symbol, transaction_type, quantity, price,
                   transaction_date, fees, notes, created_at
            FROM transactions
            WHERE portfolio_id = ?
        """
        params = [portfolio_id]

        if symbol:
            query += " AND symbol = ?"
            params.append(symbol)

        query += " ORDER BY transaction_date DESC, created_at DESC"

        df = pd.read_sql_query(query, self.get_connection(), params=tuple(params))
        return df

    # Watchlist operations
    def add_to_watchlist(self, symbol: str, notes: Optional[str] = None,
                        target_price: Optional[float] = None,
                        user_id: Optional[int] = None) -> int:
        """Add stock to watchlist"""
        if user_id is None:
            user_id = self.get_default_user_id()

        conn = self.get_connection()
        cursor = conn.cursor()

        # Check if already in watchlist
        cursor.execute("""
            SELECT watchlist_id FROM watchlist
            WHERE user_id = ? AND symbol = ?
        """, (user_id, symbol))

        if cursor.fetchone():
            return -1  # Already exists

        cursor.execute("""
            INSERT INTO watchlist (user_id, symbol, added_date, notes, target_price)
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, symbol, datetime.now().strftime('%Y-%m-%d'), notes, target_price))

        conn.commit()
        return cursor.lastrowid

    def get_watchlist(self, user_id: Optional[int] = None) -> pd.DataFrame:
        """Get user's watchlist"""
        if user_id is None:
            user_id = self.get_default_user_id()

        query = """
            SELECT watchlist_id, symbol, added_date, notes, target_price, alert_enabled
            FROM watchlist
            WHERE user_id = ?
            ORDER BY added_date DESC
        """

        df = pd.read_sql_query(query, self.get_connection(), params=(user_id,))
        return df

    def remove_from_watchlist(self, watchlist_id: int) -> bool:
        """Remove stock from watchlist"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("DELETE FROM watchlist WHERE watchlist_id = ?", (watchlist_id,))
        conn.commit()
        return cursor.rowcount > 0

    # Alert operations
    def create_alert(self, alert_type: str, condition_type: str,
                    threshold_value: float, symbol: Optional[str] = None,
                    user_id: Optional[int] = None) -> int:
        """Create a new alert"""
        if user_id is None:
            user_id = self.get_default_user_id()

        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO alerts (user_id, alert_type, symbol, condition_type,
                              threshold_value, is_active)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (user_id, alert_type, symbol, condition_type, threshold_value, 1))

        conn.commit()
        return cursor.lastrowid

    def get_active_alerts(self, user_id: Optional[int] = None) -> pd.DataFrame:
        """Get all active alerts"""
        if user_id is None:
            user_id = self.get_default_user_id()

        query = """
            SELECT alert_id, alert_type, symbol, condition_type,
                   threshold_value, last_triggered, created_at
            FROM alerts
            WHERE user_id = ? AND is_active = 1
            ORDER BY created_at DESC
        """

        df = pd.read_sql_query(query, self.get_connection(), params=(user_id,))
        return df

    # Analysis history
    def save_analysis(self, analysis_type: str, symbol: Optional[str] = None,
                     analysis_data: Optional[str] = None,
                     result_summary: Optional[str] = None,
                     user_id: Optional[int] = None) -> int:
        """Save analysis result to history"""
        if user_id is None:
            user_id = self.get_default_user_id()

        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO analysis_history (user_id, analysis_type, symbol,
                                         analysis_data, result_summary)
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, analysis_type, symbol, analysis_data, result_summary))

        conn.commit()
        return cursor.lastrowid

    def get_analysis_history(self, analysis_type: Optional[str] = None,
                            user_id: Optional[int] = None,
                            limit: int = 50) -> pd.DataFrame:
        """Get analysis history"""
        if user_id is None:
            user_id = self.get_default_user_id()

        query = """
            SELECT analysis_id, analysis_type, symbol, result_summary, created_at
            FROM analysis_history
            WHERE user_id = ?
        """
        params = [user_id]

        if analysis_type:
            query += " AND analysis_type = ?"
            params.append(analysis_type)

        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)

        df = pd.read_sql_query(query, self.get_connection(), params=tuple(params))
        return df

    # Settings
    def get_user_settings(self, user_id: Optional[int] = None) -> Dict:
        """Get user settings"""
        if user_id is None:
            user_id = self.get_default_user_id()

        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT theme, currency, risk_preference, notification_enabled
            FROM user_settings
            WHERE user_id = ?
        """, (user_id,))

        result = cursor.fetchone()

        if result:
            return {
                'theme': result[0],
                'currency': result[1],
                'risk_preference': result[2],
                'notification_enabled': bool(result[3])
            }

        return {
            'theme': 'dark',
            'currency': 'INR',
            'risk_preference': 'moderate',
            'notification_enabled': True
        }

    def update_user_settings(self, settings: Dict, user_id: Optional[int] = None) -> bool:
        """Update user settings"""
        if user_id is None:
            user_id = self.get_default_user_id()

        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE user_settings
            SET theme = ?, currency = ?, risk_preference = ?, notification_enabled = ?
            WHERE user_id = ?
        """, (settings.get('theme', 'dark'),
              settings.get('currency', 'INR'),
              settings.get('risk_preference', 'moderate'),
              int(settings.get('notification_enabled', True)),
              user_id))

        conn.commit()
        return cursor.rowcount > 0

    def close(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()
            self.conn = None


# Initialize database when module is run directly
if __name__ == "__main__":
    print("Initializing Financial Portfolio Database...")
    db = PortfolioDatabase()
    print("✓ Database initialized successfully!")
    print(f"✓ Database location: {db.db_path}")
    print("✓ All tables created")
    print("✓ Default user created")

    # Add some sample data for testing
    print("\nAdding sample holdings...")
    db.add_holding("TCS.NS", 10, 3400, sector="IT")
    db.add_holding("HDFCBANK.NS", 15, 1650, sector="Banking")
    db.add_holding("RELIANCE.NS", 8, 2450, sector="Energy")
    db.add_holding("INFY.NS", 20, 1420, sector="IT")
    db.add_holding("ITC.NS", 50, 420, sector="FMCG")

    print("✓ Sample holdings added")

    # Display holdings
    holdings = db.get_portfolio_holdings()
    print(f"\nCurrent holdings: {len(holdings)} stocks")
    print(holdings[['symbol', 'quantity', 'average_price', 'sector']])

    print("\n✓ Database setup complete!")
