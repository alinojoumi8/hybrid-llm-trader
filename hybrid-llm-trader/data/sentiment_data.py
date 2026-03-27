"""
Sentiment Data Provider
News, social media, and market sentiment analysis
"""
import os
import json
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Any
from dataclasses import dataclass
from pathlib import Path
import random
import hashlib


@dataclass
class SentimentData:
    """Market sentiment data structure"""
    symbol: str
    timestamp: datetime
    overall_sentiment: str  # 'bullish', 'bearish', 'neutral'
    sentiment_score: float  # -1.0 to 1.0
    fear_greed_index: Optional[int] = None  # 0-100
    news_sentiment: Optional[float] = None
    social_sentiment: Optional[float] = None
    
    # Source counts
    bullish_mentions: int = 0
    bearish_mentions: int = 0
    neutral_mentions: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'symbol': self.symbol,
            'timestamp': self.timestamp.isoformat(),
            'overall_sentiment': self.overall_sentiment,
            'sentiment_score': round(self.sentiment_score, 3),
            'fear_greed_index': self.fear_greed_index,
            'news_sentiment': self.news_sentiment,
            'social_sentiment': self.social_sentiment,
            'mentions': {
                'bullish': self.bullish_mentions,
                'bearish': self.bearish_mentions,
                'neutral': self.neutral_mentions
            }
        }


@dataclass
class SentimentSignal:
    """Generated sentiment trading signal"""
    symbol: str
    signal_date: datetime
    signal_type: str  # 'bullish', 'bearish', 'neutral', 'contrarian_bullish', 'contrarian_bearish'
    strength: float  # 0.0 to 1.0
    reason: str
    
    # Contrarian analysis
    is_extreme: bool
    extreme_type: Optional[str]  # 'fear', 'greed'


