# Hybrid LLM Trader API Documentation v1.1

## Base URL
```
http://localhost:8000
```

## Overview

This API provides multi-strategy LLM-powered trading analysis with:
- **3 Trading Strategies**: Smart Money, Macro Event, Sentiment
- **Market Regime Detection**: Automatic strategy selection
- **Economic Calendar**: Macro event tracking
- **Paper Trading**: Virtual portfolio simulation

---

## Multi-Strategy Endpoints

### GET `/api/strategies`
List all available trading strategies.

**Response:**
```json
{
  "strategies": [
    {
      "id": "smart_money",
      "name": "Smart Money Following",
      "description": "Combines COT, technical, and sentiment signals",
      "signals": ["cot", "technical", "options"]
    },
    {
      "id": "macro_event",
      "name": "Macro Event Trading",
      "description": "Trades around FOMC, NFP, CPI releases",
      "signals": ["economic_calendar", "historical_impact"]
    },
    {
      "id": "sentiment",
      "name": "Sentiment Trading",
      "description": "Contrarian and momentum based on fear/greed",
      "signals": ["fear_greed", "social_sentiment", "contrarian"]
    }
  ]
}
```

### GET `/api/strategies/analyze/{symbol}`
Run all strategies and get combined analysis.

**Response:**
```json
{
  "symbol": "BTCUSD",
  "timestamp": "2026-02-12T13:45:00",
  "regime": {
    "regime": "trending_up",
    "description": "Normal market conditions",
    "confidence": 0.6,
    "recommended_strategy": "smart_money",
    "strategy_weights": {
      "smart_money": 0.7,
      "macro_event": 0.1,
      "sentiment": 0.2
    },
    "position_size_adjustment": 1.0,
    "risk_level": "NORMAL"
  },
  "combined_signal": {
    "overall_signal": "buy",
    "confidence": 0.65,
    "buy_score": 0.65,
    "sell_score": 0.15,
    "threshold": 0.4,
    "position_size_adjustment": 1.0,
    "strategy_breakdown": [
      {
        "strategy": "smart_money",
        "signal": "buy",
        "confidence": 0.7,
        "weight": 0.7,
        "weighted_score": 0.49
      }
    ],
    "reason": "BUY signal from 2 strategies: smart_money (70%), sentiment (55%)"
  },
  "individual_signals": {
    "smart_money": { ... },
    "macro_event": { ... },
    "sentiment": { ... }
  },
  "performance": {
    "smart_money": {
      "strategy": "smart_money",
      "total_signals": 5,
      "buy_signals": 3,
      "sell_signals": 1,
      "win_rate": 0.67,
      "avg_return": 0.023
    }
  }
}
```

### GET `/api/strategies/signals/{symbol}`
Get signals from all strategies.

**Response:**
```json
{
  "symbol": "BTCUSD",
  "timestamp": "2026-02-12T13:45:00",
  "regime": { ... },
  "signals": {
    "smart_money": {
      "signals": {
        "cot": { "type": "bullish", "strength": 0.7 },
        "technical": { "type": "bullish", "strength": 0.6 }
      },
      "summary": {
        "overall_signal": "buy",
        "confidence": 0.65
      }
    },
    "macro_event": { ... },
    "sentiment": { ... }
  },
  "combined": {
    "overall_signal": "buy",
    "confidence": 0.65
  }
}
```

### GET `/api/strategies/regime`
Get current market regime.

**Query Parameters:**
- `symbol` (optional): Symbol to analyze (default: BTCUSD)

**Response:**
```json
{
  "symbol": "BTCUSD",
  "timestamp": "2026-02-12T13:45:00",
  "regime": {
    "regime": "event_risk",
    "description": "Major event approaching: FOMC Rate Decision in 24h",
    "confidence": 0.85,
    "recommended_strategy": "macro_event",
    "strategy_weights": {
      "smart_money": 0.2,
      "macro_event": 0.6,
      "sentiment": 0.2
    },
    "position_size_adjustment": 0.5,
    "risk_level": "ELEVATED"
  },
  "description": "Market Regime Analysis..."
}
```

### GET `/api/strategies/performance`
Get strategy performance comparison.

**Response:**
```json
{
  "current_regime": { ... },
  "strategy_performance": {
    "smart_money": {
      "strategy": "smart_money",
      "total_signals": 10,
      "buy_signals": 6,
      "sell_signals": 2,
      "win_rate": 0.65,
      "avg_return": 0.018
    },
    "macro_event": { ... },
    "sentiment": { ... }
  },
  "active_strategies": ["smart_money", "sentiment"],
  "total_signals_generated": 25
}
```

---

## Economic Calendar Endpoints

### GET `/api/economic-calendar`
Get economic calendar events.

**Query Parameters:**
- `days` (int, optional): Days to look ahead (1-30, default: 7)

**Response:**
```json
{
  "events": [
    {
      "name": "FOMC Rate Decision",
      "currency": "USD",
      "timestamp": "2026-02-15T14:00:00",
      "impact": "HIGH",
      "forecast": 5.25,
      "previous": 5.5,
      "actual": null,
      "typical_volatility": 1.5,
      "historical_bias": "bullish"
    }
  ],
  "upcoming_48h": [...],
  "high_impact_48h": [...],
  "event_risk_level": true,
  "volatility_expectation": 0.75
}
```

### GET `/api/economic-calendar/next-event`
Get next major economic event.

