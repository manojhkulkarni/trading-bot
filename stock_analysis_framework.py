#!/usr/bin/env python3
"""
Stock Analysis Framework for Zerodha Kite Integration
A modular analysis toolkit for Indian equities
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

# Try to import kiteconnect, provide fallback
try:
    from kiteconnect import KiteConnect
    KITE_AVAILABLE = True
except ImportError:
    KITE_AVAILABLE = False
    print("Note: kiteconnect not installed. Install with: pip install kiteconnect")

# Try to import technical analysis library
try:
    import ta
    TA_AVAILABLE = True
except ImportError:
    TA_AVAILABLE = False
    print("Note: ta library not installed. Install with: pip install ta")


class StockAnalyzer:
    """Comprehensive stock analysis with technical indicators"""

    def __init__(self, kite_client=None):
        """
        Initialize analyzer

        Args:
            kite_client: Optional KiteConnect instance for live data
        """
        self.kite = kite_client
        self.symbols = {}

    def set_kite_client(self, api_key, access_token):
        """Set up KiteConnect client"""
        if KITE_AVAILABLE:
            self.kite = KiteConnect(api_key=api_key)
            self.kite.set_access_token(access_token)
            return True
        return False

    def fetch_historical_data(self, symbol, from_date, to_date, interval="day"):
        """
        Fetch historical OHLCV data

        Args:
            symbol: Instrument token or trading symbol (needs proper format for Zerodha)
            from_date: Start date (datetime or string "YYYY-MM-DD")
            to_date: End date
            interval: "day", "minute", "3minute", "5minute", "15minute", "60minute", "day"

        Returns:
            DataFrame with OHLCV data
        """
        if not KITE_AVAILABLE or not self.kite:
            # Generate sample data for demonstration
            return self._generate_sample_data()

        try:
            # Convert dates if needed
            if isinstance(from_date, str):
                from_date = datetime.strptime(from_date, "%Y-%m-%d")
            if isinstance(to_date, str):
                to_date = datetime.strptime(to_date, "%Y-%m-%d")

            # Fetch from Kite
            data = self.kite.historical_data(
                instrument_token=symbol if isinstance(symbol, int) else self._get_instrument_token(symbol),
                from_date=from_date,
                to_date=to_date,
                interval=interval
            )

            df = pd.DataFrame(data)
            if not df.empty:
                df['date'] = pd.to_datetime(df['date'])
                df.set_index('date', inplace=True)

            return df

        except Exception as e:
            print(f"Error fetching data: {e}")
            return self._generate_sample_data()

    def _generate_sample_data(self, days=90):
        """Generate sample OHLCV data for demonstration"""
        dates = pd.date_range(end=datetime.now(), periods=days, freq='D')

        # Generate realistic price movements
        np.random.seed(42)
        close = 100 + np.cumsum(np.random.randn(days) * 0.5)
        open_p = close + np.random.randn(days) * 0.3
        high = np.maximum(close, open_p) + np.abs(np.random.randn(days) * 0.3)
        low = np.minimum(close, open_p) - np.abs(np.random.randn(days) * 0.3)
        volume = np.random.randint(10000, 100000, days)

        df = pd.DataFrame({
            'open': open_p,
            'high': high,
            'low': low,
            'close': close,
            'volume': volume
        }, index=dates)

        return df

    def _get_instrument_token(self, symbol):
        """Get instrument token for a trading symbol"""
        if not KITE_AVAILABLE or not self.kite:
            return 1  # Default for sample data

        try:
            # You'd need to map symbols to instrument tokens
            # This is a simplified example
            instruments = self.kite.ltp(symbol)
            return instruments[symbol].get('instrument_token', 1)
        except:
            return 1


class TechnicalAnalyzer:
    """Calculate technical indicators and signals"""

    def __init__(self, df):
        """
        Initialize with price data

        Args:
            df: DataFrame with columns: open, high, low, close, volume
        """
        self.df = df.copy()
        self._calculate_indicators()

    def _calculate_indicators(self):
        """Calculate all technical indicators"""
        if len(self.df) < 20:
            return

        # Moving Averages
        self.df['ma_20'] = self.df['close'].rolling(20).mean()
        self.df['ma_50'] = self.df['close'].rolling(50).mean()
        self.df['ma_200'] = self.df['close'].rolling(200).mean()

        # Exponential Moving Averages
        self.df['ema_20'] = self.df['close'].ewm(span=20).mean()
        self.df['ema_50'] = self.df['close'].ewm(span=50).mean()

        # RSI
        if TA_AVAILABLE:
            self.df['rsi'] = ta.momentum.RSIIndicator(self.df['close'], window=14).rsi()
        else:
            self.df['rsi'] = self._calculate_rsi()

        # MACD
        if TA_AVAILABLE:
            macd = ta.trend.MACD(self.df['close'])
            self.df['macd'] = macd.macd()
            self.df['macd_signal'] = macd.macd_signal()
            self.df['macd_hist'] = macd.macd_diff()
        else:
            self.df['macd'], self.df['macd_signal'], self.df['macd_hist'] = self._calculate_macd()

        # Bollinger Bands
        if TA_AVAILABLE:
            bb = ta.volatility.BollingerBands(self.df['close'], window=20, window_dev=2)
            self.df['bb_upper'] = bb.bollinger_hband()
            self.df['bb_lower'] = bb.bollinger_lband()
            self.df['bb_middle'] = bb.bollinger_mavg()
        else:
            ma20 = self.df['close'].rolling(20).mean()
            std20 = self.df['close'].rolling(20).std()
            self.df['bb_upper'] = ma20 + (std20 * 2)
            self.df['bb_lower'] = ma20 - (std20 * 2)
            self.df['bb_middle'] = ma20

        # Volume indicators
        self.df['volume_ma'] = self.df['volume'].rolling(20).mean()
        self.df['volume_ratio'] = self.df['volume'] / self.df['volume_ma']

        # Support and Resistance (simplified)
        self.df['support'] = self.df['low'].rolling(20).min()
        self.df['resistance'] = self.df['high'].rolling(20).max()

    def _calculate_rsi(self, period=14):
        """Calculate RSI without ta library using clip() for compatibility"""
        delta = self.df['close'].diff()
        gain = delta.clip(lower=0).rolling(period).mean()
        loss = (-delta.clip(upper=0)).rolling(period).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))

    def _calculate_macd(self, fast=12, slow=26, signal=9):
        """Calculate MACD without ta library"""
        ema_fast = self.df['close'].ewm(span=fast).mean()
        ema_slow = self.df['close'].ewm(span=slow).mean()
        macd = ema_fast - ema_slow
        macd_signal = macd.ewm(span=signal).mean()
        macd_hist = macd - macd_signal
        return macd, macd_signal, macd_hist

    def generate_signals(self):
        """Generate buy/sell signals based on multiple indicators"""
        signals = []

        # Start after we have enough data for all indicators
        # MA200 needs 200 days, RSI needs 14 days, MACD needs 26 days
        start_idx = min(max(50, 200), len(self.df) - 1)
        if start_idx < 50:
            start_idx = 50 if len(self.df) > 50 else 0

        for i in range(start_idx, len(self.df)):
            row = self.df.iloc[i]

            signal = {
                'date': row.name,
                'close': row['close'],
                'buy_score': 0,
                'sell_score': 0,
                'reasons': []
            }

            # Moving Average Crossovers
            if row['ma_20'] > row['ma_50'] and row['ma_50'] < row['ma_200']:
                signal['buy_score'] += 3
                signal['reasons'].append("Golden Cross: MA20 > MA50")

            if row['close'] > row['ma_200'] and row['ma_50'] > row['ma_200']:
                signal['buy_score'] += 2
                signal['reasons'].append("Ascending Moving Averages")

            # RSI Signals
            if row['rsi'] < 30:
                signal['sell_score'] += 2
                signal['reasons'].append(f"RSI oversold: {row['rsi']:.1f}")
            elif row['rsi'] > 70:
                signal['sell_score'] += 2
                signal['reasons'].append(f"RSI overbought: {row['rsi']:.1f}")

            # MACD Signals
            if i >= 2:
                macd_hist_prev1 = self.df['macd_hist'].iloc[i-1]
                macd_hist_prev2 = self.df['macd_hist'].iloc[i-2] if i >= 3 else macd_hist_prev1
                if row['macd'] > row['macd_signal'] and macd_hist_prev1 < macd_hist_prev2:
                    signal['buy_score'] += 3
                    signal['reasons'].append("MACD Bullish Crossover")
                elif row['macd'] < row['macd_signal'] and macd_hist_prev1 > macd_hist_prev2:
                    signal['sell_score'] += 3
                    signal['reasons'].append("MACD Bearish Crossover")

            # Price vs Bollinger Bands
            if row['close'] < row['bb_lower'] * 1.02:
                signal['buy_score'] += 2
                signal['reasons'].append("Price at/ below lower BB")
            elif row['close'] > row['bb_upper'] * 0.98:
                signal['sell_score'] += 2
                signal['reasons'].append("Price at/ above upper BB")

            # Volume Confirmation
            if row['volume_ratio'] > 1.5:
                signal['buy_score'] += 1 if signal['buy_score'] > 0 else 0
                signal['reasons'].append(f"High volume: {row['volume_ratio']:.1f}x MA")

            # Determine final signal
            if signal['buy_score'] > signal['sell_score'] + 2:
                signal['action'] = 'STRONG_BUY'
            elif signal['buy_score'] > signal['sell_score']:
                signal['action'] = 'BUY'
            elif signal['sell_score'] > signal['buy_score'] + 2:
                signal['action'] = 'STRONG_SELL'
            elif signal['sell_score'] > signal['buy_score']:
                signal['action'] = 'SELL'
            else:
                signal['action'] = 'HOLD'

            signals.append(signal)

        return signals


class PortfolioAnalyzer:
    """Portfolio-level analysis"""

    def __init__(self, symbols_list, kite_client=None):
        self.symbols = symbols_list
        self.analyzer = StockAnalyzer(kite_client)
        self.portfolio_data = {}

    def analyze_portfolio(self, from_date, to_date, interval="day"):
        """Analyze entire portfolio"""
        portfolio_df = pd.DataFrame()

        for symbol in self.symbols:
            print(f"Analyzing {symbol}...")

            # Fetch data
            df = self.analyzer.fetch_historical_data(symbol, from_date, to_date, interval)

            if 'close' in df.columns:
                df['symbol'] = symbol
                df['returns'] = df['close'].pct_change()
                portfolio_df = pd.concat([portfolio_df, df])

        return portfolio_df

    def calculate_sector_exposure(self, symbols_with_sectors):
        """Calculate sector exposure in portfolio"""
        sector_weights = {}

        if isinstance(symbols_with_sectors, dict):
            total_value = len(symbols_with_sectors)  # Simplified

            for symbol, sector in symbols_with_sectors.items():
                if sector not in sector_weights:
                    sector_weights[sector] = 0
                sector_weights[sector] += 1

            # Convert to percentages
            for sector in sector_weights:
                sector_weights[sector] = (sector_weights[sector] / total_value) * 100

        return sector_weights


# Convenience functions
def quick_stock_analysis(symbol, days=90):
    """Quick analysis function for immediate results"""
    analyzer = StockAnalyzer()
    df = analyzer.fetch_historical_data(symbol, from_date=datetime.now() - timedelta(days=days),
                                          to_date=datetime.now())
    tech = TechnicalAnalyzer(df)
    return tech.generate_signals()[-5:]  # Last 5 signals


def scan_screener_dataframe(df):
    """Analyze a DataFrame of stock data (for scanning multiple stocks)"""
    results = []

    for idx, row in df.iterrows():
        symbol = row.get('symbol', idx)
        # You can filter based on criteria
        results.append({
            'symbol': symbol,
            'price': row.get('close', row.get('price')),
            'change': row.get('pct_change', 0)
        })

    return results


if __name__ == "__main__":
    # Example usage
    print("Stock Analysis Framework")
    print("=" * 50)

    # Initialize analyzer
    analyzer = StockAnalyzer()

    # Generate sample data and analyze
    sample_data = analyzer._generate_sample_data()
    tech_analyzer = TechnicalAnalyzer(sample_data)
    signals = tech_analyzer.generate_signals()

    # Print latest signals
    if signals:
        print("\nLatest Buy/Sell Signals:")
        for sig in signals[-3:]:
            print(f"{sig['date'].strftime('%Y-%m-%d')}: {sig['action']} at ${sig['close']:.2f}")
            print(f"  Reasons: {', '.join(sig['reasons'][:3])}")
            print()