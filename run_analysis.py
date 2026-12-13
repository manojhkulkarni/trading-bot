#!/usr/bin/env python3
"""
Trading Strategy Interactive CLI
Run: python run_analysis.py
Provides a text-based interface for stock analysis without needing Flask.
"""

from datetime import datetime, timedelta
import sys
import os

# Ensure the script directory is in path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Simple terminal UI
def clear_screen():
    os.system('cls' if os.name == 'nt' else 'clear')

def main():
    clear_screen()
    print("=" * 60)
    print("         Trading Strategy Assistant")
    print("=" * 60)

    try:
        from stock_analysis_framework import StockAnalyzer, TechnicalAnalyzer
    except ImportError as e:
        print(f"Error loading analysis modules: {e}")
        return

    analyzer = StockAnalyzer()

    print("\nChoose an option:")
    print("1. Analyze a stock symbol")
    print("2. Run momentum scanner on banks")
    print("3. Run momentum scanner on all symbols")
    print("4. Exit")

    choice = input("\nEnter choice (1-4): ").strip()

    if choice == "1":
        symbol = input("Enter stock symbol (e.g. RELIANCE): ").strip().upper()
        if not symbol:
            print("No symbol entered!")
            return

        days = input("Days to analyze (default 90): ").strip()
        days = int(days) if days else 90

        print(f"\nAnalyzing {symbol} for last {days} days...")

        # Get market data - use sample data for demo if no real data
        df = analyzer.fetch_historical_data(symbol, datetime.now() - timedelta(days=days), datetime.now())

        if len(df) < 50:
            print("Insufficient data, using simulated data for analysis...")
            df = analyzer._generate_sample_data(days=days)

        tech = TechnicalAnalyzer(df)
        signals = tech.generate_signals()

        if signals:
            latest = signals[-1]
            print("\n" + "=" * 60)
            print(f"   ANALYSIS RESULTS: {symbol}")
            print("=" * 60)
            print(f"Current Price:     {latest['close']:.2f}")
            print(f"MA20:             {tech.df['ma_20'].iloc[-1]:.2f}")
            print(f"MA50:             {tech.df['ma_50'].iloc[-1]:.2f}")
            print(f"RSI:              {tech.df['rsi'].iloc[-1]:.1f}")
            print(f"\n >>> {latest['action']} <<< ".center(60, "="))
            print(f"\nTop reasons:")
            for r in latest['reasons'][:5]:
                print(f"  • {r}")
            print("=" * 60)
        else:
            print("No strong signals generated yet.")

    elif choice == "2":
        bank_symbols = ['HDFCBANK', 'ICICIBANK', 'SBIN', 'AXISBANK', 'KOTAKBANK', 'PERSERV', 'BANKOFBARODA']

        print("\nMomentum Scan - Banks")
        print("-" * 40)

        from stock_screener import StockScreener
        scanner = StockScreener()
        results = scanner.momentum_scanner(bank_symbols, top_n=5)

        if not results.empty:
            for _, row in results.iterrows():
                print(f"{row['symbol']}: ${row['price']} | 5d: {row['momentum_5d']:+.1f}% | Vol: {row['volume_strength']:.1f}x")

    elif choice == "3":
        all_symbols = ['RELIANCE', 'TCS', 'INFY', 'HDFCBANK', 'SBIN', 'MARICO', 'NESTLEIND', 'LT', 'ITC', 'HUL']

        print("\nFull Portfolio Scan")
        print("-" * 40)

        from stock_screener import StockScreener
        scanner = StockScreener()
        results = scanner.momentum_scanner(all_symbols, top_n=10)

        if not results.empty:
            for _, row in results.iterrows():
                print(f"{row['symbol']}: ${row['price']} | 5d: {row['momentum_5d']:+.1f}% | Vol: {row['volume_strength']:.1f}x")

    print("\nDone!")

if __name__ == "__main__":
    main()