**Response:**
```json
{
  "has_event": true,
  "event": {
    "name": "Non-Farm Payrolls",
    "timestamp": "2026-02-14T08:30:00",
    "impact": "HIGH",
    "historical_bias": "bearish"
  },
  "hours_until": 42.5
}
```

---

## Dashboard Endpoints

### GET `/api/dashboard/summary`
Get comprehensive dashboard summary.

**Query Parameters:**
- `symbol` (optional): Symbol to analyze (default: BTCUSD)

**Response:**
```json
{
  "timestamp": "2026-02-12T13:45:00",
  "symbol": "BTCUSD",
  "signal": {
    "action": "buy",
    "confidence": 0.65,
    "strength": 65,
    "reason": "BUY signal from 2 strategies"
  },
  "regime": {
    "type": "trending_up",
    "risk_level": "NORMAL",
    "position_adjustment": 1.0
  },
  "portfolio": {
    "cash": 80002.02,
    "total_value": 99999.70,
    "positions": {...}
  },
  "economic_calendar": {
    "next_event": {...},
    "event_risk": false
  },
  "sentiment": {
    "index": 69,
    "classification": "greed"
  },
  "active_strategies": ["smart_money", "macro_event", "sentiment"],
  "strategy_performance": {...}
}
```

---

## Individual Strategy Endpoints

### GET `/api/signals/{symbol}`
Get signals from a specific strategy.

**Query Parameters:**
- `strategy` (string, required): Strategy name (`smart_money`, `macro_event`, `sentiment`)

**Example:**
```bash
curl "http://localhost:8000/api/signals/BTCUSD?strategy=macro_event"
```

---

## Strategy Logic

### Smart Money Following
**Triggers:** COT positioning + Technical + Sentiment
```python
IF cot_commercial_long > 65% AND rsi < 30:
    → BUY (high conviction)
IF cot_commercial_short > 65% AND rsi > 70:
    → SELL (high conviction)
```

### Macro Event Trading
**Triggers:** FOMC, NFP, CPI releases
```python
# 24h before event
IF event_impact == "HIGH" AND historical_bias == "bullish":
    → Enter 25% position
    → Tight stop (0.5%)

# Post-event (within 1h)
IF actual > forecast AND surprise > threshold:
    → Follow momentum
    → Take profit at 2R
```

### Sentiment Trading
**Triggers:** Fear & Greed extremes
```python
# Contrarian approach
IF fear_greed < 20 (Extreme Fear):
    → BUY (contrarian)
    → Scale in over 3 days

IF fear_greed > 80 (Extreme Greed):
    → SELL (contrarian)

# Momentum approach
IF sentiment_shifts_from_extreme_to_neutral:
    → Follow momentum
```

---

## Regime Detection

The system automatically selects strategies based on market conditions:

| Regime | Trigger | Primary Strategy | Position Size |
|--------|---------|-----------------|---------------|
| **HIGH_VOLATILITY** | VIX > 35 | Risk-off | 50% |
| **EVENT_RISK** | Major event in 48h | Macro Event | 50% |
| **SENTIMENT_EXTREME** | FG < 20 or > 80 | Sentiment | 75% |
| **TRENDING** | Normal conditions | Smart Money | 100% |

---

## Demo Scenarios

### Scenario A: FOMC Rate Decision
```bash
python main.py --mode scenario --scenario fomc
```
Expected: Bullish for gold on rate cut

### Scenario B: Extreme Fear
```bash
python main.py --mode scenario --scenario extreme_fear
```
Expected: Contrarian buy on sentiment extreme

### Scenario C: Signal Alignment
```bash
python main.py --mode scenario --scenario alignment
```
Expected: Max conviction when multiple signals align

### Scenario D: Macro Surprise
```bash
python main.py --mode scenario --scenario macro_surprise
```
Expected: Momentum trade on data surprise

---

## Example Workflows

### 1. Multi-Strategy Analysis
```python
import requests

# Get combined analysis
response = requests.get("http://localhost:8000/api/strategies/analyze/BTCUSD")
data = response.json()

print(f"Signal: {data['combined_signal']['overall_signal']}")
print(f"Confidence: {data['combined_signal']['confidence']}")
print(f"Regime: {data['regime']['regime']}")
```

### 2. Check Economic Calendar
```python
# Get upcoming events
response = requests.get("http://localhost:8000/api/economic-calendar")
data = response.json()

for event in data['high_impact_48h']:
    print(f"{event['name']}: {event['hours_until']}h")
```

### 3. Execute Trade with Strategy Signal
```python
# Get signal
response = requests.get("http://localhost:8000/api/strategies/analyze/XAUUSD")
data = response.json()

signal = data['combined_signal']
if signal['overall_signal'] == 'buy':
    # Calculate position size
    adjustment = signal['position_size_adjustment']
    quantity = 0.1 * adjustment
    
    # Execute
    requests.post(
        "http://localhost:8000/api/paper-trade/execute",
        json={"symbol": "XAUUSD", "action": "buy", "quantity": quantity}
    )
```

---

## Error Responses

All errors follow this format:

```json
{
  "detail": "Error message description"
}
```

Common HTTP status codes:
- `200` - Success
- `400` - Bad Request
- `404` - Not Found
- `500` - Internal Server Error

---

## Version History

### v1.1.0 (2026-02-12)
- Added multi-strategy framework
- Added Macro Event Trading strategy
- Added Sentiment Trading strategy
- Added Market Regime Detection
- Added Economic Calendar integration
- Added Strategy Performance tracking

### v1.0.0 (2026-02-12)
- Initial release
- Smart Money Following strategy
- Multi-agent system
- Paper trading engine
