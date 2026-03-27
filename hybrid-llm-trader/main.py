"""
Main entry point for Hybrid LLM Trader
Extended with multi-strategy demo scenarios
"""
import asyncio
import argparse
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from agents import register_agents, AgentContext
from engine import decision_engine, get_paper_trading_engine, Order, OrderSide
from strategies import (
    SmartMoneyFollowingStrategy,
    MacroEventStrategy,
    SentimentTradingStrategy,
    get_strategy_manager,
    get_regime_detector
)
from data import get_market_data_provider, get_economic_calendar, get_sentiment_provider
from config import config


async def run_signals_demo(symbols: list = None):
    """Run signals demo for specified symbols"""
    symbols = symbols or config.trading.symbols[:3]
    strategy = SmartMoneyFollowingStrategy()
    
    print("\n" + "="*60)
    print("SMART MONEY FOLLOWING STRATEGY - SIGNAL DEMO")
    print("="*60 + "\n")
    
    for symbol in symbols:
        signals = await strategy.generate_signals(symbol)
        print(strategy.get_signal_description(signals))
        print("-" * 40)


async def run_agents_demo(symbol: str = "BTCUSD"):
    """Run multi-agent demo for a symbol"""
    register_agents()
    
    print("\n" + "="*60)
    print("MULTI-AGENT TRADING DECISION DEMO")
    print("="*60 + "\n")
    
    market = get_market_data_provider()
    quote = await market.get_quote(symbol)
    price = quote['price'] if quote else 50000.0
    
    context = AgentContext(
        symbol=symbol,
        current_price=price,
        portfolio_value=config.trading.initial_capital,
        available_cash=config.trading.initial_capital,
        current_position=0
    )
    
    print(f"Symbol: {symbol}")
    print(f"Current Price: ${price:,.2f}")
    print(f"Portfolio Value: ${context.portfolio_value:,.2f}\n")
    
    decision = await decision_engine.make_decision(symbol, context)
    print(decision_engine.explain_last_decision())
    
    await market.close()
    return decision


async def run_paper_trade_demo(symbol: str = "BTCUSD"):
    """Run paper trading demo"""
    register_agents()
    
    print("\n" + "="*60)
    print("PAPER TRADING DEMO")
    print("="*60 + "\n")
    
    paper = get_paper_trading_engine()
    market = get_market_data_provider()
    strategy = SmartMoneyFollowingStrategy()
    
    print(f"Initial Capital: ${paper.initial_capital:,.2f}")
    print(f"Trading Symbol: {symbol}\n")
    
    quote = await market.get_quote(symbol)
    price = quote['price'] if quote else 50000.0
    paper.update_price(symbol, price)
    
    print(f"Current {symbol} Price: ${price:,.2f}\n")
    
    signals = await strategy.generate_signals(symbol)
    print(strategy.get_signal_description(signals))
    
    # Get agent decision
    portfolio_value = paper.portfolio.cash
    for sym, pos in paper.portfolio.positions.items():
        portfolio_value += pos.quantity * paper.current_prices.get(sym, price)
    
    context = AgentContext(
        symbol=symbol,
        current_price=price,
        portfolio_value=portfolio_value,
        available_cash=paper.portfolio.cash,
        current_position=0
    )
    
    decision = await decision_engine.make_decision(symbol, context)
    
    print(f"\n{'='*60}")
    print("AGENT DECISION")
    print('='*60)
    print(f"Action: {decision.action.upper()}")
    print(f"Quantity: {decision.quantity:.4f}")
    print(f"Confidence: {decision.confidence:.1%}")
    print(f"Risk Approved: {decision.risk_approved}")
    
    if decision.action in ['buy', 'sell'] and decision.risk_approved:
        order = Order(
            symbol=symbol,
            side=OrderSide.BUY if decision.action == 'buy' else OrderSide.SELL,
            quantity=decision.quantity
        )
        
        trade = paper.execute_order(order)
        
        print(f"\n{'='*60}")
        print("TRADE EXECUTED")
        print('='*60)
        print(f"Trade ID: {trade.trade_id}")
        print(f"Executed Price: ${trade.executed_price:,.2f}")
        print(f"Commission: ${trade.commission:.2f}")
        print(f"Total Value: ${trade.value:,.2f}")
        
        portfolio = paper.get_portfolio_summary()
        print(f"\n{'='*60}")
        print("UPDATED PORTFOLIO")
        print('='*60)
        print(f"Cash: ${portfolio['cash']:,.2f}")
        print(f"Total Value: ${portfolio['total_value']:,.2f}")
        print(f"Positions: {portfolio['positions']}")
    
    await market.close()
    return decision


