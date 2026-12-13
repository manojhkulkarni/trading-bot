#!/usr/bin/env python3
"""
Stock Screener Module - For scanning multiple stocks using technical criteria
Part of the Indian Stock Analysis Framework
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

# Import from main framework
from stock_analysis_framework import StockAnalyzer, TechnicalAnalyzer, KITE_AVAILABLE, TA_AVAILABLE

try:
    from kiteconnect import KiteConnect
except ImportError:
    pass


class StockScreener:
    """Screen stocks based on technical and fundamental criteria"""

    def __init__(self, kite_client=None):
        self.kite = kite_client
        self.analyzer = StockAnalyzer(kite_client)

    def screen_by_criteria(self, symbols, criteria):
        """
        Screen multiple stocks against given criteria

        Args:
            symbols: List of trading symbols to screen
            criteria: Dict with screening criteria like:
                {
                    'min_volume': 100000,
                    'rsi_overbought': False,
                    'rsi_oversold': False,
                    'price_above_ma200': True,
                    'price_below_ma50': False,
                    'recent_crossover': True,
                    'upside_potential': 2-5%,
                    'downside_protection': 5%+
                }

        Returns:
            DataFrame with screening results
        """
        results = []

        for symbol in symbols:
            try:
                # Fetch data
                df = self.analyzer.fetch_historical_data(
                    symbol,
                    from_date=datetime.now() - timedelta(days=120),
                    to_date=datetime.now(),
                    interval="day"
                )

                if 'close' not in df.columns or len(df) < 50:
                    continue

                tech = TechnicalAnalyzer(df)
                tech_df = tech.df

                if len(tech_df) == 0:
                    continue

                # Get latest values
                latest = tech_df.iloc[-1]

                # Calculate additional metrics
                pct_change_1m = (latest['close'] - tech_df['close'].iloc[-21]) / tech_df['close'].iloc[-21] * 100
                pct_change_3m = (latest['close'] - tech_df['close'].iloc[-63]) / tech_df['close'].iloc[-63] * 100
                volatility = tech_df['close'].pct_change().std() * 100 * np.sqrt(252)

                # Volume analysis
                avg_volume_3m = tech_df['volume'].iloc[-63:].mean() if len(tech_df) >= 63 else tech_df['volume'].mean()
                current_volume = latest['volume']
                volume_surge = current_volume / avg_volume_3m if avg_volume_3m > 0 else 1

                # Check criteria
                passed = self._check_criteria(latest, criteria, pct_change_1m, pct_change_3m,
                                             volatility, volume_surge, tech_df)

                if passed or True:  # Always add to results for analysis
                    result = {
                        'symbol': symbol,
                        'price': round(latest['close'], 2),
                        'return_1m': round(pct_change_1m, 2),
                        'return_3m': round(pct_change_3m, 2),
                        'volume_surge': round(volume_surge, 2),
                        'rsi': round(latest.get('rsi', 50), 1),
                        'ma20': round(latest.get('ma_20', latest['close']), 2),
                        'ma50': round(latest.get('ma_50', latest['close']), 2),
                        'ma200': round(latest.get('ma_200', latest['close']), 2),
                        'volatility': round(volatility, 2),
                        'passed_criteria': passed
                    }
                    results.append(result)

            except Exception as e:
                print(f"Error screening {symbol}: {e}")
                continue

        return pd.DataFrame(results).sort_values('return_1m', ascending=False) if results else pd.DataFrame()

    def _check_criteria(self, latest, criteria, pct_1m, pct_3m, volatility, volume_surge, df):
        """Check if stock passes screening criteria"""
        passed_all = True

        if criteria.get('min_volume') and volume_surge < criteria['min_volume']:
            passed_all = False

        rsi = latest.get('rsi', 50)
        if criteria.get('rsi_overbought') is False and rsi > 70:
            passed_all = False
        if criteria.get('rsi_oversold') is False and rsi < 30:
            passed_all = False

        if criteria.get('price_above_ma200'):
            if latest.get('ma_200', 0) == 0 or latest['close'] < latest['ma_200']:
                passed_all = False

        if criteria.get('price_below_ma50'):
            if latest.get('ma_50', 0) == 0 or latest['close'] > latest['ma_50']:
                passed_all = False

        return passed_all

    def momentum_scanner(self, symbols, top_n=10):
        """Simple momentum-based scanner"""
        results = []

        for symbol in symbols:
            try:
                df = self.analyzer.fetch_historical_data(
                    symbol,
                    from_date=datetime.now() - timedelta(days=90),
                    to_date=datetime.now(),
                    interval="day"
                )

                if 'close' not in df.columns or len(df) < 20:
                    continue

                latest = df.iloc[-1]

                # Calculate momentum
                pct_change_5d = (latest['close'] - df['close'].iloc[-5]) / df['close'].iloc[-5] * 100
                pct_change_20d = (latest['close'] - df['close'].iloc[-20]) / df['close'].iloc[-20] * 100

                # Relative strength
                avg_close_20d = df['close'].rolling(20).mean().iloc[-1]
                rel_strength = latest['close'] / avg_close_20d

                # Volume strength
                avg_vol_20d = df['volume'].rolling(20).mean().iloc[-1]
                vol_strength = latest['volume'] / avg_vol_20d if avg_vol_20d > 0 else 1

                results.append({
                    'symbol': symbol,
                    'price': round(latest['close'], 2),
                    'momentum_5d': round(pct_change_5d, 2),
                    'momentum_20d': round(pct_change_20d, 2),
                    'relative_strength': round(rel_strength, 4),
                    'volume_strength': round(vol_strength, 2)
                })

            except Exception as e:
                print(f"Error: {e}")
                continue

        if results:
            df_results = pd.DataFrame(results)
            df_results = df_results.sort_values('momentum_5d', ascending=False)
            return df_results.head(top_n)
        return pd.DataFrame()

    def value_scanner(self, symbols, max_pe=30, min_debt_to_equity=0.5):
        """Scan for value stocks based on P/E and debt ratios"""
        # This would require fundamental data
        # For now, placeholder for when you connect to fundamental data providers
        print("Value scanner requires fundamental data integration")
        print("Connect to NSE/BSE APIs or use third-party fundamental data providers")
        return pd.DataFrame()


def get_nse_finance_symbols():
    """Get list of NSE finance sector symbols"""
    # Common NSE finance symbols
    finance_symbols = [
        'HDFCBANK', 'ICICIBANK', 'SBIN', 'AXISBANK', 'KOTAKBANK',
        'PERSERV', 'BANKOFBARODA', 'LTF', 'INDUSINDBK', 'UBL',
        'BANKBARODA', 'CANBK', 'CITIBANK', 'IDBI', 'PNB',
        'DELTACORP', 'EDELTEISS', 'FIB', 'GRANDHYderabad', 'GRASIM',
        'ICICIPRUXI', 'IDFC', 'IDFCFIRSTB', 'LICHSUBH', 'MARICO',
        'MUTHOOT', 'PERSISTENT', 'RAJESH', 'SHIVALIK', 'SRTRANSFIN',
        'TATAMOTORS', 'UCOBANK', 'VIBRANT', 'YESBANK', 'ZUBEREALM',
        'RELIANCE', 'HINDUSTANUNILVR', 'ITC', 'DMART', 'ASIANPAINT',
        'INFY', 'TCS', 'WIPRO', 'LT', 'HCLTECH', 'TECHM', 'CSGL'
    ]
    return finance_symbols


def get_bse_sensex_symbols():
    """Get S&P BSE Sensex constituents"""
    sensex_symbols = [
        'RELIANCE', 'TCS', 'HDFCBANK', 'INFY', 'HINDUSTANUNILVR',
        'KOTAKBANK', 'ICICIBANK', 'SBIN', 'AXISBANK', 'ASIANPAINT',
        'MARICO', 'NESTLEIND', 'LT', 'M&M', 'BHARTIARTL',
        'L&T', 'ITC', 'ZEEL', 'SUNPHARMA', 'HCLTECH'
    ]
    return sensex_symbols


def create_custom_scanner():
    """Create a scanner with custom parameters"""
    scanner = StockScreener()

    # Example: Momentum scanner for NSE banks
    bank_symbols = ['HDFCBANK', 'ICICIBANK', 'SBIN', 'AXISBANK', 'KOTAKBANK']

    print("Running Momentum Scanner on Banking Stocks...")
    results = scanner.momentum_scanner(bank_symbols, top_n=5)

    if not results.empty:
        print("\nTop Momentum Stocks:")
        print(results.to_string(index=False))
    else:
        print("No results found")

    return scanner, results


if __name__ == "__main__":
    # Run the scanner
    scanner, results = create_custom_scanner()

    # Additional: Custom criteria scanner
    print("\n" + "="*60)
    print("Custom Criteria Scanner Example")

    if not results.empty:
        # Get latest prices for screening
        symbols = results['symbol'].tolist()
        scanner2 = StockScreener()

        criteria = {
            'min_volume': 1.5,  # 1.5x average volume
            'price_above_ma200': True,
            'rsi_overbought': False
        }

        print("\nRunning custom criteria scan...")
        filtered = scanner2.screen_by_criteria(symbols, criteria)
        if not filtered.empty:
            print(filtered.head(5).to_string(index=False))