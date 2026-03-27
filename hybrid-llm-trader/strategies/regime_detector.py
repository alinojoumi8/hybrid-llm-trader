"""
Market Regime Detector
Detects market conditions to select optimal strategy
"""
from typing import Dict, Any, Optional
from enum import Enum
from datetime import datetime
from dataclasses import dataclass

from data.economic_calendar import get_economic_calendar
from data.sentiment_data import get_sentiment_provider


class MarketRegime(Enum):
    """Market regime types"""
    TRENDING_UP = "trending_up"
    TRENDING_DOWN = "trending_down"
    RANGING = "ranging"
    HIGH_VOLATILITY = "high_volatility"
    EVENT_RISK = "event_risk"
    SENTIMENT_EXTREME = "sentiment_extreme"


@dataclass
class RegimeAnalysis:
    """Market regime analysis result"""
    regime: MarketRegime
    description: str
    confidence: float
    recommended_strategy: str
    strategy_weights: Dict[str, float]
    position_size_adjustment: float
    risk_level: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'regime': self.regime.value,
            'description': self.description,
            'confidence': round(self.confidence, 2),
            'recommended_strategy': self.recommended_strategy,
            'strategy_weights': self.strategy_weights,
            'position_size_adjustment': self.position_size_adjustment,
            'risk_level': self.risk_level
        }


class RegimeDetector:
    """
    Market Regime Detector
    
    Analyzes multiple factors to determine optimal trading strategy:
    - Volatility (VIX)
    - Sentiment extremes
    - Upcoming macro events
    - Technical trend strength
    """
    
    def __init__(self):
        self.economic_calendar = get_economic_calendar()
        self.sentiment_provider = get_sentiment_provider()
    
    def detect_regime(self, symbol: str = "BTCUSD") -> RegimeAnalysis:
        """
        Detect current market regime
        
        Returns regime analysis with strategy recommendations
        """
        
        # Gather inputs
        event_risk = self._check_event_risk()
        sentiment_extreme = self._check_sentiment_extreme()
        volatility = self._check_volatility()
        
        # Determine regime based on priority
        
        # Priority 1: High volatility regime
        if volatility['level'] == 'extreme':
            return RegimeAnalysis(
                regime=MarketRegime.HIGH_VOLATILITY,
                description=f"High volatility detected (VIX: {volatility.get('vix', 30)}). Risk-off mode.",
                confidence=0.9,
                recommended_strategy="risk_off",
                strategy_weights={
                    'smart_money': 0.3,
                    'macro_event': 0.0,
                    'sentiment': 0.2
                },
                position_size_adjustment=0.5,  # 50% position size
                risk_level="HIGH"
            )
        
        # Priority 2: Upcoming macro events
        if event_risk['has_major_event'] and event_risk['hours_until'] <= 48:
            return RegimeAnalysis(
                regime=MarketRegime.EVENT_RISK,
                description=f"Major event approaching: {event_risk['event_name']} in {event_risk['hours_until']:.0f}h",
                confidence=0.85,
                recommended_strategy="macro_event",
                strategy_weights={
                    'smart_money': 0.2,
                    'macro_event': 0.6,
                    'sentiment': 0.2
                },
                position_size_adjustment=0.5,  # Reduce size before events
                risk_level="ELEVATED"
            )
        
        # Priority 3: Sentiment extremes
        if sentiment_extreme['is_extreme']:
            extreme_type = sentiment_extreme.get('type', 'unknown')
            return RegimeAnalysis(
                regime=MarketRegime.SENTIMENT_EXTREME,
                description=f"Sentiment at extreme {extreme_type} (FG: {sentiment_extreme.get('index', 50)}). Contrarian opportunity.",
                confidence=0.8,
                recommended_strategy="sentiment",
                strategy_weights={
                    'smart_money': 0.2,
                    'macro_event': 0.0,
                    'sentiment': 0.8
                },
                position_size_adjustment=0.75,  # Slightly reduced
                risk_level="MEDIUM"
            )
        
        # Priority 4: Default to smart money (trend following)
        return RegimeAnalysis(
            regime=MarketRegime.TRENDING_UP,  # Assume trending for default
            description="Normal market conditions. Using trend-following approach.",
            confidence=0.6,
            recommended_strategy="smart_money",
            strategy_weights={
                'smart_money': 0.7,
                'macro_event': 0.1,
                'sentiment': 0.2
            },
            position_size_adjustment=1.0,  # Full size
            risk_level="NORMAL"
        )
    
    def _check_event_risk(self) -> Dict[str, Any]:
        """Check for upcoming macro events"""
        events_48h = self.economic_calendar.get_high_impact_events(hours=48)
        
        if not events_48h:
            return {
                'has_major_event': False,
                'hours_until': 999,
                'event_name': None
            }
        
        next_event = events_48h[0]
        hours_until = (next_event.timestamp - datetime.now()).total_seconds() / 3600
        
        return {
            'has_major_event': True,
            'hours_until': hours_until,
            'event_name': next_event.name,
            'event_impact': next_event.impact
        }
    
    def _check_sentiment_extreme(self) -> Dict[str, Any]:
        """Check for sentiment extremes"""
        fear_greed = self.sentiment_provider.get_fear_greed_index()
        index = fear_greed.get('index', 50)
        
        extreme_fear = 20
        extreme_greed = 80
        
        if index < extreme_fear:
            return {
                'is_extreme': True,
                'type': 'fear',
                'index': index,
                'severity': (extreme_fear - index) / extreme_fear
            }
        elif index > extreme_greed:
            return {
                'is_extreme': True,
                'type': 'greed',
                'index': index,
                'severity': (index - extreme_greed) / (100 - extreme_greed)
            }
        
        return {
            'is_extreme': False,
            'type': 'neutral',
            'index': index,
            'severity': 0
        }
    
    def _check_volatility(self) -> Dict[str, Any]:
        """Check volatility conditions"""
        # In production, this would use VIX or realized volatility
        # For demo, generate based on event calendar
        vol_expectation = self.economic_calendar.get_volatility_expectation()
        
        vix = 15 + (vol_expectation * 20)  # Mock VIX calculation
        
        if vix > 35:
            level = 'extreme'
        elif vix > 25:
            level = 'high'
        elif vix > 20:
            level = 'elevated'
        else:
            level = 'normal'
        
        return {
            'vix': vix,
            'level': level,
            'expected_volatility': vol_expectation
        }
    
    def get_regime_description(self, analysis: RegimeAnalysis) -> str:
        """Get human-readable regime description"""
        return f"""
=== Market Regime Analysis ===
Regime: {analysis.regime.value.upper()}
{analysis.description}

Recommended Strategy: {analysis.recommended_strategy.upper()}
Confidence: {analysis.confidence:.0%}

Strategy Allocation:
  • Smart Money: {analysis.strategy_weights.get('smart_money', 0):.0%}
  • Macro Event: {analysis.strategy_weights.get('macro_event', 0):.0%}
  • Sentiment: {analysis.strategy_weights.get('sentiment', 0):.0%}

Position Size: {analysis.position_size_adjustment:.0%} of normal
Risk Level: {analysis.risk_level}
"""


# Global instance
_regime_detector: Optional[RegimeDetector] = None


def get_regime_detector() -> RegimeDetector:
    """Get or create global regime detector"""
    global _regime_detector
    if _regime_detector is None:
        _regime_detector = RegimeDetector()
    return _regime_detector
