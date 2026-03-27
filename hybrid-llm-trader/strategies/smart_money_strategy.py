"""
Smart Money Following Strategy

Combines COT, sentiment, technical, and options flow signals:
- COT Signal: Commercials extreme long = bullish
- Sentiment: Extreme fear = contrarian bullish
- Technical: RSI < 30 = oversold
- Options Flow: Unusual call buying = bullish

When 3+ signals align → BUY
When 3+ signals opposite → SELL
"""
from typing import Dict, Any, List
from strategies.base_strategy import BaseStrategy
from data import (
    get_cot_provider, 
    get_sentiment_provider, 
    get_market_data_provider
)
from config import config


class SmartMoneyFollowingStrategy(BaseStrategy):
    """
    Smart Money Following Strategy
    
    Follows institutional/smart money positioning using:
    1. COT (Commitment of Traders) - Commercial positioning
    2. Market Sentiment - Fear & Greed extremes
    3. Technical Analysis - RSI oversold/overbought
    4. Options Flow - Unusual activity (placeholder)
    """
    
    def __init__(self):
        super().__init__(
            name="Smart Money Following",
            description="Follows smart money using COT, sentiment, and technical signals"
        )
        self.strategy_config = config.strategy
        
        # Initialize data providers
        self.cot_provider = get_cot_provider()
        self.sentiment_provider = get_sentiment_provider()
        self.market_provider = get_market_data_provider()
    
    async def generate_signals(self, symbol: str) -> Dict[str, Any]:
        """Generate all signals for a symbol"""
        
        signals = {
            'symbol': symbol,
            'timestamp': None,
            'signals': {},
            'summary': {}
        }
        
        # 1. COT Signal
        cot_signal = self.cot_provider.get_signal_for_symbol(symbol)
        if cot_signal:
            signals['signals']['cot'] = {
                'type': cot_signal.signal_type,
                'strength': cot_signal.strength,
                'reason': cot_signal.reason,
                'commercial_extreme': cot_signal.commercial_extreme,
                'extreme_type': cot_signal.commercial_extreme_type
            }
        
        # 2. Sentiment Signal
        sentiment_signal = self.sentiment_provider.get_signal_for_symbol(symbol)
        signals['signals']['sentiment'] = {
            'type': sentiment_signal.signal_type,
            'strength': sentiment_signal.strength,
            'reason': sentiment_signal.reason,
            'is_extreme': sentiment_signal.is_extreme,
            'extreme_type': sentiment_signal.extreme_type
        }
        
        # 3. Technical Signal (RSI)
        try:
            rsi = await self.market_provider.get_rsi(symbol)
            if rsi is not None:
                if rsi < 30:
                    tech_signal = {'type': 'bullish', 'strength': (30 - rsi) / 30, 'indicator': f'RSI oversold ({rsi:.1f})'}
                elif rsi > 70:
                    tech_signal = {'type': 'bearish', 'strength': (rsi - 70) / 30, 'indicator': f'RSI overbought ({rsi:.1f})'}
                else:
                    tech_signal = {'type': 'neutral', 'strength': 0.3, 'indicator': f'RSI normal ({rsi:.1f})'}
                
                signals['signals']['technical'] = tech_signal
        except Exception as e:
            signals['signals']['technical'] = {'type': 'error', 'error': str(e)}
        
        # 4. Options Flow (Placeholder - would integrate with options data API)
        signals['signals']['options'] = {
            'type': 'neutral',
            'strength': 0.0,
            'reason': 'Options flow data not available (placeholder)'
        }
        
        # Calculate summary
        signals['summary'] = self._calculate_summary(signals['signals'])
        
        # Record signal
        self.record_signal(symbol, signals)
        
        return signals
    
    def _calculate_summary(self, signals: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate signal summary"""
        
        bullish_count = 0
        bearish_count = 0
        neutral_count = 0
        
        bullish_strength = 0
        bearish_strength = 0
        
        details = []
        
        for signal_type, signal_data in signals.items():
            signal_class = signal_data.get('type', 'neutral')
            strength = signal_data.get('strength', 0)
            
            # Handle contrarian signals
            if signal_class == 'contrarian_bullish':
                bullish_count += 1
                bullish_strength += strength
                details.append(f"{signal_type}: contrarian bullish ({strength:.2f})")
            elif signal_class == 'contrarian_bearish':
                bearish_count += 1
                bearish_strength += strength
                details.append(f"{signal_type}: contrarian bearish ({strength:.2f})")
            elif signal_class == 'bullish':
                bullish_count += 1
                bullish_strength += strength
                details.append(f"{signal_type}: bullish ({strength:.2f})")
            elif signal_class == 'bearish':
                bearish_count += 1
                bearish_strength += strength
                details.append(f"{signal_type}: bearish ({strength:.2f})")
            else:
                neutral_count += 1
                details.append(f"{signal_type}: neutral")
        
        # Determine overall signal
        min_signals = self.strategy_config.min_signals_for_buy
        
        if bullish_count >= min_signals and bullish_count > bearish_count:
            overall = 'buy'
            confidence = min(bullish_strength / bullish_count, 1.0) if bullish_count > 0 else 0
        elif bearish_count >= min_signals and bearish_count > bullish_count:
            overall = 'sell'
            confidence = min(bearish_strength / bearish_count, 1.0) if bearish_count > 0 else 0
        else:
            overall = 'hold'
            confidence = 0.5
        
        return {
            'overall_signal': overall,
            'confidence': round(confidence, 3),
            'bullish_signals': bullish_count,
            'bearish_signals': bearish_count,
            'neutral_signals': neutral_count,
            'details': details
        }
    
    def should_trade(self, signals: Dict[str, Any]) -> bool:
        """Determine if we should trade based on signals"""
        summary = signals.get('summary', {})
        overall = summary.get('overall_signal', 'hold')
        return overall in ['buy', 'sell']
    
    def get_signal_description(self, signals: Dict[str, Any]) -> str:
        """Get human-readable signal description"""
        summary = signals.get('summary', {})
        
        description = f"""
=== Smart Money Signals for {signals.get('symbol')} ===
Overall: {summary.get('overall_signal', 'unknown').upper()}
Confidence: {summary.get('confidence', 0):.1%}

Breakdown:
- Bullish signals: {summary.get('bullish_signals', 0)}
- Bearish signals: {summary.get('bearish_signals', 0)}
- Neutral signals: {summary.get('neutral_signals', 0)}

Details:
"""
        for detail in summary.get('details', []):
            description += f"  • {detail}\n"
        
        return description
