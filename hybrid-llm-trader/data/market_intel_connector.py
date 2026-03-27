"""
Market Intelligence OS Data Connector
Pulls real data from Market Intelligence OS database
"""
import os
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Any
from dataclasses import dataclass

# Try to import psycopg2, but make it optional
try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
    HAS_PSYCOPG2 = True
except ImportError:
    HAS_PSYCOPG2 = False
    print("[MarketIntel] psycopg2 not available, using mock data fallback")


@dataclass
class COTSignal:
    """COT (Commitment of Traders) signal data"""
    market: str
    signal_type: str  # BULLISH, BEARISH, NEUTRAL
    signal_strength: int  # 1-10
    commercial_net_position: float
    commercial_percentile: float
    change_week_over_week: float
    updated_at: datetime
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'market': self.market,
            'signal_type': self.signal_type,
            'signal_strength': self.signal_strength,
            'commercial_net_position': self.commercial_net_position,
            'commercial_percentile': self.commercial_percentile,
            'change_week_over_week': self.change_week_over_week,
            'updated_at': self.updated_at.isoformat()
        }


@dataclass
class SentimentData:
    """Social sentiment data"""
    symbol: str
    composite_score: float  # -1 to 1
    sentiment_label: str  # EXTREME_FEAR, FEAR, NEUTRAL, GREED, EXTREME_GREED
    confidence: float
    twitter_score: Optional[float] = None
    reddit_score: Optional[float] = None
    news_score: Optional[float] = None
    calculated_at: datetime = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'symbol': self.symbol,
            'composite_score': self.composite_score,
            'sentiment_label': self.sentiment_label,
            'confidence': self.confidence,
            'twitter_score': self.twitter_score,
            'reddit_score': self.reddit_score,
            'news_score': self.news_score,
            'calculated_at': self.calculated_at.isoformat() if self.calculated_at else None
        }


@dataclass
class PriceDataMI:
    """Price data from Market Intelligence OS"""
    symbol: str
    price: float
    change: float
    change_percent: float
    volume: int
    high_24h: float
    low_24h: float
    last_updated: datetime
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'symbol': self.symbol,
            'price': self.price,
            'change': self.change,
            'change_percent': self.change_percent,
            'volume': self.volume,
            'high_24h': self.high_24h,
            'low_24h': self.low_24h,
            'last_updated': self.last_updated.isoformat()
        }


