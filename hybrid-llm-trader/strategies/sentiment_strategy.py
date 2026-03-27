"""
Sentiment Trading Strategy
Combines contrarian (mean reversion) and momentum approaches
"""
from typing import Dict, Any, Optional
from datetime import datetime
from strategies.base_strategy import BaseStrategy
from data.sentiment_data import get_sentiment_provider, SentimentSignal


class SentimentTradingStrategy(BaseStrategy):
    """
    Sentiment Trading Strategy
    
    Two approaches:
    
    1. CONTRARIAN (Mean Reversion):
       - Extreme Fear (<20) → BUY (buy the fear)
       - Extreme Greed (>80) → SELL (sell the greed)
       - Scale in over 3 days
       
    2. MOMENTUM (Trend Following):
       - Sentiment shift from extreme to neutral → momentum entry
       - Social volume spikes with positive sentiment → continuation
       - Ride the trend
    
    Data Sources:
    - Fear & Greed Index (0-100)
    - Social sentiment (Twitter, Reddit)
    - VIX (fear gauge)
    - Put/Call ratio
    """
    
    def __init__(self):
        super().__init__(
            name="Sentiment Trading",
            description="Contrarian and momentum strategies based on market sentiment extremes"
        )
        self.sentiment_provider = get_sentiment_provider()
        
        # Thresholds
        self.extreme_fear_threshold = 20
        self.fear_threshold = 40
        self.greed_threshold = 60
        self.extreme_greed_threshold = 80
        
        # VIX thresholds (inverse correlation with stocks)
        self.vix_high = 25
        self.vix_extreme = 35
        
        # Put/Call ratio thresholds
        self.pc_extreme_high = 1.2  # Extreme fear
        self.pc_extreme_low = 0.7   # Extreme greed
    
    async def generate_signals(self, symbol: str) -> Dict[str, Any]:
        """Generate sentiment-based signals"""
        
        signals = {
            'symbol': symbol,
            'timestamp': datetime.now().isoformat(),
            'signals': {},
            'summary': {}
        }
        
        # Get sentiment data
        sentiment_signal = self.sentiment_provider.get_signal_for_symbol(symbol)
        fear_greed = self.sentiment_provider.get_fear_greed_index()
        
        # Store raw sentiment data
        signals['signals']['fear_greed'] = fear_greed
        signals['signals']['sentiment'] = {
            'type': sentiment_signal.signal_type,
            'strength': sentiment_signal.strength,
            'is_extreme': sentiment_signal.is_extreme,
            'extreme_type': sentiment_signal.extreme_type
        }
        
        # Generate contrarian signal
        contrarian = self._contrarian_signal(fear_greed, sentiment_signal)
        signals['signals']['contrarian'] = contrarian
        
        # Generate momentum signal
        momentum = self._momentum_signal(fear_greed, sentiment_signal)
        signals['signals']['momentum'] = momentum
        
        # Combine signals (prefer contrarian at extremes, momentum in between)
        fg_index = fear_greed.get('index', 50)
        
        if fg_index < self.extreme_fear_threshold or fg_index > self.extreme_greed_threshold:
            # At extremes - use contrarian
            primary = contrarian
            secondary = momentum
            approach = 'contrarian'
        elif self.fear_threshold <= fg_index <= self.greed_threshold:
            # Neutral zone - use momentum
            primary = momentum
            secondary = contrarian
            approach = 'momentum'
        else:
            # Transition zone - blend both
            primary = self._blend_signals(contrarian, momentum, 0.5)
            secondary = momentum if fg_index < self.fear_threshold else contrarian
            approach = 'blended'
        
        signals['signals']['approach'] = approach
        signals['summary'] = {
            'overall_signal': primary.get('type', 'hold'),
            'confidence': primary.get('confidence', 0),
            'reason': primary.get('reason', ''),
            'fear_greed_index': fg_index,
            'approach': approach,
            'primary_signal': primary,
            'secondary_signal': secondary
        }
        
        self.record_signal(symbol, signals)
        return signals
    
    def _contrarian_signal(self, fear_greed: Dict, sentiment: SentimentSignal) -> Dict[str, Any]:
        """Generate contrarian (mean reversion) signal"""
        
        fg_index = fear_greed.get('index', 50)
        classification = fear_greed.get('classification', 'neutral')
        
        if fg_index < self.extreme_fear_threshold:
            # Extreme fear - contrarian buy
            strength = (self.extreme_fear_threshold - fg_index) / self.extreme_fear_threshold
            return {
                'type': 'buy',
                'confidence': min(strength, 0.9),
                'reason': f"Contrarian BUY: Extreme Fear detected (FG: {fg_index}). Buy the fear!",
                'timeframe': '3-7 days',
                'exit_target': 'neutral (50)'
            }
        
        elif fg_index > self.extreme_greed_threshold:
            # Extreme greed - contrarian sell
            strength = (fg_index - self.extreme_greed_threshold) / (100 - self.extreme_greed_threshold)
            return {
                'type': 'sell',
                'confidence': min(strength, 0.9),
                'reason': f"Contrarian SELL: Extreme Greed detected (FG: {fg_index}). Sell the greed!",
                'timeframe': '3-7 days',
                'exit_target': 'neutral (50)'
            }
        
        elif fg_index < self.fear_threshold:
            # Fear zone but not extreme
            return {
                'type': 'hold',
                'confidence': 0.4,
                'reason': f"Elevated fear (FG: {fg_index}) - watch for extreme levels",
                'timeframe': 'monitor',
                'exit_target': None
            }
        
        elif fg_index > self.greed_threshold:
            # Greed zone but not extreme
            return {
                'type': 'hold',
                'confidence': 0.4,
                'reason': f"Elevated greed (FG: {fg_index}) - watch for extreme levels",
                'timeframe': 'monitor',
                'exit_target': None
            }
        
        else:
            return {
                'type': 'hold',
                'confidence': 0.2,
                'reason': f"Neutral sentiment (FG: {fg_index}) - no contrarian signal",
                'timeframe': 'hold',
                'exit_target': None
            }
    
    def _momentum_signal(self, fear_greed: Dict, sentiment: SentimentSignal) -> Dict[str, Any]:
        """Generate momentum (trend following) signal"""
        
        fg_index = fear_greed.get('index', 50)
        
        # Check for sentiment shifts
        # In production, this would compare to previous readings
        # For now, use mock logic based on current level
        
        if sentiment.signal_type == 'contrarian_bullish':
            # Fear starting to reverse - bullish momentum
            return {
                'type': 'buy',
                'confidence': sentiment.strength * 0.8,
                'reason': f"Momentum BUY: Sentiment recovering from extreme fear (FG: {fg_index})",
                'timeframe': '1-2 weeks',
                'exit_trigger': 'reaching extreme greed'
            }
        
        elif sentiment.signal_type == 'bullish' and fg_index > 50:
            # Positive momentum
            return {
                'type': 'buy',
                'confidence': sentiment.strength * 0.6,
                'reason': f"Momentum BUY: Positive sentiment momentum (FG: {fg_index})",
                'timeframe': '1 week',
                'exit_trigger': 'sentiment weakening'
            }
        
        elif sentiment.signal_type == 'contrarian_bearish':
            # Greed starting to reverse - bearish momentum
            return {
                'type': 'sell',
                'confidence': sentiment.strength * 0.8,
                'reason': f"Momentum SELL: Sentiment reversing from extreme greed (FG: {fg_index})",
                'timeframe': '1-2 weeks',
                'exit_trigger': 'reaching extreme fear'
            }
        
        elif sentiment.signal_type == 'bearish' and fg_index < 50:
            # Negative momentum
            return {
                'type': 'sell',
                'confidence': sentiment.strength * 0.6,
                'reason': f"Momentum SELL: Negative sentiment momentum (FG: {fg_index})",
                'timeframe': '1 week',
                'exit_trigger': 'sentiment improving'
            }
        
        else:
            return {
                'type': 'hold',
                'confidence': 0.3,
                'reason': f"No clear momentum (FG: {fg_index})",
                'timeframe': 'hold',
                'exit_trigger': None
            }
    
    def _blend_signals(self, signal1: Dict, signal2: Dict, weight1: float = 0.5) -> Dict[str, Any]:
        """Blend two signals together"""
        
        # If they agree, increase confidence
        if signal1.get('type') == signal2.get('type') and signal1.get('type') != 'hold':
            return {
                'type': signal1['type'],
                'confidence': max(signal1.get('confidence', 0), signal2.get('confidence', 0)) * 1.1,
                'reason': f"Both approaches agree: {signal1.get('reason', '')[:50]}...",
                'timeframe': signal1.get('timeframe', '1 week')
            }
        
        # If they disagree, prefer the stronger one
        if signal1.get('confidence', 0) > signal2.get('confidence', 0):
            return signal1
        else:
            return signal2
    
    def should_trade(self, signals: Dict[str, Any]) -> bool:
        """Determine if we should trade"""
        summary = signals.get('summary', {})
        return summary.get('overall_signal') in ['buy', 'sell']
    
    def get_signal_description(self, signals: Dict[str, Any]) -> str:
        """Get human-readable description"""
        summary = signals.get('summary', {})
        approach = summary.get('approach', 'unknown')
        fg_index = summary.get('fear_greed_index', 50)
        primary = summary.get('primary_signal', {})
        secondary = summary.get('secondary_signal', {})
        
        desc = f"""
=== Sentiment Strategy: {signals.get('symbol')} ===
Signal: {summary.get('overall_signal', 'unknown').upper()}
Confidence: {summary.get('confidence', 0):.1%}
Approach: {approach.title()}
Fear & Greed Index: {fg_index}/100

Primary ({approach}):
  Action: {primary.get('type', 'hold').upper()}
  Confidence: {primary.get('confidence', 0):.1%}
  Reason: {primary.get('reason', 'N/A')}
  Timeframe: {primary.get('timeframe', 'N/A')}

Secondary ({'momentum' if approach == 'contrarian' else 'contrarian'}):
  Action: {secondary.get('type', 'hold').upper()}
  Confidence: {secondary.get('confidence', 0):.1%}
"""
        
        return desc
    
    def get_sentiment_regime(self) -> str:
        """Get current sentiment regime"""
        fear_greed = self.sentiment_provider.get_fear_greed_index()
        index = fear_greed.get('index', 50)
        classification = fear_greed.get('classification', 'neutral')
        
        return f"{classification.upper()} (Index: {index})"
