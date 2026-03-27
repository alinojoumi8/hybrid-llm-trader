# Hybrid LLM Trader 🤖📈 v1.1

A production-ready multi-agent LLM-powered trading system with **multi-strategy support** and **automatic regime detection**.

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)](https://fastapi.tiangolo.com)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

## 🆕 What's New in v1.1

### Multi-Strategy Framework
- **3 Trading Strategies** running simultaneously
- **Automatic Strategy Selection** based on market regime
- **Weighted Signal Combination** for optimal decisions
- **Strategy Performance Tracking**

### New Strategies

#### 1. Smart Money Following (Trend Following)
- COT positioning (commercial vs speculators)
- Technical indicators (RSI, MACD)
- Options flow signals

#### 2. Macro Event Trading (Event-Driven)
- FOMC, NFP, CPI releases
- Pre-event positioning (24h before)
- Post-event momentum capture

#### 3. Sentiment Trading (Contrarian + Momentum)
- Fear & Greed index extremes
- Contrarian signals at extremes
- Momentum on sentiment shifts

### Market Regime Detection
Automatically detects:
- 📊 **Trending** markets → Smart Money strategy
- 📅 **Event Risk** periods → Macro Event strategy  
- 😰 **Sentiment Extremes** → Sentiment strategy
- ⚠️ **High Volatility** → Risk-off mode

---

## Quick Start

### 1. Installation

```bash
cd hybrid-llm-trader
pip install -r requirements.txt
```

### 2. Run Demos

```bash
# Multi-strategy analysis
python main.py --mode multi-strategy --symbol BTCUSD

# Macro event demo
python main.py --mode macro

# Sentiment demo
python main.py --mode sentiment --symbol BTCUSD

# Regime detection
python main.py --mode regime --symbol XAUUSD

# Demo scenarios
python main.py --mode scenario --scenario fomc
python main.py --mode scenario --scenario extreme_fear
python main.py --mode scenario --scenario alignment

# Run all demos
python main.py --mode all

# Start API server
python main.py --mode api
```

### 3. API Usage

```bash
# List strategies
curl http://localhost:8000/api/strategies

# Multi-strategy analysis
curl http://localhost:8000/api/strategies/analyze/BTCUSD

# Get current regime
curl http://localhost:8000/api/strategies/regime?symbol=XAUUSD

# Economic calendar
curl http://localhost:8000/api/economic-calendar

# Dashboard summary
curl http://localhost:8000/api/dashboard/summary
```

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Hybrid LLM Trader v1.1                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │  Smart Money │  │  Macro Event │  │   Sentiment  │          │
│  │  Following   │  │   Trading    │  │   Trading    │          │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘          │
│         │                 │                 │                   │
│         └─────────────────┼─────────────────┘                   │
│                           ▼                                     │
│  ┌──────────────────────────────────────────────────────┐      │
│  │           Strategy Manager (Weighted)                │      │
│  │      Combines signals using regime-based weights     │      │
│  └────────────────────────┬─────────────────────────────┘      │
│                           ▼                                     │
│  ┌──────────────────────────────────────────────────────┐      │
│  │          Market Regime Detector                      │      │
│  │    Auto-selects strategy based on conditions         │      │
│  └────────────────────────┬─────────────────────────────┘      │
│                           ▼                                     │
│  ┌──────────────────────────────────────────────────────┐      │
│  │          Paper Trading Engine                        │      │
│  └────────────────────────┬─────────────────────────────┘      │
│                           ▼                                     │
│  ┌──────────────────────────────────────────────────────┐      │
│  │            FastAPI REST Server                       │      │
│  └──────────────────────────────────────────────────────┘      │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## Strategy Framework

### Strategy Allocation by Regime

| Market Condition | Smart Money | Macro Event | Sentiment | Position Size |
|-----------------|-------------|-------------|-----------|---------------|
| **Normal/Trending** | 70% | 10% | 20% | 100% |
| **Event Risk (48h)** | 20% | 60% | 20% | 50% |
| **Sentiment Extreme** | 20% | 0% | 80% | 75% |
| **High Volatility** | 30% | 0% | 20% | 50% |

### Signal Combination

```python
# Weighted average of all strategy signals
final_signal = weighted_average(
    smart_money_signal * 0.7,
    macro_event_signal * 0.1,
    sentiment_signal * 0.2
)

# Minimum threshold to trigger trade
if final_confidence > 0.4:
    execute_trade()
```

---

## Demo Scenarios

### Scenario A: FOMC Rate Decision
```bash
python main.py --mode scenario --scenario fomc
```
- **Setup**: FOMC rate decision in 24 hours
- **Expected**: Rate cut = bullish for gold
- **Strategy**: Enter long 24h before, add on confirmation

### Scenario B: Extreme Fear in Crypto
```bash
python main.py --mode scenario --scenario extreme_fear
```
- **Setup**: BTC sentiment drops to 15/100 (extreme fear)
- **Strategy**: Contrarian buy, hold until sentiment recovers to 50

### Scenario C: COT + Sentiment Alignment
```bash
python main.py --mode scenario --scenario alignment
```
- **Setup**: Commercials long (COT) + Extreme fear + Oversold RSI
- **Strategy**: Max conviction long, 2% risk

### Scenario D: Macro Surprise
```bash
python main.py --mode scenario --scenario macro_surprise
```
- **Setup**: NFP +100K vs +200K expected
- **Strategy**: Short USD pairs, long Gold on USD weakness

---

## API Endpoints

### Multi-Strategy
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/strategies` | GET | List all strategies |
| `/api/strategies/analyze/{symbol}` | GET | Run all strategies |
| `/api/strategies/signals/{symbol}` | GET | Get all signals |
| `/api/strategies/regime` | GET | Get current regime |
| `/api/strategies/performance` | GET | Strategy comparison |

### Economic Calendar
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/economic-calendar` | GET | Economic events |
| `/api/economic-calendar/next-event` | GET | Next major event |

### Dashboard
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/dashboard/summary` | GET | Full dashboard data |

### Paper Trading
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/paper-trade/start` | POST | Start session |
| `/api/paper-trade/portfolio` | GET | Get portfolio |
| `/api/paper-trade/execute` | POST | Execute trade |
| `/api/paper-trade/performance` | GET | Get metrics |

See [API.md](API.md) for full documentation.

---

## Strategy Details

### 1. Smart Money Following
**Best for**: Trending markets, medium-term holds

**Signals:**
- COT commercial positioning (>65% = extreme)
- RSI oversold/overbought
- MACD crossovers

**Entry:**
```python
IF cot_commercial_long > 65% AND rsi < 30:
    → BUY (conviction: HIGH)
```

### 2. Macro Event Trading
**Best for**: Event-driven volatility, short-term trades

**Events Tracked:**
- FOMC Rate Decisions
- Non-Farm Payrolls
- CPI (MoM & YoY)
- GDP Releases
- Unemployment Rate

**Phases:**
1. **Pre-event** (24h before): Small position (25%), tight stop (0.5%)
2. **Event window** (1h): Wide stops, await data
3. **Post-event** (4h): Follow momentum, take profit at 2R

### 3. Sentiment Trading
**Best for**: Contrarian opportunities, sentiment extremes

**Approaches:**
- **Contrarian**: Buy extreme fear (<20), sell extreme greed (>80)
- **Momentum**: Follow sentiment shifts from extreme to neutral

**Data Sources:**
- Fear & Greed Index (0-100)
- Social sentiment (Twitter, Reddit)
- VIX (fear gauge)
- Put/Call ratio

---

## Configuration

### Environment Variables
```bash
# Data APIs
export ALPHA_VANTAGE_API_KEY="your_key"
export MARKET_INTEL_DB_PATH="./data/market_intel.db"

# LLM APIs
export OPENAI_API_KEY="your_key"
export ANTHROPIC_API_KEY="your_key"
export DEEPSEEK_API_KEY="your_key"
```

### Strategy Weights (config/config.yaml)
```yaml
strategies:
  smart_money_following:
    weight: 0.4
  macro_event:
    weight: 0.3
  sentiment:
    weight: 0.3
    
  # Signal thresholds
  min_signals_for_buy: 3
  min_signals_for_sell: 3
```

---

## Project Structure

```
hybrid-llm-trader/
├── agents/                    # Multi-agent system
├── data/                      
│   ├── market_data.py         # Alpha Vantage
│   ├── cot_data.py            # COT data
│   ├── sentiment_data.py      # Fear & Greed
│   └── economic_calendar.py   # Macro events ← NEW
├── strategies/                
│   ├── smart_money_strategy.py
│   ├── macro_event_strategy.py    ← NEW
│   ├── sentiment_strategy.py      ← NEW
│   ├── regime_detector.py         ← NEW
│   └── strategy_manager.py        ← NEW
├── engine/
│   ├── decision_engine.py
│   └── paper_trading_engine.py
├── api/
│   └── server.py              # Extended with new endpoints
├── config/
│   └── config.yaml
├── main.py                    # Extended with new demos
├── README.md                  # This file
├── API.md                     # Full API docs
└── requirements.txt
```

---

## Testing

```bash
# Test imports
python3 -c "from strategies import get_strategy_manager; print('✅ OK')"

# Run all demos
python main.py --mode all

# Test API (with server running)
curl http://localhost:8000/api/strategies/analyze/BTCUSD | jq
```

---

## Performance Tracking

The system tracks each strategy's performance:
- Total signals generated
- Buy/Sell signal distribution
- Win rate
- Average return per signal

Access via:
```bash
curl http://localhost:8000/api/strategies/performance
```

---

## Roadmap

### v1.1 (Current)
- ✅ Multi-strategy framework
- ✅ Macro Event Trading
- ✅ Sentiment Trading
- ✅ Regime Detection
- ✅ Economic Calendar

### v1.2 (Planned)
- 🔄 Backtesting engine
- 🔄 Strategy optimization
- 🔄 Live trading integration
- 🔄 Next.js dashboard

### v1.3 (Future)
- 📅 Machine learning signal enhancement
- 📅 Portfolio optimization (MPT)
- 📅 Options flow integration
- 📅 On-chain data

---

## License

MIT License

---

## Disclaimer

This software is for educational and research purposes only. Not financial advice. Trading involves significant risk. Past performance does not guarantee future results.

---

## Acknowledgments

This project combines insights from:
- [AI-Trader](https://github.com/HKUDS/AI-Trader) by HKU
- [TradingAgents](https://github.com/TauricResearch/TradingAgents) by TauricResearch
- [LLM-TradeBot](https://github.com/EthanAlgoX/LLM-TradeBot) by EthanAlgoX