async def run_multi_strategy_demo(symbol: str = "BTCUSD"):
    """Run multi-strategy analysis demo"""
    print("\n" + "="*70)
    print("MULTI-STRATEGY ANALYSIS DEMO")
    print("="*70 + "\n")
    
    manager = get_strategy_manager()
    
    print(f"Symbol: {symbol}\n")
    
    analysis = await manager.analyze(symbol)
    print(manager.get_description(analysis))
    
    print("\n" + "-"*70)
    print("STRATEGY PERFORMANCE TRACKING")
    print("-"*70)
    for name, perf in analysis['performance'].items():
        print(f"{name}: {perf['total_signals']} signals, {perf['win_rate']:.0%} win rate")


async def run_macro_event_demo():
    """Demo macro event trading strategy"""
    print("\n" + "="*70)
    print("MACRO EVENT TRADING STRATEGY DEMO")
    print("="*70 + "\n")
    
    calendar = get_economic_calendar()
    strategy = MacroEventStrategy()
    
    print("ECONOMIC CALENDAR:")
    print("-"*70)
    
    # Show next 7 days of events
    for event in calendar.events[:5]:
        hours_until = (event.timestamp - datetime.now()).total_seconds() / 3600
        days = int(hours_until / 24)
        hours = int(hours_until % 24)
        
        print(f"📅 {event.name}")
        print(f"   Time: {days}d {hours}h | Impact: {event.impact}")
        print(f"   Forecast: {event.forecast} | Previous: {event.previous}")
        print(f"   Gold Bias: {event.historical_bias}")
        print()
    
    # Get strategy signal for XAUUSD
    print("-"*70)
    print("STRATEGY SIGNAL FOR GOLD (XAUUSD):")
    print("-"*70)
    
    signals = await strategy.generate_signals("XAUUSD")
    print(strategy.get_signal_description(signals))
    print(f"\nCurrent Event Risk Level: {strategy.get_event_risk_level()}")


async def run_sentiment_demo(symbol: str = "BTCUSD"):
    """Demo sentiment trading strategy"""
    print("\n" + "="*70)
    print("SENTIMENT TRADING STRATEGY DEMO")
    print("="*70 + "\n")
    
    strategy = SentimentTradingStrategy()
    sentiment_provider = get_sentiment_provider()
    
    # Get overall market sentiment
    fg = sentiment_provider.get_fear_greed_index()
    print(f"Market Fear & Greed Index: {fg['index']}/100 ({fg['classification']})")
    print()
    
    # Get signals for symbol
    signals = await strategy.generate_signals(symbol)
    print(strategy.get_signal_description(signals))
    
    print(f"\nCurrent Sentiment Regime: {strategy.get_sentiment_regime()}")


async def run_regime_demo(symbol: str = "BTCUSD"):
    """Demo regime detection"""
    print("\n" + "="*70)
    print("MARKET REGIME DETECTION DEMO")
    print("="*70 + "\n")
    
    detector = get_regime_detector()
    regime = detector.detect_regime(symbol)
    
    print(detector.get_regime_description(regime))
    
    print("\n" + "-"*70)
    print("DETECTION FACTORS:")
    print("-"*70)
    
    # Check event risk
    calendar = get_economic_calendar()
    events_48h = calendar.get_high_impact_events(48)
    print(f"📅 High Impact Events (48h): {len(events_48h)}")
    if events_48h:
        for e in events_48h:
            hours = (e.timestamp - datetime.now()).total_seconds() / 3600
            print(f"   - {e.name} in {hours:.0f}h ({e.historical_bias} for gold)")
    
    # Check sentiment
    sentiment = get_sentiment_provider().get_fear_greed_index()
    print(f"\n📊 Sentiment: {sentiment['classification']} (Index: {sentiment['index']})")
    
    # Check volatility
    vol = calendar.get_volatility_expectation()
    print(f"\n📈 Expected Volatility: {vol:.0%}")