class SentimentDataProvider:
    """Market sentiment data provider"""
    
    # Fear & Greed thresholds
    EXTREME_FEAR_THRESHOLD = 25
    FEAR_THRESHOLD = 45
    GREED_THRESHOLD = 55
    EXTREME_GREED_THRESHOLD = 75
    
    def __init__(self):
        self.cache_dir = Path('./data/cache/sentiment')
        self.cache_dir.mkdir(parents=True, exist_ok=True)
    
    def get_sentiment(self, symbol: str) -> SentimentData:
        """Get current sentiment for a symbol"""
        # Generate consistent mock sentiment based on symbol
        hash_val = int(hashlib.md5(symbol.encode()).hexdigest(), 16)
        
        # Generate fear/greed index (0-100)
        fear_greed = 20 + (hash_val % 60)  # Between 20 and 80
        
        # Determine sentiment based on fear/greed
        if fear_greed < self.EXTREME_FEAR_THRESHOLD:
            overall = 'bearish'
            score = -0.7 - ((self.EXTREME_FEAR_THRESHOLD - fear_greed) / 100)
        elif fear_greed < self.FEAR_THRESHOLD:
            overall = 'bearish'
            score = -0.3 - ((self.FEAR_THRESHOLD - fear_greed) / 100)
        elif fear_greed > self.EXTREME_GREED_THRESHOLD:
            overall = 'bullish'
            score = 0.7 + ((fear_greed - self.EXTREME_GREED_THRESHOLD) / 100)
        elif fear_greed > self.GREED_THRESHOLD:
            overall = 'bullish'
            score = 0.3 + ((fear_greed - self.GREED_THRESHOLD) / 100)
        else:
            overall = 'neutral'
            score = (fear_greed - 50) / 100
        
        # Generate mention counts
        total_mentions = 100 + (hash_val % 500)
        if overall == 'bullish':
            bullish = int(total_mentions * 0.6)
            bearish = int(total_mentions * 0.25)
        elif overall == 'bearish':
            bullish = int(total_mentions * 0.25)
            bearish = int(total_mentions * 0.6)
        else:
            bullish = int(total_mentions * 0.35)
            bearish = int(total_mentions * 0.35)
        
        neutral = total_mentions - bullish - bearish
        
        return SentimentData(
            symbol=symbol,
            timestamp=datetime.now(),
            overall_sentiment=overall,
            sentiment_score=max(-1.0, min(1.0, score)),
            fear_greed_index=fear_greed,
            news_sentiment=score * 0.8,
            social_sentiment=score * 0.9,
            bullish_mentions=bullish,
            bearish_mentions=bearish,
            neutral_mentions=neutral
        )
    
    def generate_signal(self, sentiment: SentimentData) -> SentimentSignal:
        """Generate trading signal from sentiment data"""
        
        fear_greed = sentiment.fear_greed_index or 50
        
        # Check for extreme sentiment (contrarian signals)
        if fear_greed < self.EXTREME_FEAR_THRESHOLD:
            # Extreme fear = contrarian bullish
            signal_type = 'contrarian_bullish'
            strength = (self.EXTREME_FEAR_THRESHOLD - fear_greed) / self.EXTREME_FEAR_THRESHOLD
            reason = f"Extreme fear detected (index: {fear_greed}) - contrarian bullish opportunity"
            is_extreme = True
            extreme_type = 'fear'
        elif fear_greed > self.EXTREME_GREED_THRESHOLD:
            # Extreme greed = contrarian bearish
            signal_type = 'contrarian_bearish'
            strength = (fear_greed - self.EXTREME_GREED_THRESHOLD) / (100 - self.EXTREME_GREED_THRESHOLD)
            reason = f"Extreme greed detected (index: {fear_greed}) - contrarian bearish warning"
            is_extreme = True
            extreme_type = 'greed'
        elif sentiment.sentiment_score > 0.3:
            signal_type = 'bullish'
            strength = sentiment.sentiment_score
            reason = f"Positive sentiment (score: {sentiment.sentiment_score:.2f}) with {sentiment.bullish_mentions} bullish mentions"
            is_extreme = False
            extreme_type = None
        elif sentiment.sentiment_score < -0.3:
            signal_type = 'bearish'
            strength = abs(sentiment.sentiment_score)
            reason = f"Negative sentiment (score: {sentiment.sentiment_score:.2f}) with {sentiment.bearish_mentions} bearish mentions"
            is_extreme = False
            extreme_type = None
        else:
            signal_type = 'neutral'
            strength = 0.0
            reason = f"Neutral sentiment (score: {sentiment.sentiment_score:.2f})"
            is_extreme = False
            extreme_type = None
        
        return SentimentSignal(
            symbol=sentiment.symbol,
            signal_date=datetime.now(),
            signal_type=signal_type,
            strength=min(strength, 1.0),
            reason=reason,
            is_extreme=is_extreme,
            extreme_type=extreme_type
        )
    
    def get_signal_for_symbol(self, symbol: str) -> SentimentSignal:
        """Get sentiment signal for a symbol"""
        sentiment = self.get_sentiment(symbol)
        return self.generate_signal(sentiment)
    
    def get_all_signals(self, symbols: List[str]) -> Dict[str, SentimentSignal]:
        """Get sentiment signals for multiple symbols"""
        signals = {}
        for symbol in symbols:
            signals[symbol] = self.get_signal_for_symbol(symbol)
        return signals
    
    def get_fear_greed_index(self) -> Dict[str, Any]:
        """Get overall market fear & greed index"""
        # Generate mock overall market sentiment
        import hashlib
        hash_val = int(hashlib.md5(b"market" + str(datetime.now().date()).encode()).hexdigest(), 16)
        index = 25 + (hash_val % 50)  # 25-75 range
        
        classification = "neutral"
        if index < self.EXTREME_FEAR_THRESHOLD:
            classification = "extreme_fear"
        elif index < self.FEAR_THRESHOLD:
            classification = "fear"
        elif index > self.EXTREME_GREED_THRESHOLD:
            classification = "extreme_greed"
        elif index > self.GREED_THRESHOLD:
            classification = "greed"
        
        return {
            'index': index,
            'classification': classification,
            'timestamp': datetime.now().isoformat()
        }


# Global instance
_sentiment_provider: Optional[SentimentDataProvider] = None


def get_sentiment_provider() -> SentimentDataProvider:
    """Get or create global sentiment data provider"""
    global _sentiment_provider
    if _sentiment_provider is None:
        _sentiment_provider = SentimentDataProvider()
    return _sentiment_provider
