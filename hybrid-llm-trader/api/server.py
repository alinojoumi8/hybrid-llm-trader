"""
FastAPI server for Hybrid LLM Trader API
Extended with multi-strategy support
"""
import os
import sys
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from config import config
from agents import register_agents, AgentContext, get_all_agents
from engine import decision_engine, get_paper_trading_engine, Order, OrderSide
from strategies import (
    SmartMoneyFollowingStrategy,
    MacroEventStrategy,
    SentimentTradingStrategy,
    get_strategy_manager
)
from data import get_market_data_provider, get_economic_calendar


# Initialize FastAPI app
app = FastAPI(
    title="Hybrid LLM Trader API",
    description="Multi-agent LLM-powered trading system with multi-strategy support",
    version="1.1.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.api.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register agents
register_agents()

# Initialize components
paper_engine = get_paper_trading_engine()
market_provider = get_market_data_provider()
strategy_manager = get_strategy_manager()

# Pydantic models
class StartTradingRequest(BaseModel):
    symbols: Optional[List[str]] = None
    duration_minutes: int = 60

class TradeDecisionResponse(BaseModel):
    symbol: str
    action: str
    quantity: float
    confidence: float
    reasoning: str
    risk_approved: bool
    timestamp: str

class PortfolioResponse(BaseModel):
    cash: float
    total_value: float
    positions: Dict[str, Any]
    trade_count: int

class SignalResponse(BaseModel):
    symbol: str
    signals: Dict[str, Any]
    summary: Dict[str, Any]

class MultiStrategyResponse(BaseModel):
    symbol: str
    timestamp: str
    regime: Dict[str, Any]
    combined_signal: Dict[str, Any]
    individual_signals: Dict[str, Any]
    performance: Dict[str, Any]

# API Endpoints

@app.get("/")
async def root():
    """API status"""
    return {
        "status": "running",
        "service": "Hybrid LLM Trader API",
        "version": "1.1.0",
        "features": ["multi-strategy", "regime-detection", "macro-events", "sentiment"],
        "agents": list(get_all_agents().keys())
    }

@app.get("/api/agents")
async def list_agents():
    """List all registered agents"""
    agents = get_all_agents()
    return {
        "agents": [
            {"name": name, "description": agent.description}
            for name, agent in agents.items()
        ]
    }

# === Strategy Endpoints ===

@app.get("/api/strategies")
async def list_strategies():
    """List all available strategies"""
    return {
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

@app.get("/api/strategies/analyze/{symbol}", response_model=MultiStrategyResponse)
async def analyze_all_strategies(symbol: str):
    """Run all strategies and get combined analysis"""
    try:
        analysis = await strategy_manager.analyze(symbol)
        return MultiStrategyResponse(
            symbol=symbol,
            timestamp=analysis['timestamp'],
            regime=analysis['regime'],
            combined_signal=analysis['combined_signal'],
            individual_signals=analysis['individual_signals'],
            performance=analysis['performance']
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/strategies/signals/{symbol}")
async def get_all_signals(symbol: str):
    """Get signals from all strategies for a symbol"""
    try:
        analysis = await strategy_manager.analyze(symbol)
        return {
            "symbol": symbol,
            "timestamp": datetime.now().isoformat(),
            "regime": analysis['regime'],
            "signals": {
                "smart_money": analysis['individual_signals'].get('smart_money', {}),
                "macro_event": analysis['individual_signals'].get('macro_event', {}),
                "sentiment": analysis['individual_signals'].get('sentiment', {})
            },
            "combined": analysis['combined_signal']
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/strategies/regime")
async def get_current_regime(symbol: str = "BTCUSD"):
    """Get current market regime"""
    try:
        from strategies.regime_detector import get_regime_detector
        detector = get_regime_detector()
        regime = detector.detect_regime(symbol)
        return {
            "symbol": symbol,
            "timestamp": datetime.now().isoformat(),
            "regime": regime.to_dict(),
            "description": detector.get_regime_description(regime)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/strategies/performance")
async def get_strategy_performance():
    """Get strategy performance comparison"""
    try:
        return strategy_manager.get_strategy_comparison()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# === Economic Calendar Endpoints ===

@app.get("/api/economic-calendar")
async def get_economic_calendar_endpoint(days: int = Query(7, ge=1, le=30)):
    """Get economic calendar events"""
    try:
        calendar = get_economic_calendar()
        return {
            "events": [e.to_dict() for e in calendar.events[:days]],
            "upcoming_48h": [e.to_dict() for e in calendar.get_upcoming_events(48)],
            "high_impact_48h": [e.to_dict() for e in calendar.get_high_impact_events(48)],
            "event_risk_level": calendar.is_event_risk_period(),
            "volatility_expectation": calendar.get_volatility_expectation()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/economic-calendar/next-event")
async def get_next_major_event():
    """Get next major economic event"""
    try:
        calendar = get_economic_calendar()
        event = calendar.get_next_major_event()
        if event:
            return {
                "has_event": True,
                "event": event.to_dict(),
                "hours_until": round((event.timestamp - datetime.now()).total_seconds() / 3600, 1)
            }
        return {"has_event": False}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# === Individual Strategy Signals ===

@app.get("/api/signals/{symbol}")
async def get_signals(symbol: str, strategy: str = Query("smart_money")):
    """Get trading signals for a specific strategy"""
    try:
        if strategy == "smart_money":
            strat = SmartMoneyFollowingStrategy()
        elif strategy == "macro_event":
            strat = MacroEventStrategy()
        elif strategy == "sentiment":
            strat = SentimentTradingStrategy()
        else:
            raise HTTPException(status_code=400, detail=f"Unknown strategy: {strategy}")
        
        signals = await strat.generate_signals(symbol)
        return SignalResponse(
            symbol=symbol,
            signals=signals['signals'],
            summary=signals['summary']
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# === Agent Decision Endpoints ===

@app.get("/api/agents/decision/{symbol}", response_model=TradeDecisionResponse)
async def get_agent_decision(symbol: str, price: Optional[float] = None):
    """Get agent decision for a symbol"""
    try:
        if price is None:
            quote = await market_provider.get_quote(symbol)
            price = quote['price'] if quote else 100.0
        
        portfolio = paper_engine.get_portfolio_summary()
        position = paper_engine.get_position(symbol)
        
        context = AgentContext(
            symbol=symbol,
            current_price=price,
            portfolio_value=portfolio.get('total_value', config.trading.initial_capital),
            available_cash=portfolio.get('cash', config.trading.initial_capital),
            current_position=position.quantity if position else 0
        )
        
        decision = await decision_engine.make_decision(symbol, context)
        
        return TradeDecisionResponse(
            symbol=decision.symbol,
            action=decision.action,
            quantity=decision.quantity,
            confidence=decision.confidence,
            reasoning=decision.reasoning,
            risk_approved=decision.risk_approved,
            timestamp=decision.timestamp.isoformat()
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# === Paper Trading Endpoints ===

@app.post("/api/paper-trade/start")
async def start_paper_trading(request: StartTradingRequest):
    """Start a paper trading session"""
    symbols = request.symbols or config.trading.symbols
    
    return {
        "status": "started",
        "mode": "paper_trading",
        "symbols": symbols,
        "initial_capital": config.trading.initial_capital,
        "started_at": datetime.now().isoformat()
    }

@app.post("/api/paper-trade/stop")
async def stop_paper_trading():
    """Stop paper trading and save results"""
    filepath = paper_engine.save_state()
    metrics = paper_engine.calculate_metrics()
    
    return {
        "status": "stopped",
        "saved_to": str(filepath),
        "metrics": metrics,
        "stopped_at": datetime.now().isoformat()
    }

@app.get("/api/paper-trade/portfolio", response_model=PortfolioResponse)
async def get_portfolio():
    """Get current paper trading portfolio"""
    portfolio = paper_engine.get_portfolio_summary()
    return PortfolioResponse(**portfolio)

@app.get("/api/paper-trade/history")
async def get_trade_history(limit: int = Query(50, ge=1, le=200)):
    """Get trade history"""
    trades = paper_engine.portfolio.trades[-limit:]
    return {
        "trades": [trade.to_dict() for trade in trades],
        "count": len(trades)
    }

@app.get("/api/paper-trade/performance")
async def get_performance():
    """Get trading performance metrics"""
    metrics = paper_engine.calculate_metrics()
    portfolio = paper_engine.get_portfolio_summary()
    
    return {
        "metrics": metrics,
        "portfolio": portfolio,
        "initial_capital": paper_engine.initial_capital,
        "return_pct": round(
            (portfolio.get('total_value', 0) - paper_engine.initial_capital) / paper_engine.initial_capital * 100,
            2
        ) if paper_engine.initial_capital > 0 else 0
    }

@app.post("/api/paper-trade/execute")
async def execute_trade(symbol: str, action: str, quantity: float):
    """Execute a paper trade"""
    try:
        quote = await market_provider.get_quote(symbol)
        price = quote['price'] if quote else 100.0
        
        paper_engine.update_price(symbol, price)
        
        side = OrderSide.BUY if action.lower() == 'buy' else OrderSide.SELL
        order = Order(
            symbol=symbol,
            side=side,
            quantity=quantity
        )
        
        trade = paper_engine.execute_order(order)
        
        return {
            "status": "executed",
            "trade": trade.to_dict(),
            "portfolio": paper_engine.get_portfolio_summary()
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

# === Dashboard Data Endpoints ===

@app.get("/api/dashboard/summary")
async def get_dashboard_summary(symbol: str = "BTCUSD"):
    """Get comprehensive dashboard summary"""
    try:
        # Get multi-strategy analysis
        analysis = await strategy_manager.analyze(symbol)
        
        # Get portfolio
        portfolio = paper_engine.get_portfolio_summary()
        
        # Get economic calendar
        calendar = get_economic_calendar()
        next_event = calendar.get_next_major_event()
        
        # Get sentiment
        from data import get_sentiment_provider
        sentiment = get_sentiment_provider().get_fear_greed_index()
        
        return {
            "timestamp": datetime.now().isoformat(),
            "symbol": symbol,
            "signal": {
                "action": analysis['combined_signal'].get('overall_signal', 'hold'),
                "confidence": analysis['combined_signal'].get('confidence', 0),
                "strength": strategy_manager.get_signal_strength(),
                "reason": analysis['combined_signal'].get('reason', '')
            },
            "regime": {
                "type": analysis['regime'].get('regime', 'unknown'),
                "risk_level": analysis['regime'].get('risk_level', 'unknown'),
                "position_adjustment": analysis['regime'].get('position_size_adjustment', 1.0)
            },
            "portfolio": portfolio,
            "economic_calendar": {
                "next_event": next_event.to_dict() if next_event else None,
                "event_risk": calendar.is_event_risk_period()
            },
            "sentiment": sentiment,
            "active_strategies": strategy_manager.get_active_strategies(),
            "strategy_performance": analysis['performance']
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/backtest/run")
async def run_backtest(symbol: str, days: int = Query(30, ge=1, le=365)):
    """Run a simple backtest (placeholder)"""
    return {
        "status": "not_implemented",
        "message": "Full backtest engine coming soon",
        "symbol": symbol,
        "days": days
    }

# Run the server
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "api.server:app",
        host=config.api.host,
        port=config.api.port,
        reload=True
    )