async def run_scenario_demo(scenario: str):
    """Run specific demo scenario"""
    print(f"\n{'='*70}")
    print(f"SCENARIO DEMO: {scenario.upper()}")
    print("="*70 + "\n")
    
    manager = get_strategy_manager()
    
    if scenario == "fomc":
        # Scenario A: FOMC Rate Decision
        print("Setup: FOMC rate decision in 24 hours")
        print("Expected: Rate cut = bullish for gold")
        print("Strategy: Enter long 24h before, add on confirmation\n")
        
        analysis = await manager.analyze("XAUUSD")
        print(manager.get_description(analysis))
        
    elif scenario == "extreme_fear":
        # Scenario B: Extreme Fear in Crypto
        print("Setup: BTC sentiment drops to 15/100 (extreme fear)")
        print("Strategy: Contrarian buy, hold until sentiment recovers\n")
        
        analysis = await manager.analyze("BTCUSD")
        print(manager.get_description(analysis))
        
    elif scenario == "alignment":
        # Scenario C: COT + Sentiment Alignment
        print("Setup: Commercials long + Extreme fear + Oversold RSI")
        print("Strategy: Max conviction long, 2% risk\n")
        
        analysis = await manager.analyze("XAUUSD")
        print(manager.get_description(analysis))
        
    elif scenario == "macro_surprise":
        # Scenario D: Macro Surprise
        print("Setup: NFP +100K vs +200K expected")
        print("Strategy: Short USD pairs, long Gold on USD weakness\n")
        
        analysis = await manager.analyze("XAUUSD")
        print(manager.get_description(analysis))
    else:
        print(f"Unknown scenario: {scenario}")
        print("Available scenarios: fomc, extreme_fear, alignment, macro_surprise")


def run_api_server():
    """Run the FastAPI server"""
    import uvicorn
    
    print(f"\nStarting API server on http://{config.api.host}:{config.api.port}")
    print("Press Ctrl+C to stop\n")
    
    uvicorn.run(
        "api.server:app",
        host=config.api.host,
        port=config.api.port,
        reload=False
    )


def main():
    parser = argparse.ArgumentParser(description="Hybrid LLM Trader")
    parser.add_argument(
        '--mode',
        choices=[
            'signals', 'agents', 'paper', 'api',
            'multi-strategy', 'macro', 'sentiment', 'regime',
            'scenario', 'all'
        ],
        default='multi-strategy',
        help='Operation mode'
    )
    parser.add_argument('--symbol', default='BTCUSD', help='Trading symbol')
    parser.add_argument('--symbols', nargs='+', help='Multiple symbols')
    parser.add_argument('--scenario', default='fomc', 
                       choices=['fomc', 'extreme_fear', 'alignment', 'macro_surprise'],
                       help='Demo scenario for scenario mode')
    
    args = parser.parse_args()
    
    if args.mode == 'signals':
        symbols = args.symbols or [args.symbol]
        asyncio.run(run_signals_demo(symbols))
    elif args.mode == 'agents':
        asyncio.run(run_agents_demo(args.symbol))
    elif args.mode == 'paper':
        asyncio.run(run_paper_trade_demo(args.symbol))
    elif args.mode == 'multi-strategy':
        asyncio.run(run_multi_strategy_demo(args.symbol))
    elif args.mode == 'macro':
        asyncio.run(run_macro_event_demo())
    elif args.mode == 'sentiment':
        asyncio.run(run_sentiment_demo(args.symbol))
    elif args.mode == 'regime':
        asyncio.run(run_regime_demo(args.symbol))
    elif args.mode == 'scenario':
        asyncio.run(run_scenario_demo(args.scenario))
    elif args.mode == 'all':
        # Run all demos sequentially
        asyncio.run(run_multi_strategy_demo("XAUUSD"))
        asyncio.run(run_macro_event_demo())
        asyncio.run(run_sentiment_demo("BTCUSD"))
        asyncio.run(run_regime_demo("XAUUSD"))
    elif args.mode == 'api':
        run_api_server()


if __name__ == "__main__":
    from datetime import datetime
    main()
