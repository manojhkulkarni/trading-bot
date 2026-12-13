#!/usr/bin/env python3
"""
Options Analysis Module - For analyzing Indian stock options
Part of the Indian Stock Analysis Framework
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

# Import from main framework
from stock_analysis_framework import StockAnalyzer, TechnicalAnalyzer

try:
    from scipy.stats import norm
    from scipy import stats
    SCIPY_AVAILABLE = True
except ImportError:
    SCIPY_AVAILABLE = False


class OptionsAnalyzer:
    """Analyze stock options for strategies and risk management"""

    def __init__(self, kite_client=None):
        self.kite = kite_client
        self.analyzer = StockAnalyzer(kite_client)

    def black_scholes(self, S, K, T, r, sigma, option_type='call'):
        """
        Calculate Black-Scholes option price

        Args:
            S: Spot price
            K: Strike price
            T: Time to expiry (in years)
            r: Risk-free rate
            sigma: Volatility
            option_type: 'call' or 'put'

        Returns:
            Option price and Greeks
        """

        if T <= 0 or sigma <= 0:
            return 0, {}

        d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
        d2 = d1 - sigma * np.sqrt(T)

        if option_type == 'call':
            price = S * norm.cdf(d1) - K * np.exp(-r * T) * norm.cdf(d2)
        else:
            price = K * np.exp(-r * T) * norm.cdf(-d2) - S * norm.cdf(-d1)

        # Greeks
        greeks = {
            'delta': norm.cdf(d1) if option_type == 'call' else norm.cdf(d1) - 1,
            'gamma': norm.pdf(d1) / (S * sigma * np.sqrt(T)),
            'theta': -S * norm.pdf(d1) * sigma / (2 * np.sqrt(T)) - \
                       r * K * np.exp(-r * T) * norm.cdf(d2 if option_type == 'call' else -d2),
            'vega': S * norm.pdf(d1) * np.sqrt(T),
            'rho': K * T * np.exp(-r * T) * norm.cdf(d2 if option_type == 'call' else -d2)
        }

        return price, greeks

    def implied_volatility(self, S, K, T, r, market_price, option_type='call', tol=1e-5):
        """Calculate implied volatility using Newton-Raphson method"""

        if not SCIPY_AVAILABLE:
            return None, "scipy not available"

        # Initial guess
        sigma = 0.2

        for _ in range(100):
            price, _ = self.black_scholes(S, K, T, r, sigma, option_type)

            if abs(price - market_price) < tol:
                return sigma, "Converged"

            # Numerical derivative
            _, greeks = self.black_scholes(S, K, T, r, sigma + 0.01, option_type)
            vega = greeks['vega']

            if vega < 1e-10:
                break

            sigma = sigma - (price - market_price) / vega

            if sigma <= 0.001:
                sigma = 0.001
            elif sigma >= 5:
                sigma = 5

        return sigma, "Max iterations reached"

    def option_chain_analysis(self, symbol, expiry_days=None):
        """
        Analyze option chain for a symbol

        Note: This requires Zerodha API access. Returns sample structure.
        """

        if self.kite is None:
            return self._sample_option_chain(symbol)

        try:
            # Get option chain
            option_chain = self.kite.option_chain(symbol, expiry_days)

            if option_chain:
                # Process the option chain
                ce_data = []  # Call options
                pe_data = []  # Put options

                for row in option_chain:
                    if 'strike' in row:
                        ce_data.append({
                            'strike': row.get('strike', 0),
                            'price': row.get('celtp', 0),
                            'oi': row.get('ceoi', 0),
                            'volume': row.get('cevol', 0),
                            'implied_vol': row.get('ceiv', 0)
                        })
                        pe_data.append({
                            'strike': row.get('strike', 0),
                            'price': row.get('peltp', 0),
                            'oi': row.get('peoi', 0),
                            'volume': row.get('pevol', 0),
                            'implied_vol': row.get('peiv', 0)
                        })

                return {'call': pd.DataFrame(ce_data), 'put': pd.DataFrame(pe_data)}

        except Exception as e:
            print(f"Error fetching option chain: {e}")

        return self._sample_option_chain(symbol)

    def _sample_option_chain(self, symbol):
        """Generate sample option chain for demonstration"""
        # Get current price
        analyzer = StockAnalyzer(self.kite)
        df = analyzer.fetch_historical_data(symbol, datetime.now() - timedelta(days=10), datetime.now())

        if 'close' not in df.columns or len(df) == 0:
            spot_price = 100
        else:
            spot_price = df['close'].iloc[-1]

        strikes = [int(spot_price * (1 + 0.02 * i)) for i in range(-10, 11)]

        option_data = []
        for strike in strikes:
            # Generate realistic implied vols and OI
            iv = 0.15 + np.random.random() * 0.1 + 0.05 * abs(strike - spot_price) / spot_price

            call_iv = max(0.1, iv + np.random.randn() * 0.02)
            put_iv = max(0.1, iv + np.random.randn() * 0.02)

            call_oi = max(0, int(np.random.exponential(5000) * (10 - abs(strike - spot_price) / spot_price * 20)))
            put_oi = max(0, int(np.random.exponential(3000) * (8 - abs(strike - spot_price) / spot_price * 15)))

            option_data.append({
                'strike': strike,
                'call_price': round(spot_price + strike * 0.1, 2),
                'put_price': round(0.5 * strike, 2),
                'call_iv': round(call_iv, 4),
                'put_iv': round(put_iv, 4),
                'call_oi': call_oi,
                'put_oi': put_oi,
                'spot_price': round(spot_price, 2)
            })

        return pd.DataFrame(option_data)

    def calculate_strategy_pnl(self, symbol, strike, expiry, position, quantity=1):
        """
        Calculate P&L for different option strategies

        Args:
            symbol: Stock symbol
            strike: Strike price
            expiry: Expiry date
            position: Dict with position details
                     e.g., {'buy_call': 1, 'sell_call': 0, 'buy_put': 0, 'sell_put': 1}

        Returns:
            PnL DataFrame
        """
        df = self._generate_pnl_scenario(symbol, strike, position, quantity)
        return df

    def _generate_pnl_scenario(self, symbol, strike, position, quantity):
        """Generate profit/loss scenario for options strategy"""
        df = self.analyzer.fetch_historical_data(
            symbol,
            datetime.now() - timedelta(days=60),
            datetime.now() + timedelta(days=30)
        )

        if 'close' not in df.columns:
            # Generate sample scenarios
            prices = np.linspace(strike * 0.5, strike * 1.5, 100)
        else:
            prices = np.linspace(df['low'].min(), df['high'].max(), 100)

        # Calculate option payoffs
        call_payoff = np.maximum(prices - strike, 0)
        put_payoff = np.maximum(strike - prices, 0)

        # Net position payoff
        long_calls = position.get('buy_call', 0) * call_payoff
        short_calls = position.get('sell_call', 0) * -call_payoff
        long_puts = position.get('buy_put', 0) * put_payoff
        short_puts = position.get('sell_put', 0) * -put_payoff

        total_payoff = long_calls + short_calls + long_puts + short_puts
        total_cost = (position.get('buy_call', 0) + position.get('buy_put', 0)) * strike * 0.1

        pnl = total_payoff - total_cost

        return pd.DataFrame({
            'price': prices,
            'payoff': pnl,
            'break_even': strike + total_cost if position.get('buy_call') else strike - total_cost
        })

    def iron_conda_analysis(self, symbol, lower_strike, upper_strike, quantity=1):
        """
        Analyze Iron Condor strategy

        Short put below lower strike
        Short call above upper strike
        Long put at lower strike
        Long call at upper strike
        """
        # Get current price
        df = self.analyzer.fetch_historical_data(symbol, datetime.now() - timedelta(days=30), datetime.now())

        if 'close' in df.columns and len(df) > 0:
            spot = df['close'].iloc[-1]
        else:
            spot = (lower_strike + upper_strike) / 2

        # Calculate premiums (simplified)
        width = upper_strike - lower_strike
        put_premium = 0.03 * width  # Simplified premium calculation
        call_premium = 0.03 * width

        # Net credit
        net_credit = (put_premium + call_premium) * 2 * quantity

        # Maximum profit
        max_profit = net_credit

        # Maximum loss
        max_loss = (width - net_credit) * quantity

        # Breakeven points
        lower_be = lower_strike - put_premium
        upper_be = upper_strike + call_premium

        return {
            'symbol': symbol,
            'spot_price': round(spot, 2),
            'lower_strike': lower_strike,
            'upper_strike': upper_strike,
            'net_credit': round(net_credit, 2),
            'max_profit': round(max_profit, 2),
            'max_loss': round(max_loss, 2),
            'lower_breakeven': round(lower_be, 2),
            'upper_breakeven': round(upper_be, 2),
            'risk_reward_ratio': round(max_profit / max_loss, 2) if max_loss > 0 else float('inf')
        }

    def calendar_spread_analysis(self, symbol, near_expiry, far_expiry, strike, quantity=1):
        """
        Analyze Calendar Spread strategy
        Buy longer-dated option, sell shorter-dated option at same strike
        """
        df_near = self.analyzer.fetch_historical_data(symbol, datetime.now() - timedelta(days=90), datetime.now())
        df_far = self.analyzer.fetch_historical_data(symbol, datetime.now() - timedelta(days=365), datetime.now())

        # Get implied volatilities
        iv_near = 0.15 if len(df_near) > 0 else 0.15
        iv_far = 0.18 if len(df_far) > 0 else 0.18

        if 'close' in df_near.columns and len(df_near) > 0:
            spot = df_near['close'].iloc[-1]
        else:
            spot = strike

        # Simplified theta decay advantage
        theta_advantage = (iv_far - iv_near) * 0.05  # Premium decay benefit

        return {
            'symbol': symbol,
            'strike': strike,
            'spot_price': spot,
            'near_expiry_iv': round(iv_near, 4),
            'far_expiry_iv': round(iv_far, 4),
            'volatility_skew': round(iv_far - iv_near, 4),
            'theta_advantage': round(theta_advantage, 4),
            'best_for': 'Mean reversion or volatility decline' if iv_far > iv_near else 'Volatility increase'
        }


def suggest_strategies(symbol, current_price):
    """
    Suggest options strategies based on market outlook

    Args:
        symbol: Stock symbol
        current_price: Current stock price
    """
    strategies = {
        'bullish': {
            'name': 'Bull Call Spread',
            'setup': 'Buy lower strike call, sell higher strike call',
            'max_profit': f'{(current_price * 0.05):.2f}% upside',
            'break_even': f'{current_price * 0.98:.2f}'
        },
        'bearish': {
            'name': 'Bear Put Spread',
            'setup': 'Buy higher strike put, sell lower strike put',
            'max_profit': f'{(current_price * 0.05):.2f}% downside',
            'break_even': f'{current_price * 1.02:.2f}'
        },
        'neutral': {
            'name': 'Iron Condor',
            'setup': 'Sell OTM call and put, buy further OTM for protection',
            'max_profit': 'Premium received',
            'break_even': f'Between {current_price * 0.95:.2f} and {current_price * 1.05:.2f}'
        },
        'volatility': {
            'name': 'Long Straddle',
            'setup': 'Buy ATM call and put',
            'use_case': 'Large price movement expected',
            'max_loss': 'Premium paid'
        }
    }

    return strategies


if __name__ == "__main__":
    # Example usage
    print("Options Analyzer")
    print("=" * 50)

    analyzer = OptionsAnalyzer()

    # Sample Iron Condor analysis
    print("\nIron Condor Analysis for RELIANCE:")
    iron_condor = analyzer.iron_conda_analysis('RELIANCE', 3000, 3200)
    for key, value in iron_condor.items():
        print(f"  {key}: {value}")

    # Calendar spread analysis
    print("\nCalendar Spread Analysis:")
    cal_spread = analyzer.calendar_spread_analysis('RELIANCE', '2024-01-25', '2024-02-29', 3000)
    for key, value in cal_spread.items():
        print(f"  {key}: {value}")

    # Strategy suggestions
    print("\nStrategy Suggestions for RELIANCE at current price:")
    suggestions = suggest_strategies('RELIANCE', 3000)
    for outlook, strat in suggestions.items():
        print(f"\n{outlook.upper()} outlook:")
        print(f"  Strategy: {strat['name']}")
        print(f"  Setup: {strat['setup']}")