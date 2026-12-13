#!/usr/bin/env python3
"""
Trading Strategy Web UI
Run: python trading_ui_server.py
Access: http://127.0.0.1:5000

Provides a simple interface to:
- Enter stock symbols for analysis
- View technical signals (RSI, MACD, MAs, Bollinger)
- Run stock screeners
- Analyze options strategies

Requires: pip install flask

Save this alongside the other .py files.
"""

from flask import Flask, request, render_template_string, jsonify
import os
import sys
import json
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

# Import our analysis modules
try:
    from stock_analysis_framework import StockAnalyzer, TechnicalAnalyzer
    ANALYSIS_AVAILABLE = True
except Exception as e:
    print(f"Analysis modules not available: {e}")
    ANALYSIS_AVAILABLE = False

app = Flask(__name__)

# Simple HTML template
TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Trading Strategy Assistant</title>
    <style>
        * { box-sizing: border-box; font-family: system-ui, sans-serif; }
        body { margin: 0; padding: 20px; background: #f5f5f5; }
        .container { max-width: 900px; margin: 0 auto; }
        h1 { color: #1a73e8; margin-bottom: 10px; }
        .card { background: white; padding: 20px; border-radius: 8px; margin-bottom: 15px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
        .input-row { display: flex; gap: 10px; margin-bottom: 15px; }
        input[type="text"] { flex: 1; padding: 12px; border: 1px solid #ddd; border-radius: 4px; font-size: 16px; }
        input[type="number"] { width: 120px; padding: 12px; border: 1px solid #ddd; border-radius: 4px; font-size: 16px; }
        button { padding: 12px 24px; background: #1a73e8; color: white; border: none; border-radius: 4px; cursor: pointer; font-size: 16px; }
        button:hover { background: #1557b0; }
        button.danger { background: #d93025; }
        button.danger:hover { background: #c5211b; }
        .signal-box { background: #f8f9fa; padding: 15px; border-radius: 4px; margin: 10px 0; }
        .signal-strong-buy { border-left: 4px solid #34a853; }
        .signal-buy { border-left: 4px solid #4caf50; }
        .signal-sell { border-left: 4px solid #d93025; }
        .signal-strong-sell { border-left: 4px solid #b71c1c; color: #b71c1c; }
        .signal-hold { border-left: 4px solid #5f6368; }
        table { width: 100%; border-collapse: collapse; margin-top: 10px; }
        th, td { padding: 10px; text-align: left; border-bottom: 1px solid #e0e0e0; }
        th { background: #f8f9fa; font-weight: 500; }
        .metrics { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 10px; }
        .metric { background: #fff3e0; padding: 12px; border-radius: 4px; text-align: center; }
        .metric-value { font-size: 24px; font-weight: bold; color: #e65100; }
        .metric-label { font-size: 12px; color: #666; }
        .status { font-size: 12px; color: #666; margin-top: 5px; }
    </style>
</head>
<body>
    <div class="container">
        <h1>??? Trading Strategy Assistant</h1>
        <p class="status">Last run: {{ timestamp }}</p>

        <div class="card">
            <h3>Analyze Stock</h3>
            <div class="input-row">
                <input type="text" id="symbol" placeholder="Enter stock symbol (e.g. RELIANCE)" value="{{ default_symbol }}">
                <input type="number" id="days" placeholder="Days" value="90" min="10" max="365">
                <button onclick="analyzeStock()">Analyze</button>
            </div>
            <div id="result" style="display:none;">
                <div class="signal-box signal-{{ signal.action|lower|replace('strong-','') }}">
                    <strong>{{ signal.action }}</strong> @ {{ signal.close|round(2) }}
                    <br><small>Reasons: {{ signal.reasons|join(', ') }}</small>
                </div>
                <table>
                    <tr><th>RSI</th><th>MACD</th><th>Support</th><th>Resistance</th></tr>
                    <tr>
                        <td>{{ rsi|round(1) }}</td>
                        <td>{{ macd_signal }}</td>
                        <td>{{ support|round(2) }}</td>
                        <td>{{ resistance|round(2) }}</td>
                    </tr>
                </table>
            </div>
        </div>

        <div class="card">
            <h3>Quick Scanner</h3>
            <button onclick="runScanner('momentum')">Momentum Scan (Banks)</button>
            <button onclick="runScanner('value')" class="danger">Value Scan</button>
            <div id="scanner-result"></div>
        </div>

        <div class="card">
            <h3>Options Strategies</h3>
            <div class="input-row">
                <input type="text" id="opt_symbol" placeholder="Symbol" value="RELIANCE">
                <input type="number" id="strike" placeholder="Spot price" value="3000" step="10">
                <button onclick="analyzeOptions()">Iron Condor</button>
            </div>
            <div id="opt-result"></div>
        </div>
    </div>

    <script>
        async function analyzeStock() {
            const symbol = document.getElementById('symbol').value.trim().toUpperCase();
            const days = document.getElementById('days').value;
            if (!symbol) return alert('Enter a symbol');

            const res = await fetch('/analyze', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({symbol, days: parseInt(days)})
            });
            const data = await res.json();

            if (data.error) return alert('Error: ' + data.error);

            document.getElementById('result').style.display = 'block';
            document.getElementById('result').innerHTML = `
                <div class="signal-box signal-${data.signal.action.toLowerCase()}">
                    <strong>${data.signal.action}</strong> @ ${data.signal.close.toFixed(2)}
                    <br><small>Reasons: ${data.signal.reasons.slice(0,3).join(', ')}</small>
                </div>
                <table>
                    <tr><th>RSI</th><th>MACD Signal</th><th>Support</th><th>Resistance</th></tr>
                    <tr>
                        <td>${data.rsi.toFixed(1)}</td>
                        <td>${data.macd_signal ? 'bullish' : 'bearish'}</td>
                        <td>${data.support.toFixed(2)}</td>
                        <td>${data.resistance.toFixed(2)}</td>
                    </tr>
                </table>
            `;
        }

        async function runScanner(type) {
            const res = await fetch('/scanner/' + type);
            const data = await res.json();
            const table = data.results ? data.results.map(r => `<tr><td>${r.symbol}</td><td>$${r.price}</td><td>${r.momentum_5d > 0 ? '+' : ''}${r.momentum_5d.toFixed(1)}%</td><td>Vol: ${r.volume_strength.toFixed(1)}x</td></tr>`).join('') : '<tr><td colspan="4">No data</td></tr>';
            document.getElementById('scanner-result').innerHTML = `<table><tr><th>Symbol</th><th>Price</th><th>Momentum 5d</th><th>Volume</th></tr>${table}</table>`;
        }

        async function analyzeOptions() {
            const symbol = document.getElementById('opt_symbol').value.trim().toUpperCase();
            const strike = parseFloat(document.getElementById('strike').value);
            const res = await fetch('/options', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({symbol, strike})});
            const data = await res.json();
            if (data.error) return alert('Error: ' + data.error);
            document.getElementById('opt-result').innerHTML = `
                <div class="signal-box">
                    <strong>Iron Condor: ${symbol}</strong><br>
                    Width: $${data.upper_strike - data.lower_strike}<br>
                    Net Credit: $${data.net_credit}<br>
                    Max Profit: $${data.max_profit}<br>
                    Max Loss: $${data.max_loss}<br>
                    Risk/Reward: ${data.risk_reward_ratio}
                </div>
            `;
        }

        // Auto-analyze on load if symbol provided
        document.getElementById('symbol').addEventListener('keypress', e => { if (e.key === 'Enter') analyzeStock(); });
        // Initial analysis
        analyzeStock();
    </script>
</body>
</html>
'''

@app.route('/')
def index():
    default = request.args.get('symbol', 'RELIANCE')
    return render_template_string(TEMPLATE, timestamp=datetime.now().strftime('%Y-%m-%d %H:%M'), default_symbol=default)

@app.route('/analyze', methods=['POST'])
def analyze():
    if not ANALYSIS_AVAILABLE:
        return jsonify({'error': 'Analysis modules not available'}), 400

    data = request.get_json()
    symbol = data.get('symbol', 'RELIANCE').upper()
    days = int(data.get('days', 90))

    try:
        analyzer = StockAnalyzer()
        df = analyzer.fetch_historical_data(symbol, datetime.now() - timedelta(days=days), datetime.now())
        if 'close' not in df.columns or len(df) < 50:
            return jsonify({'error': 'Insufficient data'}), 400

        tech = TechnicalAnalyzer(df)
        signals = tech.generate_signals()
        latest = signals[-1] if signals else signals[0]

        return jsonify({
            'symbol': symbol,
            'price': df['close'].iloc[-1],
            'signal': latest,
            'rsi': df['rsi'].iloc[-1],
            'macd_signal': 'bullish' if df['macd'].iloc[-1] > df['macd_signal'].iloc[-1] else 'bearish',
            'support': df['support'].iloc[-1],
            'resistance': df['resistance'].iloc[-1],
            'buy_score': latest.get('buy_score', 0),
            'sell_score': latest.get('sell_score', 0),
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/scanner/momentum')
def scanner_momentum():
    if not ANALYSIS_AVAILABLE:
        return jsonify({'error': 'Analysis modules not available'}), 400

    from stock_screener import StockScreener
    bank_symbols = ['HDFCBANK', 'ICICIBANK', 'SBIN', 'AXISBANK', 'KOTAKBANK', 'PERSERV', 'BANKOFBARODA']

    scanner = StockScreener()
    results = scanner.momentum_scanner(bank_symbols, top_n=5)

    return jsonify({'results': results.to_dict('records') if not results.empty else []})

@app.route('/options', methods=['POST'])
def options_iron_condor():
    if not ANALYSIS_AVAILABLE:
        return jsonify({'error': 'Analysis modules not available'}), 400

    from options_analyzer import OptionsAnalyzer
    data = request.get_json()
    symbol = data.get('symbol', 'RELIANCE').upper()
    strike = float(data.get('strike', 3000))

    analyzer = OptionsAnalyzer()
    result = analyzer.iron_conda_analysis(symbol, strike - 200, strike + 200)
    return jsonify(result)

@app.route('/health')
def health():
    return jsonify({'status': 'ok', 'modules': ANALYSIS_AVAILABLE})

if __name__ == '__main__':
    print("Starting Trading UI on http://127.0.0.1:5000")
    print("Press Ctrl+C to stop")
    app.run(host='127.0.0.1', port=5000, debug=False)