class MarketIntelConnector:
    """Connector to Market Intelligence OS database"""
    
    def __init__(self, db_url: Optional[str] = None):
        """Initialize with database connection"""
        self.db_url = db_url or os.getenv(
            'DATABASE_URL',
            'postgresql://postgres:postgres@localhost:5432/market_intelligence'
        )
        self._conn = None
    
    def _get_connection(self):
        """Get database connection"""
        if not HAS_PSYCOPG2:
            raise ImportError("psycopg2 not installed")
        if self._conn is None or self._conn.closed:
            self._conn = psycopg2.connect(self.db_url)
        return self._conn
    
    def _map_symbol_to_cot(self, symbol: str) -> str:
        """Map trading symbol to COT market name"""
        mapping = {
            'XAUUSD': 'GOLD',
            'GOLD': 'GOLD',
            'USOIL': 'OIL_WTI',
            'WTI': 'OIL_WTI',
            'CL': 'OIL_WTI',
            'EURUSD': 'EUR',
            'GBPUSD': 'GBP',
            'USDJPY': 'JPY',
            'AUDUSD': 'AUD',
            'USDCAD': 'CAD',
            'NZDUSD': 'NZD',
            'BTCUSD': 'BTC',
            'BTC': 'BTC',
            'SPY': 'SP500',
            'ES': 'SP500',
            'QQQ': 'NASDAQ',
            'NQ': 'NASDAQ'
        }
        return mapping.get(symbol.upper(), symbol.upper())
    
    def get_cot_signal(self, symbol: str) -> Optional[COTSignal]:
        """Get latest COT signal for symbol"""
        if not HAS_PSYCOPG2:
            return None
            
        cot_market = self._map_symbol_to_cot(symbol)
        
        try:
            conn = self._get_connection()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Query cot_signals table
                cur.execute("""
                    SELECT 
                        market,
                        signal_type,
                        signal_strength,
                        commercial_net_position,
                        commercial_percentile,
                        change_week_over_week,
                        created_at
                    FROM cot_signals
                    WHERE market = %s
                    ORDER BY created_at DESC
                    LIMIT 1
                """, (cot_market,))
                
                row = cur.fetchone()
                if row:
                    return COTSignal(
                        market=row['market'],
                        signal_type=row['signal_type'],
                        signal_strength=row['signal_strength'],
                        commercial_net_position=float(row['commercial_net_position']),
                        commercial_percentile=float(row['commercial_percentile']),
                        change_week_over_week=float(row['change_week_over_week']),
                        updated_at=row['created_at']
                    )
                
                # Fallback: try to calculate from cot_data table
                return self._calculate_cot_from_data(cot_market)
                
        except Exception as e:
            print(f"[MarketIntel] Error getting COT signal: {e}")
            return None
    
    def _calculate_cot_from_data(self, market: str) -> Optional[COTSignal]:
        """Calculate COT signal from raw COT data"""
        try:
            conn = self._get_connection()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Get latest COT data
                cur.execute("""
                    SELECT 
                        market,
                        commercial_net,
                        report_date
                    FROM cot_data
                    WHERE market = %s
                    ORDER BY report_date DESC
                    LIMIT 2
                """, (market,))
                
                rows = cur.fetchall()
                if len(rows) < 1:
                    return None
                
                latest = rows[0]
                commercial_net = float(latest['commercial_net'])
                
                # Calculate week-over-week change
                change = 0
                if len(rows) > 1:
                    prev_net = float(rows[1]['commercial_net'])
                    change = commercial_net - prev_net
                
                # Determine signal type
                if commercial_net > 0:
                    signal_type = 'BULLISH'
                    strength = min(10, int(abs(commercial_net) / 10000))
                elif commercial_net < 0:
                    signal_type = 'BEARISH'
                    strength = min(10, int(abs(commercial_net) / 10000))
                else:
                    signal_type = 'NEUTRAL'
                    strength = 5
                
                # Calculate percentile (simplified)
                # In reality, you'd compare to historical range
                percentile = 50 + (commercial_net / 100000 * 10)  # Rough estimate
                percentile = max(0, min(100, percentile))
                
                return COTSignal(
                    market=market,
                    signal_type=signal_type,
                    signal_strength=strength,
                    commercial_net_position=commercial_net,
                    commercial_percentile=percentile,
                    change_week_over_week=change,
                    updated_at=latest['report_date']
                )
                
        except Exception as e:
            print(f"[MarketIntel] Error calculating COT: {e}")
            return None
    
    def get_sentiment(self, symbol: str) -> Optional[SentimentData]:
        """Get latest sentiment data for symbol"""
        if not HAS_PSYCOPG2:
            return None
            
        try:
            conn = self._get_connection()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Try sentiment_composite table first
                cur.execute("""
                    SELECT 
                        symbol,
                        composite_score,
                        sentiment_label,
                        confidence,
                        calculated_at
                    FROM sentiment_composite
                    WHERE symbol = %s
                    ORDER BY calculated_at DESC
                    LIMIT 1
                """, (symbol.upper(),))
                
                row = cur.fetchone()
                if row:
                    return SentimentData(
                        symbol=row['symbol'],
                        composite_score=float(row['composite_score']),
                        sentiment_label=row['sentiment_label'],
                        confidence=float(row['confidence']),
                        calculated_at=row['calculated_at']
                    )
                
                # Fallback: calculate from sentiment_sources
                return self._calculate_sentiment_from_sources(symbol)
                
        except Exception as e:
            print(f"[MarketIntel] Error getting sentiment: {e}")
            return None
    
    def _calculate_sentiment_from_sources(self, symbol: str) -> Optional[SentimentData]:
        """Calculate sentiment from individual sources"""
        try:
            conn = self._get_connection()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT 
                        source,
                        sentiment_score,
                        calculated_at
                    FROM sentiment_sources
                    WHERE symbol = %s
                    AND calculated_at >= NOW() - INTERVAL '24 hours'
                    ORDER BY calculated_at DESC
                """, (symbol.upper(),))
                
                rows = cur.fetchall()
                if not rows:
                    return None
                
                # Average scores by source
                scores = {}
                for row in rows:
                    source = row['source']
                    if source not in scores:
                        scores[source] = []
                    scores[source].append(float(row['sentiment_score']))
                
                # Calculate composite
                avg_scores = {k: sum(v)/len(v) for k, v in scores.items()}
                composite = sum(avg_scores.values()) / len(avg_scores)
                
                # Determine label
                if composite < -0.5:
                    label = 'EXTREME_FEAR'
                elif composite < -0.2:
                    label = 'FEAR'
                elif composite > 0.5:
                    label = 'EXTREME_GREED'
                elif composite > 0.2:
                    label = 'GREED'
                else:
                    label = 'NEUTRAL'
                
                return SentimentData(
                    symbol=symbol.upper(),
                    composite_score=composite,
                    sentiment_label=label,
                    confidence=0.7,
                    twitter_score=avg_scores.get('twitter'),
                    reddit_score=avg_scores.get('reddit'),
                    news_score=avg_scores.get('news'),
                    calculated_at=rows[0]['calculated_at']
                )
                
        except Exception as e:
            print(f"[MarketIntel] Error calculating sentiment: {e}")
            return None
    
    def get_price(self, symbol: str) -> Optional[PriceDataMI]:
        """Get latest price from Market Intelligence OS"""
        if not HAS_PSYCOPG2:
            return None
            
        try:
            conn = self._get_connection()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT 
                        symbol,
                        price,
                        change,
                        change_percent,
                        volume,
                        high_24h,
                        low_24h,
                        last_updated
                    FROM prices
                    WHERE symbol = %s
                    ORDER BY last_updated DESC
                    LIMIT 1
                """, (symbol.upper(),))
                
                row = cur.fetchone()
                if row:
                    return PriceDataMI(
                        symbol=row['symbol'],
                        price=float(row['price']),
                        change=float(row['change']),
                        change_percent=float(row['change_percent']),
                        volume=int(row['volume']),
                        high_24h=float(row['high_24h']) if row['high_24h'] else float(row['price']),
                        low_24h=float(row['low_24h']) if row['low_24h'] else float(row['price']),
                        last_updated=row['last_updated']
                    )
                
                # Fallback: try price_history
                return self._get_price_from_history(symbol)
                
        except Exception as e:
            print(f"[MarketIntel] Error getting price: {e}")
            return None
    
    def _get_price_from_history(self, symbol: str) -> Optional[PriceDataMI]:
        """Get latest price from price_history table"""
        try:
            conn = self._get_connection()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT 
                        symbol,
                        close as price,
                        high,
                        low,
                        volume,
                        timestamp
                    FROM price_history
                    WHERE symbol = %s
                    ORDER BY timestamp DESC
                    LIMIT 2
                """, (symbol.upper(),))
                
                rows = cur.fetchall()
                if len(rows) >= 1:
                    latest = rows[0]
                    prev_close = rows[1]['price'] if len(rows) > 1 else latest['price']
                    
                    change = float(latest['price']) - float(prev_close)
                    change_pct = (change / float(prev_close)) * 100 if prev_close else 0
                    
                    return PriceDataMI(
                        symbol=latest['symbol'],
                        price=float(latest['price']),
                        change=change,
                        change_percent=change_pct,
                        volume=int(latest['volume']),
                        high_24h=float(latest['high']),
                        low_24h=float(latest['low']),
                        last_updated=latest['timestamp']
                    )
                
                return None
                
        except Exception as e:
            print(f"[MarketIntel] Error getting price from history: {e}")
            return None
    
    def get_all_signals(self, symbol: str) -> Dict[str, Any]:
        """Get all signals for a symbol in one call"""
        return {
            'symbol': symbol,
            'timestamp': datetime.now().isoformat(),
            'cot': self.get_cot_signal(symbol),
            'sentiment': self.get_sentiment(symbol),
            'price': self.get_price(symbol)
        }
    
    def close(self):
        """Close database connection"""
        if HAS_PSYCOPG2 and self._conn and not self._conn.closed:
            self._conn.close()


# Global instance
_market_intel_connector: Optional[MarketIntelConnector] = None


def get_market_intel_connector() -> MarketIntelConnector:
    """Get or create global Market Intelligence connector"""
    global _market_intel_connector
    if _market_intel_connector is None:
        _market_intel_connector = MarketIntelConnector()
    return _market_intel_connector
