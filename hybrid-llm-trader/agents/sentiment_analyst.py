"""
Sentiment Analyst Agent
Analyzes news and social media sentiment using Market Intelligence OS
"""
from typing import Dict, Any
from agents.base_agent import BaseAgent, AgentDecision, AgentContext
from data import get_sentiment_provider
from data.market_intel_connector import get_market_intel_connector


class SentimentAnalystAgent(BaseAgent):
    """
    Sentiment Analyst Agent - Analyzes market sentiment from news and social media
    
    Generates signals based on:
    - Fear & Greed index extremes (contrarian signals)
    - News sentiment analysis
    - Social media sentiment trends (Twitter, Reddit)
    - Real data from Market Intelligence OS
    """
    
    def __init__(self):
        super().__init__(
            name="SentimentAnalyst",
            description="Analyzes news and social media sentiment for contrarian trading signals"
        )
        self.sentiment_provider = get_sentiment_provider()
        self.mi_connector = get_market_intel_connector()
        self.use_real_data = True
    
    async def analyze(self, context: AgentContext) -> AgentDecision:
        """Analyze sentiment and return decision using Market Intelligence OS"""
        
        symbol = context.symbol
        
        # Try to get real sentiment from Market Intelligence OS
        if self.use_real_data:
            try:
                mi_sentiment = self.mi_connector.get_sentiment(symbol)
                if mi_sentiment:
                    # Convert to sentiment signal format
                    score = mi_sentiment.composite_score
                    label = mi_sentiment.sentiment_label
                    
                    # Determine signal type based on label
                    if label == 'EXTREME_FEAR':
                        signal_type = 'contrarian_bullish'
                        strength = min(1.0, abs(score) * 2)
                        reason = f"Extreme fear detected (score: {score:.2f}) - contrarian buy opportunity"
                    elif label == 'FEAR':
                        signal_type = 'contrarian_bullish'
                        strength = min(0.8, abs(score) * 1.5)
                        reason = f"Fear sentiment (score: {score:.2f}) - potential reversal"
                    elif label == 'EXTREME_GREED':
                        signal_type = 'contrarian_bearish'
                        strength = min(1.0, abs(score) * 2)
                        reason = f"Extreme greed detected (score: {score:.2f}) - contrarian sell warning"
                    elif label == 'GREED':
                        signal_type = 'contrarian_bearish'
                        strength = min(0.8, abs(score) * 1.5)
                        reason = f"Greed sentiment (score: {score:.2f}) - caution warranted"
                    else:
                        signal_type = 'neutral'
                        strength = 0.5
                        reason = f"Neutral sentiment (score: {score:.2f})"
                    
                    signals = {
                        'sentiment': {
                            'signal_type': signal_type,
                            'strength': strength,
                            'reason': reason,
                            'is_extreme': label in ['EXTREME_FEAR', 'EXTREME_GREED'],
                            'extreme_type': label.lower().replace('extreme_', ''),
                            'composite_score': score,
                            'confidence': mi_sentiment.confidence,
                            'source': 'MarketIntelOS'
                        }
                    }
                    
                    # Create mock signal object for _generate_decision
                    class MockSignal:
                        pass
                    
                    mock_signal = MockSignal()
                    mock_signal.signal_type = signal_type
                    mock_signal.strength = strength
                    mock_signal.reason = reason
                    
                    return self._generate_decision(mock_signal, signals)
                    
            except Exception as e:
                print(f"[SentimentAnalyst] Market Intel sentiment unavailable: {e}")
        
        # Fallback to mock data
        sentiment_signal = self.sentiment_provider.get_signal_for_symbol(symbol)
        
        signals = {
            'sentiment': {
                'signal_type': sentiment_signal.signal_type,
                'strength': sentiment_signal.strength,
                'reason': sentiment_signal.reason,
                'is_extreme': sentiment_signal.is_extreme,
                'extreme_type': sentiment_signal.extreme_type,
                'source': 'mock'
            }
        }
        
        # Generate decision based on sentiment
        return self._generate_decision(sentiment_signal, signals)
    
    def _generate_decision(self, signal, signals: Dict[str, Any]) -> AgentDecision:
        """Generate trading decision from sentiment signal"""
        
        signal_type = signal.signal_type
        strength = signal.strength
        reason = signal.reason
        
        if signal_type == 'contrarian_bullish':
            # Extreme fear = contrarian buy opportunity
            return AgentDecision(
                action='buy',
                confidence=strength,
                reasoning=f"Contrarian bullish: {reason}",
                signals=signals
            )
        elif signal_type == 'contrarian_bearish':
            # Extreme greed = contrarian sell warning
            return AgentDecision(
                action='sell',
                confidence=strength,
                reasoning=f"Contrarian bearish: {reason}",
                signals=signals
            )
        elif signal_type == 'bullish':
            return AgentDecision(
                action='buy',
                confidence=strength * 0.6,  # Lower confidence for non-contrarian
                reasoning=f"Positive sentiment: {reason}",
                signals=signals
            )
        elif signal_type == 'bearish':
            return AgentDecision(
                action='sell',
                confidence=strength * 0.6,
                reasoning=f"Negative sentiment: {reason}",
                signals=signals
            )
        else:
            return AgentDecision(
                action='hold',
                confidence=0.3,
                reasoning=f"Neutral sentiment: {reason}",
                signals=signals
            )
